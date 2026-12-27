
import json
import os
import re
import time
import requests

from pathlib import Path
from datetime import datetime, timezone

from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from job_collector import (
    clean_html,
    identify_job_type
)


# ==========================================
# PROJECT PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"

OUTPUT_PATH = DATA_DIR / "collected_jobs.json"

SOURCE = "SmartRecruiters"


# ==========================================
# COMPANY JOB BOARDS
# ==========================================

COMPANIES = {

    "Bosch": "BoschGroup",

    "Vattenfall": "Vattenfall",

    "Statkraft": "Statkraft1",

    "Continental": "Continental",

    "ContiTech": "ContinentalGroupSectorContiTech"

}


# ==========================================
# TARGET COUNTRIES
# ==========================================

TARGET_COUNTRIES = {

    "DE": "Germany",

    "NL": "Netherlands",

    "CH": "Switzerland"

}


API_BASE = (
    "https://api.smartrecruiters.com/v1/companies"
)

PAGE_SIZE = 100

REQUEST_DELAY = 0.3


# ==========================================
# CREATE HTTP SESSION
# ==========================================

def create_session():

    session = requests.Session()

    retry = Retry(

        total=3,

        backoff_factor=2,

        status_forcelist=[
            429, 500, 502, 503, 504
        ],

        allowed_methods=["GET"],

        respect_retry_after_header=True

    )

    session.mount(
        "https://",
        HTTPAdapter(max_retries=retry)
    )

    session.headers.update({

        "Accept": "application/json",

        "User-Agent": "PersonalJobSearch/1.0"

    })

    return session


# ==========================================
# IDENTIFY JOB TYPE
# ==========================================

def identify_smartrecruiters_job_type(
    title,
    employment_type
):

    text = title.casefold()

    # Working student positions.

    if re.search(

        r"werkstudent|werksstudent|"
        r"werkstudierend|working student|"
        r"student assistant|studentische hilfskraft",

        text

    ):

        return "Working Student"

    # Thesis positions.

    if re.search(

        r"masterarbeit|bachelorarbeit|"
        r"abschlussarbeit|thesis|"
        r"master thesis|afstudeer",

        text

    ):

        return "Thesis"

    # Internships in English, German and Dutch.

    if re.search(

        r"\bintern\b|internship|"
        r"praktikum|praktikant|"
        r"\bstage\b|stagiair|meewerkstage",

        text

    ):

        return "Internship"

    # Research positions.

    if re.search(

        r"research assistant|"
        r"wissenschaftliche hilfskraft",

        text

    ):

        return "Research Assistant"

    job_type = identify_job_type(title)

    if job_type != "Other":

        return job_type

    # Check official employment classification.

    employment = employment_type.casefold()

    if any(

        keyword in employment

        for keyword in [
            "internship",
            "praktikum",
            "intern"
        ]

    ):

        return "Internship"

    return "Other"


# ==========================================
# RETRIEVE JSON FROM API
# ==========================================

def get_json(session, url, params=None):

    time.sleep(REQUEST_DELAY)

    response = session.get(

        url,

        params=params,

        timeout=30

    )

    response.raise_for_status()

    return response.json()


# ==========================================
# LIST JOB POSTINGS BY COUNTRY
# ==========================================

def list_postings(session, board, country_code):

    url = f"{API_BASE}/{board}/postings"

    postings = []

    seen_ids = set()

    offset = 0

    while True:

        payload = get_json(

            session,

            url,

            params={

                "limit": PAGE_SIZE,

                "offset": offset,

                "country": country_code.lower(),

                "destination": "PUBLIC"

            }

        )

        page = payload.get("content")

        if not isinstance(page, list):

            raise ValueError(
                "Invalid postings response."
            )

        if not page:

            break

        new_count = 0

        for posting in page:

            posting_id = str(
                posting.get("id")
                or posting.get("uuid")
                or ""
            )

            if not posting_id:

                continue

            if posting_id in seen_ids:

                continue

            seen_ids.add(posting_id)

            postings.append(posting)

            new_count += 1

        # Protect against repeated pages.

        if new_count == 0:

            raise ValueError(
                "Repeated API page detected."
            )

        offset += len(page)

        total = payload.get("totalFound")

        if isinstance(total, int) and offset >= total:

            break

        if len(page) < PAGE_SIZE:

            break

    return postings


# ==========================================
# EXTRACT EMPLOYMENT TYPE
# ==========================================

def get_employment_type(posting):

    employment = (
        posting.get("typeOfEmployment") or {}
    )

    if isinstance(employment, dict):

        return str(
            employment.get("label") or ""
        )

    return str(employment)


# ==========================================
# EXTRACT FULL JOB DESCRIPTION
# ==========================================

