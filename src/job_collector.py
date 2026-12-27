
import json
import re
import html
import requests

from pathlib import Path
from datetime import datetime, timezone
from bs4 import BeautifulSoup


# ==========================================
# PROJECT PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"

OUTPUT_PATH = DATA_DIR / "collected_jobs.json"


# ==========================================
# COMPANY JOB BOARDS
# ==========================================

COMPANIES = {

    "Second Foundation": "secondfoundationgermany",

    "Marvel Fusion": "marvelfusion",

    "CMBlu Energy": "cmbluenergyag",

    "Isar Aerospace": "isaraerospace",

    "enmacc": "enmacc",

    "BW ESS": "bwessmanagementgmbh",

    "Engelhart": "engelhart",

    "PHENOGY": "phenogyag",

    "Systemiq": "systemiq"

}


# ==========================================
# TARGET JOB TYPES
# ==========================================

JOB_TYPE_KEYWORDS = {

    "Working Student": [

        "working student",
        "werkstudent",
        "werkstudentin",
        "werkstudierende",
        "student assistant"

    ],

    "Internship": [

        "intern",
        "internship",
        "praktikum",
        "praktikant",
        "praktikantin",
        "praktikantinnen"

    ],

    "Thesis": [

        "master thesis",
        "master's thesis",
        "masterarbeit",
        "bachelorarbeit",
        "abschlussarbeit",
        "thesis"

    ],

    "Research Assistant": [

        "research assistant",
        "student research assistant",
        "hiwi",
        "wissenschaftliche hilfskraft",
        "studentische hilfskraft"

    ]

}


# ==========================================
# CLEAN JOB DESCRIPTION
# ==========================================

def clean_html(raw_html):

    if not raw_html:

        return ""

    decoded_html = html.unescape(raw_html)

    soup = BeautifulSoup(
        decoded_html,
        "html.parser"
    )

    return soup.get_text(
        separator="\n",
        strip=True
    )


# ==========================================
# IDENTIFY JOB TYPE
# ==========================================

def identify_job_type(title):

    title = title.lower()

    matched_types = []

    for job_type, keywords in JOB_TYPE_KEYWORDS.items():

        for keyword in keywords:

            pattern = (
                r"\b"
                + re.escape(keyword)
                + r"\b"
            )

            if re.search(pattern, title):

                matched_types.append(job_type)

                break

    if matched_types:

        return ", ".join(matched_types)

    return "Other"


# ==========================================
# COLLECT JOBS FROM GREENHOUSE
# ==========================================

def collect_greenhouse_jobs(company_name, board_token):

    url = (
        "https://boards-api.greenhouse.io"
        f"/v1/boards/{board_token}/jobs"
    )

    print(f"\nCollecting jobs from {company_name}...")

    response = requests.get(

        url,

        params={
            "content": "true"
        },

        timeout=30

    )

    response.raise_for_status()

    job_data = response.json()

    collected_jobs = []

    for job in job_data["jobs"]:

        title = job.get("title", "")

        description = clean_html(
            job.get("content", "")
        )

        location = (
            job.get("location") or {}
        ).get("name", "Not specified")

        job_type = identify_job_type(title)

        job_record = {

            "job_id": (
                f"greenhouse_{board_token}_"
                f"{job.get('id', '')}"
            ),

            "company": company_name,

            "job_title": title,

            "location": location,

            "job_type": job_type,

            "description": description,

            "apply_link": job.get(
                "absolute_url", ""
            ),

            "updated_at": job.get(
                "updated_at", ""
            ),

            "source": "Greenhouse",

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
# SAVE JOBS TO JSON
# ==========================================

def save_jobs(jobs):

    DATA_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        OUTPUT_PATH,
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

    print("AI JOB SEARCH - JOB COLLECTOR")

    print("=" * 60)

    all_jobs = []

    failed_companies = []

    successful_sources = 0


    # ======================================
    # COLLECT JOBS FROM ALL COMPANIES
    # ======================================

    for company_name, board_token in COMPANIES.items():

        try:

            jobs = collect_greenhouse_jobs(

                company_name,

                board_token

            )

            all_jobs.extend(jobs)

            successful_sources += 1

        except (

            requests.RequestException,

            ValueError,

            KeyError,

            TypeError

        ) as error:

            print(
                f"Error collecting jobs "
                f"from {company_name}: {error}"
            )

            failed_companies.append(company_name)


    # ======================================
    # CHECK COLLECTION STATUS
    # ======================================

    if successful_sources == 0:

        print("\nAll job sources failed.")

        print("Previous job data was not overwritten.")

        raise SystemExit(1)


    # ======================================
    # SAVE COLLECTED JOBS
    # ======================================

    save_jobs(all_jobs)


    # ======================================
    # IDENTIFY TARGET JOB OPPORTUNITIES
    # ======================================

    target_jobs = [

        job for job in all_jobs

        if job["target_role"]

    ]


    # ======================================
    # PRINT COLLECTION SUMMARY
    # ======================================

    print("\n" + "=" * 60)

    print("JOB COLLECTION SUMMARY")

    print("=" * 60)

    print(
        "Companies configured:",
        len(COMPANIES)
    )

    print(
        "Successful sources:",
        successful_sources
    )

    print(
        "Total jobs collected:",
        len(all_jobs)
    )

    print(
        "Target job types found:",
        len(target_jobs)
    )

    print(
        "Failed sources:",
        len(failed_companies)
    )


    # ======================================
    # DISPLAY TARGET JOBS
    # ======================================

    print("\nTARGET JOB OPPORTUNITIES:")

    print("-" * 60)

    if not target_jobs:

        print(
            "No target job types were found "
            "in this collection."
        )

    for number, job in enumerate(

        target_jobs,

        start=1

    ):

        print(
            f"\n{number}. "
            f"{job['job_title']}"
        )

        print(
            f"   Company: {job['company']}"
        )

        print(
            f"   Location: {job['location']}"
        )

        print(
            f"   Job type: {job['job_type']}"
        )

        print(
            f"   Apply: {job['apply_link']}"
        )


    # ======================================
    # DISPLAY FAILED SOURCES
    # ======================================

    if failed_companies:

        print("\nWARNING: Collection is incomplete.")

        print(
            "Failed companies:",
            ", ".join(failed_companies)
        )


    # ======================================
    # FINAL OUTPUT
    # ======================================

    print(f"\nJobs saved to: {OUTPUT_PATH}")

    print("\nJob collection finished!")

    print("=" * 60)


if __name__ == "__main__":

    main()
