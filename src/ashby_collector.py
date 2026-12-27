
import json
import os
import re
import hashlib
import requests

from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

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


# ==========================================
# ASHBY COMPANY JOB BOARDS
# ==========================================

ASHBY_COMPANIES = {

    "Munich Electrification": "munich-electrification",

    "VAERIDION": "vaeridion",

    "Enpal": "enpal",

    "Reonic": "reonic",

    "Furo": "furo"

}


# ==========================================
# IDENTIFY JOB TYPE
# ==========================================

def identify_ashby_job_type(title, employment_type):

    job_type = identify_job_type(title)

    if job_type != "Other":

        return job_type

    title_lower = title.casefold()

    if re.search(
        r"\b(intern|internship|praktikum|praktikant\w*)\b",
        title_lower
    ):

        return "Internship"

    if employment_type.casefold() == "intern":

        return "Internship"

    if any(
        keyword in title_lower
        for keyword in [
            "working student",
            "werkstudent",
            "werkstudierend"
        ]
    ):

        return "Working Student"

    if any(
        keyword in title_lower
        for keyword in [
            "master thesis",
            "master's thesis",
            "masterarbeit",
            "abschlussarbeit"
        ]
    ):

        return "Thesis"

    return "Other"


# ==========================================
# FORMAT LOCATION
# ==========================================

def format_location(location, address):

    location = str(location or "").strip()

    address = address or {}

    country = str(
        address.get("addressCountry") or ""
    ).strip()

    if not location:

        location = ", ".join(

            str(address.get(field) or "").strip()

            for field in [
                "addressLocality",
                "addressRegion",
                "addressCountry"
            ]

            if address.get(field)

        )

    elif country:

        country_pattern = (
            r"(?<!\w)"
            + re.escape(country)
            + r"(?!\w)"
        )

        if not re.search(
            country_pattern,
            location,
            flags=re.IGNORECASE
        ):

            location = f"{location}, {country}"

    return location or "Not specified"


# ==========================================
# GENERATE STABLE JOB ID
# ==========================================

def generate_job_id(board, posting):

    posting_url = (
        posting.get("jobUrl")
        or posting.get("applyUrl")
        or ""
    )

    path = urlparse(posting_url).path

    parts = [

        part for part in path.split("/")

        if part and part != "apply"

    ]

    if len(parts) >= 2:

        identifier = parts[-1]

    else:

        identifier = hashlib.sha256(

            posting_url.encode("utf-8")

        ).hexdigest()[:24]

    return f"ashby_{board}_{identifier}"


# ==========================================
# COLLECT ASHBY JOBS
# ==========================================

def collect_ashby_jobs(company, board):

    url = (
        "https://api.ashbyhq.com"
        f"/posting-api/job-board/{board}"
    )

    print(f"\nCollecting jobs from {company}...")

    response = requests.get(

        url,

        params={
            "includeCompensation": "false"
        },

        timeout=30

    )

    response.raise_for_status()

    payload = response.json()

    if not isinstance(payload, dict):

        raise ValueError(
            "Unexpected Ashby API response."
        )

    postings = payload.get("jobs")

    if not isinstance(postings, list):

        raise ValueError(
            "Ashby jobs list was not found."
        )

    collected_jobs = []

    for posting in postings:

        # Ignore unlisted vacancies.

        if posting.get("isListed") is False:

            continue

        title = str(
            posting.get("title") or ""
        ).strip()

        apply_link = (

            posting.get("applyUrl")

            or posting.get("jobUrl")

            or ""

        )

        if not title or not apply_link:

            continue

        employment_type = str(
            posting.get("employmentType") or ""
        )

        # Extract primary location.

        postal_address = (

            (posting.get("address") or {})

            .get("postalAddress") or {}

        )

        location = format_location(

            posting.get("location"),

            postal_address

        )

        country = str(

            postal_address.get("addressCountry")

            or ""

        ).strip()

        # Extract country code if available.

        country_code = (

            country.upper()

            if len(country) in {2, 3}
            and country.isalpha()

            else ""

        )

        # Extract alternative locations.

        all_locations = [location]

        for secondary in (
            posting.get("secondaryLocations") or []
        ):

            secondary_address = (
                secondary.get("address") or {}
            )

            secondary_location = format_location(

                secondary.get("location"),

                secondary_address

            )

            if secondary_location not in all_locations:

                all_locations.append(
                    secondary_location
                )

        # Extract the full job description.

        description = (

            posting.get("descriptionPlain")

            or clean_html(
                posting.get("descriptionHtml") or ""
            )

        )

        job_type = identify_ashby_job_type(

            title,

            employment_type

        )

        # Use the same structure as the
        # Greenhouse and Lever collectors.

        job_record = {

            "job_id": generate_job_id(
                board,
                posting
            ),

            "company": company,

            "job_title": title,

            "location": location,

            "country_code": country_code,

            "all_locations": all_locations,

            "job_type": job_type,

            "employment_type": employment_type,

            "department": (
                posting.get("department") or ""
            ),

            "team": (
                posting.get("team") or ""
            ),

            "workplace_type": (
                posting.get("workplaceType") or ""
            ),

            "is_remote": (
                posting.get("isRemote", False)
            ),

            "description": description,

            "apply_link": apply_link,

            "updated_at": (
                posting.get("publishedAt") or ""
            ),

            "source": "Ashby",

            "target_role": job_type != "Other",

            "collected_at": datetime.now(
                timezone.utc
            ).isoformat()

        }

        collected_jobs.append(job_record)

    print(
        f"Successfully collected "
        f"{len(collected_jobs)} jobs."
    )

    return collected_jobs