def extract_description(posting):

    job_ad = posting.get("jobAd") or {}

    sections = job_ad.get("sections") or {}

    description_parts = []

    section_names = [

        "companyDescription",

        "jobDescription",

        "qualifications",

        "additionalInformation"

    ]

    for section_name in section_names:

        section = sections.get(section_name) or {}

        title = str(
            section.get("title") or ""
        )

        content = clean_html(
            section.get("text") or ""
        )

        if title:

            description_parts.append(title)

        if content:

            description_parts.append(content)

    return "\n".join(description_parts)


# ==========================================
# FORMAT JOB LOCATION
# ==========================================

def format_location(location, country_code):

    location = location or {}

    code = str(

        location.get("country")
        or country_code

    ).upper()

    country = TARGET_COUNTRIES.get(
        code,
        code
    )

    parts = [

        location.get("city"),

        location.get("region"),

        country

    ]

    return ", ".join(

        str(part)

        for part in parts

        if part

    )


# ==========================================
# BUILD STANDARD JOB RECORD
# ==========================================

def build_job_record(
    company,
    board,
    posting,
    details,
    country_code,
    job_type
):

    posting_id = str(

        posting.get("id")

        or posting.get("uuid")

    )

    location = (

        details.get("location")

        or posting.get("location")

        or {}

    )

    actual_country = str(

        location.get("country")

        or country_code

    ).upper()

    title = (

        details.get("name")

        or posting.get("name")

        or ""

    )

    employment_type = (

        get_employment_type(details)

        or get_employment_type(posting)

    )

    description = extract_description(details)

    if not description.strip():

        raise ValueError(
            "Job description is missing."
        )

    department = details.get("department") or {}

    apply_link = (

        details.get("applyUrl")

        or details.get("postingUrl")

        or posting.get("postingUrl")

        or f"https://jobs.smartrecruiters.com/"
           f"{board}/{posting_id}"

    )

    return {

        "job_id": (
            f"smartrecruiters_{board}_{posting_id}"
        ),

        "company": company,

        "job_title": title,

        "location": format_location(
            location,
            country_code
        ),

        "country_code": actual_country,

        "all_locations": [],

        "job_type": job_type,

        "employment_type": employment_type,

        "department": department.get("label", ""),

        "is_remote": location.get("remote", False),

        "description": description,

        "apply_link": apply_link,

        "updated_at": (

            details.get("releasedDate")

            or posting.get("releasedDate")

            or ""

        ),

        "source": SOURCE,

        "target_role": True,

        "collected_at": datetime.now(
            timezone.utc
        ).isoformat()

    }


# ==========================================
# COLLECT JOBS FROM ONE COMPANY
# ==========================================

def collect_company_jobs(
    session,
    company,
    board,
    previous_records
):

    print(
        f"\nCollecting jobs from {company}..."
    )

    collected = {}

    total_listed = 0

    detail_failures = 0

    seen_postings = set()

    for country_code, country in (
        TARGET_COUNTRIES.items()
    ):

        postings = list_postings(

            session,

            board,

            country_code

        )

        total_listed += len(postings)

        print(
            f"  {country}: "
            f"{len(postings)} published vacancies"
        )

        for posting in postings:

            title = str(
                posting.get("name") or ""
            )

            employment_type = (
                get_employment_type(posting)
            )

            job_type = (
                identify_smartrecruiters_job_type(
                    title,
                    employment_type
                )
            )

            # Do not download descriptions
            # for unrelated employment types.

            if job_type == "Other":

                continue

            posting_id = str(

                posting.get("id")

                or posting.get("uuid")

                or ""

            )

            if not posting_id:

                continue

            if posting_id in seen_postings:

                continue

            seen_postings.add(posting_id)

            job_id = (
                f"smartrecruiters_"
                f"{board}_{posting_id}"
            )

            detail_url = (

                f"{API_BASE}/{board}/postings/"

                f"{posting_id}"

            )

            print(
                f"    Downloading: {title}",
                flush=True
            )

            try:

                details = get_json(

                    session,

                    detail_url

                )

                job = build_job_record(

                    company,

                    board,

                    posting,

                    details,

                    country_code,

                    job_type

                )

                collected[job_id] = job

            except (

                requests.RequestException,

                ValueError,

                KeyError,

                TypeError,

                AttributeError

            ) as error:

                detail_failures += 1

                print(
                    f"    Detail request failed: "
                    f"{error}"
                )

                # Preserve an older description
                # if a new detail request fails.

                if job_id in previous_records:

                    old_job = dict(
                        previous_records[job_id]
                    )

                    old_job["collection_warning"] = (
                        "Previous description retained; "
                        "verify posting details."
                    )

                    collected[job_id] = old_job

    print(
        f"\n{company} target jobs: "
        f"{len(collected)}"
    )

    return (

        list(collected.values()),

        total_listed,

        detail_failures

    )


