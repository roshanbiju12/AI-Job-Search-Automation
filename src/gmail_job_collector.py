
import os
import re
import ssl
import json
import email
import imaplib

from pathlib import Path
from email import policy
from urllib.parse import urlparse
from datetime import datetime, timedelta, timezone

from bs4 import BeautifulSoup
from dotenv import load_dotenv


# ==========================================
# PROJECT PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"

OUTPUT_PATH = DATA_DIR / "email_jobs.json"

load_dotenv(BASE_DIR / ".env")


# ==========================================
# GMAIL CONFIGURATION
# ==========================================

GMAIL_ADDRESS = os.getenv("GMAIL_ADDRESS")

GMAIL_APP_PASSWORD = os.getenv(
    "GMAIL_APP_PASSWORD"
)

IMAP_SERVER = "imap.gmail.com"

IMAP_PORT = 993

DAYS_TO_SEARCH = 14

MAX_EMAILS = 100


# ==========================================
# CLEAN TEXT
# ==========================================

def clean_text(text):

    return " ".join(
        str(text or "").split()
    )


# ==========================================
# EXTRACT LINKEDIN JOB ID
# ==========================================

def extract_linkedin_job_id(url):

    try:

        parsed = urlparse(url)

        hostname = (
            parsed.hostname or ""
        ).lower()

        # Only accept official LinkedIn domains.

        if not (
            hostname == "linkedin.com"
            or hostname.endswith(".linkedin.com")
        ):

            return None

        if parsed.scheme not in {"http", "https"}:

            return None

        # Supports direct job links and
        # LinkedIn email notification links.

        match = re.search(
            r"/(?:comm/)?jobs/view/([^/]+)",
            parsed.path
        )

        if not match:

            return None

        identifier = match.group(1)

        job_id = re.search(
            r"(?:^|-)(\d{5,})$",
            identifier
        )

        if job_id:

            return job_id.group(1)

    except ValueError:

        return None

    return None


# ==========================================
# CHECK POSSIBLE JOB TITLE
# ==========================================

def identify_title(text):

    title = clean_text(text)

    generic_text = {

        "view job",

        "view jobs",

        "apply",

        "apply now",

        "see job",

        "see all jobs",

        "view details",

        "learn more",

        "linkedin",

        "job ansehen",

        "stelle ansehen",

        "jetzt bewerben",

        "mehr erfahren"

    }

    if title.casefold() in generic_text:

        return ""

    if len(title) < 3 or len(title) > 200:

        return ""

    if title.startswith(
        ("http://", "https://")
    ):

        return ""

    return title


# ==========================================
# BUILD STANDARD JOB RECORD
# ==========================================

def build_job_record(job_id, title=""):

    return {

        "job_id": f"linkedin_{job_id}",

        "company": "",

        "job_title": title,

        "location": "",

        "job_type": "Unknown",

        "description": "",

        "apply_link": (
            "https://www.linkedin.com/jobs/view/"
            f"{job_id}/"
        ),

        "source": "LinkedIn Email",

        "target_role": None,

        "description_status": "Missing",

        "title_status": (
            "Extracted from email - verify"
            if title
            else "Needs verification"
        ),

        "analysis_status": (
            "Manual verification required"
        ),

        "collected_at": datetime.now(
            timezone.utc
        ).isoformat()

    }


# ==========================================
# ADD JOB AND REMOVE DUPLICATES
# ==========================================

def add_job(jobs, url, title=""):

    job_id = extract_linkedin_job_id(url)

    if not job_id:

        return

    title = identify_title(title)

    key = f"linkedin_{job_id}"

    if key not in jobs:

        jobs[key] = build_job_record(
            job_id,
            title
        )

    elif title and not jobs[key]["job_title"]:

        jobs[key]["job_title"] = title

        jobs[key]["title_status"] = (
            "Extracted from email - verify"
        )


# ==========================================
# EXTRACT JOBS FROM HTML EMAIL
# ==========================================

def extract_html_jobs(html, jobs):

    soup = BeautifulSoup(
        html,
        "html.parser"
    )

    for link in soup.find_all(
        "a",
        href=True
    ):

        url = link["href"]

        title = link.get_text(
            separator=" ",
            strip=True
        )

        add_job(
            jobs,
            url,
            title
        )


# ==========================================
# EXTRACT JOBS FROM PLAIN TEXT EMAIL
# ==========================================

def extract_text_jobs(text, jobs):

    urls = re.findall(
        r'https?://[^\s<>"\']+',
        text
    )

    for url in urls:

        url = url.rstrip(".,);]")

        add_job(
            jobs,
            url
        )


# ==========================================
# PROCESS EMAIL CONTENT
# ==========================================

def process_email(raw_email, jobs):

    message = email.message_from_bytes(
        raw_email,
        policy=policy.default
    )

    for part in message.walk():

        if part.is_multipart():

            continue

        if part.get_content_disposition() == "attachment":

            continue

        content_type = part.get_content_type()

        if content_type not in {
            "text/plain",
            "text/html"
        }:

            continue

        try:

            content = part.get_content()

        except (
            UnicodeError,
            LookupError
        ):

            payload = part.get_payload(
                decode=True
            ) or b""

            content = payload.decode(
                "utf-8",
                errors="replace"
            )

        if not isinstance(content, str):

            continue

        if content_type == "text/html":

            extract_html_jobs(
                content,
                jobs
            )

        else:

            extract_text_jobs(
                content,
                jobs
            )


