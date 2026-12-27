
import json
import re
import unicodedata

from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode


# ==========================================
# PROJECT PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_PATH = BASE_DIR / "data" / "collected_jobs.json"

OUTPUT_PATH = BASE_DIR / "data" / "unique_jobs.json"


# ==========================================
# LOAD COLLECTED JOBS
# ==========================================

def load_jobs():

    if not INPUT_PATH.exists():

        raise FileNotFoundError(
            "collected_jobs.json not found. "
            "Run job_collector.py first."
        )

    with open(INPUT_PATH, "r", encoding="utf-8") as file:

        return json.load(file)


# ==========================================
# NORMALIZE TEXT
# ==========================================

def normalize_text(text):

    text = unicodedata.normalize(
        "NFKC", text or ""
    ).casefold()

    text = re.sub(r"[^\w\s]", " ", text)

    text = " ".join(text.split())

    return text


# ==========================================
# NORMALIZE APPLICATION LINKS
# ==========================================

def normalize_url(url):

    if not url:
        return ""

    parts = urlsplit(url.strip())

    # Remove common tracking parameters,
    # while preserving job identification parameters.

    tracking_parameters = {
        "fbclid",
        "gclid",
        "gh_src",
        "utm_source",
        "utm_medium",
        "utm_campaign",
        "utm_content",
        "utm_term"
    }

    query = [
        (key, value)
        for key, value in parse_qsl(
            parts.query,
            keep_blank_values=True
        )
        if key.lower() not in tracking_parameters
    ]

    return urlunsplit((
        parts.scheme.lower(),
        parts.netloc.lower(),
        parts.path.rstrip("/"),
        urlencode(sorted(query)),
        ""
    ))


# ==========================================
# CREATE JOB SIGNATURE
# ==========================================

def create_job_signature(job):

    company = normalize_text(
        job.get("company", "")
    )

    title = normalize_text(
        job.get("job_title", "")
    )

    location = normalize_text(
        job.get("location", "")
    )

    if not company or not title or not location:
        return None

    if location in {"not specified", "unknown"}:
        return None

    return (company, title, location)


# ==========================================
# REMOVE DUPLICATE JOBS
# ==========================================

def remove_duplicates(jobs):

    unique_jobs = []

    duplicate_jobs = []

    seen_ids = set()

    seen_urls = set()

    seen_signatures = {}

    for job in jobs:

        job_id = job.get("job_id", "")

        url = normalize_url(
            job.get("apply_link", "")
        )

        signature = create_job_signature(job)

        source = job.get("source", "")

        duplicate_reason = None

        # Check identical job IDs.

        if job_id and job_id in seen_ids:

            duplicate_reason = "Identical job ID"

        # Check identical application links.

        elif url and url in seen_urls:

            duplicate_reason = "Identical application link"

        # Check matching company, title and location
        # across different platforms.

        elif (
            signature
            and source
            and signature in seen_signatures
            and source not in seen_signatures[signature]
        ):

            duplicate_reason = (
                "Matching company, title and location "
                "across different sources"
            )

        if duplicate_reason:

            duplicate_record = dict(job)

            duplicate_record["duplicate_reason"] = (
                duplicate_reason
            )

            duplicate_jobs.append(duplicate_record)

            continue

        unique_jobs.append(job)

        if job_id:

            seen_ids.add(job_id)

        if url:

            seen_urls.add(url)

        if signature and source:

            seen_signatures.setdefault(
                signature, set()
            ).add(source)

    return unique_jobs, duplicate_jobs


# ==========================================
# SAVE RESULTS
# ==========================================

def save_jobs(jobs, output_path):

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        output_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            jobs,
            file,
            indent=4,
            ensure_ascii=False
        )


# ==========================================
# MAIN PROGRAM
# ==========================================

def main():

    print("=" * 60)

    print("AI JOB SEARCH - DUPLICATE REMOVAL")

    print("=" * 60)

    jobs = load_jobs()

    unique_jobs, duplicate_jobs = remove_duplicates(
        jobs
    )

    save_jobs(
        unique_jobs,
        OUTPUT_PATH
    )

    duplicate_path = (
        BASE_DIR / "data" / "duplicate_jobs.json"
    )

    save_jobs(
        duplicate_jobs,
        duplicate_path
    )

    target_jobs = [

        job for job in unique_jobs

        if job.get("target_role", False)

    ]

    print("\nDUPLICATE REMOVAL SUMMARY")

    print("-" * 60)

    print(
        "Original jobs:",
        len(jobs)
    )

    print(
        "Duplicate jobs removed:",
        len(duplicate_jobs)
    )

    print(
        "Unique jobs remaining:",
        len(unique_jobs)
    )

    print(
        "Target job opportunities:",
        len(target_jobs)
    )

    if duplicate_jobs:

        print("\nREMOVED DUPLICATES:")

        for job in duplicate_jobs:

            print(
                f" - {job.get('job_title', '')}"
                f" | {job.get('company', '')}"
                f" | {job['duplicate_reason']}"
            )

    print(
        f"\nUnique jobs saved to: {OUTPUT_PATH}"
    )

    print(
        f"\nDuplicate records saved to: {duplicate_path}"
    )

    print("\nDuplicate removal completed successfully!")

    print("=" * 60)


if __name__ == "__main__":

    main()