# ==========================================
# LOAD EXISTING JOB DATA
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
# SAFELY SAVE COMBINED JOB DATA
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

    print("AI JOB SEARCH - ASHBY JOB COLLECTOR")

    print("=" * 60)

    existing_jobs = load_existing_jobs()

    # Retain Greenhouse, Lever and any
    # other previously collected sources.

    previous_jobs = [

        job for job in existing_jobs

        if job.get("source") != "Ashby"

    ]

    previous_ashby_jobs = [

        job for job in existing_jobs

        if job.get("source") == "Ashby"

    ]

    ashby_jobs = []

    successful_companies = []

    failed_companies = []

    # Collect vacancies from each company.

    for company, board in ASHBY_COMPANIES.items():

        try:

            jobs = collect_ashby_jobs(

                company,

                board

            )

            ashby_jobs.extend(jobs)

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

            failed_companies.append(
                company
            )

            print(
                f"Error collecting {company}: "
                f"{error}"
            )

    # Protect existing data if every
    # Ashby company request fails.

    if not successful_companies:

        print(
            "\nAll Ashby sources failed."
        )

        print(
            "Existing job data was not overwritten."
        )

        raise SystemExit(1)

    # Preserve previously collected jobs
    # from companies whose requests failed.

    retained_jobs = [

        job for job in previous_ashby_jobs

        if job.get("company")
        not in successful_companies

    ]

    if retained_jobs:

        print(
            f"\nRetaining {len(retained_jobs)} "
            "previous Ashby records. "
            "These vacancies may need verification."
        )

    # Combine every recruitment source.

    all_jobs = (

        previous_jobs

        + retained_jobs

        + ashby_jobs

    )

    save_jobs(all_jobs)

    target_jobs = [

        job for job in all_jobs

        if job.get("target_role", False)

    ]

    ashby_target_jobs = [

        job for job in ashby_jobs

        if job.get("target_role", False)

    ]

    # ======================================
    # COLLECTION SUMMARY
    # ======================================

    print("\n" + "=" * 60)

    print("ASHBY JOB COLLECTION SUMMARY")

    print("=" * 60)

    print(
        "Previous non-Ashby jobs:",
        len(previous_jobs)
    )

    print(
        "New Ashby jobs:",
        len(ashby_jobs)
    )

    print(
        "Successful Ashby sources:",
        len(successful_companies)
    )

    print(
        "Failed Ashby sources:",
        len(failed_companies)
    )

    print(
        "Retained previous Ashby records:",
        len(retained_jobs)
    )

    print(
        "Total combined jobs:",
        len(all_jobs)
    )

    print(
        "Ashby target opportunities:",
        len(ashby_target_jobs)
    )

    print(
        "Total target opportunities:",
        len(target_jobs)
    )

    # ======================================
    # DISPLAY NEW TARGET OPPORTUNITIES
    # ======================================

    print("\nNEW ASHBY OPPORTUNITIES:")

    for number, job in enumerate(

        ashby_target_jobs,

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
            "Workplace:",
            job["workplace_type"]
        )

        print(
            "Apply:",
            job["apply_link"]
        )

    # ======================================
    # DISPLAY FAILED SOURCES
    # ======================================

    if failed_companies:

        print(
            "\nFailed companies:",
            ", ".join(failed_companies)
        )

        print(
            "Warning: Collection is incomplete."
        )

    print(
        f"\nJobs saved to:\n{OUTPUT_PATH}"
    )

    print(
        "\nAshby collection completed!"
    )

    print("=" * 60)


if __name__ == "__main__":

    main()