# ==========================================
# LOAD EXISTING JOB DATABASE
# ==========================================

def load_existing_jobs():

    if not OUTPUT_PATH.exists():

        return []

    with open(

        OUTPUT_PATH,

        "r",

        encoding="utf-8"

    ) as file:

        jobs = json.load(file)

    if not isinstance(jobs, list):

        raise ValueError(
            "Invalid existing job database."
        )

    return jobs


# ==========================================
# SAFELY SAVE JOB DATABASE
# ==========================================

def save_jobs(jobs):

    OUTPUT_PATH.parent.mkdir(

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

    print(
        "AI JOB SEARCH - SMARTRECRUITERS COLLECTOR"
    )

    print("=" * 60)

    existing_jobs = load_existing_jobs()

    # Preserve Greenhouse, Lever and Ashby.

    other_source_jobs = [

        job for job in existing_jobs

        if job.get("source") != SOURCE

    ]

    previous_source_jobs = [

        job for job in existing_jobs

        if job.get("source") == SOURCE

    ]

    previous_records = {

        job["job_id"]: job

        for job in previous_source_jobs

    }

    session = create_session()

    new_jobs = []

    successful_companies = []

    failed_companies = []

    total_listed = 0

    total_detail_failures = 0

    # ======================================
    # COLLECT EACH COMPANY
    # ======================================

    for company, board in COMPANIES.items():

        try:

            jobs, listed, failures = (
                collect_company_jobs(

                    session,

                    company,

                    board,

                    previous_records

                )
            )

            new_jobs.extend(jobs)

            total_listed += listed

            total_detail_failures += failures

            successful_companies.append(
                company
            )

        except (

            requests.RequestException,

            ValueError,

            KeyError,

            TypeError,

            AttributeError

        ) as error:

            failed_companies.append(company)

            print(
                f"\nError collecting "
                f"{company}: {error}"
            )

    session.close()

    # Protect existing data if every
    # company source fails.

    if not successful_companies:

        raise SystemExit(

            "All SmartRecruiters sources failed. "

            "Existing data was preserved."

        )

    # Retain old records from failed companies.

    retained_jobs = []

    for job in previous_source_jobs:

        if job.get("company") not in successful_companies:

            retained = dict(job)

            retained["collection_warning"] = (

                "Company collection failed; "

                "previous record retained."

            )

            retained_jobs.append(retained)

    # Combine all recruitment sources.

    all_jobs = (

        other_source_jobs

        + retained_jobs

        + new_jobs

    )

    save_jobs(all_jobs)

    target_jobs = [

        job for job in all_jobs

        if job.get("target_role", False)

    ]

    # ======================================
    # COLLECTION SUMMARY
    # ======================================

    print("\n" + "=" * 60)

    print(
        "SMARTRECRUITERS COLLECTION SUMMARY"
    )

    print("=" * 60)

    print(
        "Previous non-SmartRecruiters jobs:",
        len(other_source_jobs)
    )

    print(
        "Vacancies scanned in target countries:",
        total_listed
    )

    print(
        "New SmartRecruiters target jobs:",
        len(new_jobs)
    )

    print(
        "Successful company sources:",
        len(successful_companies)
    )

    print(
        "Failed company sources:",
        len(failed_companies)
    )

    print(
        "Failed job detail requests:",
        total_detail_failures
    )

    print(
        "Previous records retained:",
        len(retained_jobs)
    )

    print(
        "Total combined jobs:",
        len(all_jobs)
    )

    print(
        "Total target opportunities:",
        len(target_jobs)
    )

    # ======================================
    # DISPLAY NEW OPPORTUNITIES
    # ======================================

    print("\nNEW SMARTRECRUITERS OPPORTUNITIES:")

    for number, job in enumerate(

        new_jobs,

        start=1

    ):

        print(
            f"\n{number}. "
            f"{job['job_title']}"
        )

        print(
            "Company:",
            job["company"]
        )

        print(
            "Location:",
            job["location"]
        )

        print(
            "Job type:",
            job["job_type"]
        )

        print(
            "Apply:",
            job["apply_link"]
        )

    if failed_companies:

        print(
            "\nFailed companies:",
            ", ".join(failed_companies)
        )

    if failed_companies or total_detail_failures:

        print(
            "\nWarning: Collection is incomplete."
        )

    print(
        f"\nJobs saved to:\n{OUTPUT_PATH}"
    )

    print(
        "\nSmartRecruiters collection completed!"
    )

    print("=" * 60)


if __name__ == "__main__":

    main()