# ==========================================
# COLLECT JOBS FROM GMAIL
# ==========================================

def collect_gmail_jobs():

    if not GMAIL_ADDRESS or not GMAIL_APP_PASSWORD:

        raise SystemExit(
            "Gmail credentials missing from .env"
        )

    jobs = {}

    emails_processed = 0

    emails_failed = 0

    search_date = (
        datetime.now(timezone.utc)
        - timedelta(days=DAYS_TO_SEARCH)
    )

    months = [
        "Jan", "Feb", "Mar", "Apr",
        "May", "Jun", "Jul", "Aug",
        "Sep", "Oct", "Nov", "Dec"
    ]

    since_date = (
        f"{search_date.day:02d}-"
        f"{months[search_date.month - 1]}-"
        f"{search_date.year}"
    )

    with imaplib.IMAP4_SSL(

        IMAP_SERVER,

        IMAP_PORT,

        ssl_context=ssl.create_default_context(),

        timeout=30

    ) as mail:

        mail.login(

            GMAIL_ADDRESS,

            GMAIL_APP_PASSWORD.replace(" ", "")

        )

        print("Gmail authentication successful!")

        status, _ = mail.select(
            "INBOX",
            readonly=True
        )

        if status != "OK":

            raise RuntimeError(
                "Could not open Gmail inbox."
            )

        print("Inbox connected in read-only mode.")

        print(
            f"Searching emails from the "
            f"last {DAYS_TO_SEARCH} days..."
        )

        status, data = mail.uid(

            "search",

            None,

            "SINCE",

            since_date

        )

        if status != "OK":

            raise RuntimeError(
                "Gmail search failed."
            )

        email_ids = data[0].split()

        print(
            "Emails found:",
            len(email_ids)
        )

        # Process newest emails first.

        email_ids = list(
            reversed(email_ids)
        )[:MAX_EMAILS]

        for number, email_id in enumerate(

            email_ids,

            start=1

        ):

            print(
                f"Processing email "
                f"{number}/{len(email_ids)}..."
            )

            try:

                status, response = mail.uid(

                    "fetch",

                    email_id,

                    "(BODY.PEEK[])"

                )

                if status != "OK":

                    emails_failed += 1

                    continue

                raw_email = next(

                    (
                        item[1]
                        for item in response
                        if isinstance(item, tuple)
                        and isinstance(item[1], bytes)
                    ),

                    None

                )

                if raw_email is None:

                    emails_failed += 1

                    continue

                process_email(
                    raw_email,
                    jobs
                )

                emails_processed += 1

            except (
                ValueError,
                TypeError,
                UnicodeError
            ):

                emails_failed += 1

    return (
        list(jobs.values()),
        emails_processed,
        emails_failed
    )


# ==========================================
# SAVE EMAIL JOBS
# ==========================================

def save_jobs(jobs):

    DATA_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_path = OUTPUT_PATH.with_suffix(
        ".json.tmp"
    )

    with open(

        temporary_path,

        "w",

        encoding="utf-8"

    ) as file:

        json.dump(

            jobs,

            file,

            indent=4,

            ensure_ascii=False

        )

    os.replace(
        temporary_path,
        OUTPUT_PATH
    )


# ==========================================
# MAIN PROGRAM
# ==========================================

def main():

    print("=" * 60)

    print("AI JOB SEARCH - GMAIL JOB COLLECTOR")

    print("=" * 60)

    try:

        jobs, emails_processed, emails_failed = (
            collect_gmail_jobs()
        )

    except (
        imaplib.IMAP4.error,
        OSError,
        RuntimeError
    ):

        raise SystemExit(
            "Gmail collection failed. "
            "Check your connection and .env settings."
        )

    titles_found = sum(

        bool(job["job_title"])

        for job in jobs

    )

    print("\n" + "=" * 60)

    print("GMAIL JOB COLLECTION SUMMARY")

    print("=" * 60)

    print(
        "Emails processed:",
        emails_processed
    )

    print(
        "Emails failed:",
        emails_failed
    )

    print(
        "Unique LinkedIn jobs found:",
        len(jobs)
    )

    print(
        "Possible job titles extracted:",
        titles_found
    )

    print(
        "Jobs requiring title verification:",
        len(jobs) - titles_found
    )

    print(
        "Jobs requiring full descriptions:",
        len(jobs)
    )

    print("\nEXTRACTED JOB OPPORTUNITIES:")

    for number, job in enumerate(

        jobs[:10],

        start=1

    ):

        print(
            f"\n{number}. "
            f"{job['job_title'] or 'Title unavailable'}"
        )

        print(
            "Source:",
            job["source"]
        )

        print(
            "Apply:",
            job["apply_link"]
        )

    if jobs:

        save_jobs(jobs)

        print(
            f"\nJobs saved to:\n{OUTPUT_PATH}"
        )

    else:

        print(
            "\nNo direct LinkedIn job links found."
        )

        print(
            "Existing email job data was not overwritten."
        )

    print(
        "\nGmail collection completed!"
    )

    print("=" * 60)


if __name__ == "__main__":

    main()
