
import json
import requests

from datetime import datetime, timezone

from job_collector import (
    OUTPUT_PATH,
    clean_html,
    identify_job_type,
    save_jobs
)


# ==========================================
# LEVER COMPANY JOB BOARDS
# ==========================================

LEVER_COMPANIES = {

    "Octopus Energy": (
        "octoenergy", "global"
    ),

    "Energy Vault": (
        "EnergyVault", "global"
    ),

    "Quantinuum": (
        "quantinuum", "eu"
    )

}


# ==========================================
# COLLECT LEVER JOBS
# ==========================================

def collect_lever_jobs(company, board, region):

    if region == "eu":

        base_url = "https://api.eu.lever.co"

    else:

        base_url = "https://api.lever.co"

    url = f"{base_url}/v0/postings/{board}"

    print(f"\nCollecting jobs from {company}...")

    postings = []

    skip = 0

    limit = 100

    # Retrieve all pages of vacancies.

    while True:

        response = requests.get(

            url,

            params={
                "mode": "json",
                "skip": skip,
                "limit": limit
            },

            timeout=30

        )

        response.raise_for_status()

        page = response.json()

        if not isinstance(page, list):

            raise ValueError(
                "Unexpected API response."
            )

        postings.extend(page)

        if len(page) < limit:

            break

        skip += len(page)


    collected_jobs = []

    for posting in postings:

        title = posting.get("text", "")

        categories = posting.get(
            "categories", {}
        ) or {}

        location = categories.get(
            "location", "Not specified"
        )

        commitment = categories.get(
            "commitment", ""
        )

        country = posting.get("country") or ""

        # Extract the job description.

        description_parts = [

            posting.get(
                "descriptionPlain", ""
            )

            or clean_html(
                posting.get("description", "")
            )

        ]

        # Extract requirements and other sections.

        for section in posting.get("lists", []):

            heading = section.get("text", "")

            content = clean_html(
                section.get("content", "")
            )

            description_parts.append(heading)

            description_parts.append(content)

        description_parts.append(

            posting.get(
                "additionalPlain", ""
            )

        )

        description = "\n".join(

            part for part in description_parts

            if part

        )

        job_type = identify_job_type(

            f"{title} {commitment}"

        )

        if job_type == "Other":

            if commitment.strip().lower() == "student":

                job_type = "Student role"


        job_record = {

            "job_id": (
                f"lever_{board}_"
                f"{posting.get('id', '')}"
            ),

            "company": company,

            "job_title": title,

            "location": location,

            "country_code": country,

            "all_locations": categories.get(
                "allLocations", []
            ),

            "job_type": job_type,

            "description": description,

            "apply_link": (
                posting.get("applyUrl")
                or posting.get("hostedUrl", "")
            ),

            "updated_at": "",

            "source": "Lever",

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

        return json.load(file)


# ==========================================
# MAIN PROGRAM
# ==========================================

def main():

    print("=" * 60)

    print("AI JOB SEARCH - LEVER JOB COLLECTOR")

    print("=" * 60)

    existing_jobs = load_existing_jobs()

    # Retain jobs collected from other sources.

    previous_jobs = [

        job for job in existing_jobs

        if job.get("source") != "Lever"

    ]

    lever_jobs = []

    failed_companies = []

    successful_sources = 0

    for company, settings in LEVER_COMPANIES.items():

        board, region = settings

        try:

            jobs = collect_lever_jobs(
                company,
                board,
                region
            )

            lever_jobs.extend(jobs)

            successful_sources += 1

        except (

            requests.RequestException,

            ValueError,

            KeyError,

            TypeError

        ) as error:

            failed_companies.append(company)

            print(
                f"Error collecting {company}: "
                f"{error}"
            )

    if successful_sources == 0:

        print("\nAll Lever sources failed.")

        print("Existing job data was not overwritten.")

        raise SystemExit(1)


    # Combine Greenhouse and Lever jobs.

    all_jobs = previous_jobs + lever_jobs

    save_jobs(all_jobs)

    target_jobs = [

        job for job in all_jobs

        if job.get("target_role", False)

    ]

    lever_target_jobs = [

        job for job in lever_jobs

        if job.get("target_role", False)

    ]

    print("\n" + "=" * 60)

    print("COMBINED JOB COLLECTION SUMMARY")

    print("=" * 60)

    print(
        "Previous non-Lever jobs:",
        len(previous_jobs)
    )

    print(
        "New Lever jobs:",
        len(lever_jobs)
    )

    print(
        "Successful Lever sources:",
        successful_sources
    )

    print(
        "Failed Lever sources:",
        len(failed_companies)
    )

    print(
        "Total combined jobs:",
        len(all_jobs)
    )

    print(
        "Lever target opportunities:",
        len(lever_target_jobs)
    )

    print(
        "Total target opportunities:",
        len(target_jobs)
    )

    print("\nNEW LEVER OPPORTUNITIES:")

    for number, job in enumerate(
        lever_target_jobs,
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

        print(
            "Warning: Collection is incomplete."
        )

    print(f"\nJobs saved to: {OUTPUT_PATH}")

    print("\nLever collection completed!")

    print("=" * 60)


if __name__ == "__main__":

    main()
