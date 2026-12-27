
import gmail_job_collector as collector

from bs4 import BeautifulSoup


# ==========================================
# SAMPLE LINKEDIN JOBS
# ==========================================

SAMPLE_JOB_IDS = {
    "4501181465",
    "4494648683",
    "4471463371"
}

inspected = set()

original_extractor = collector.extract_html_jobs


# ==========================================
# INSPECT EMAIL HTML STRUCTURE
# ==========================================

def inspect_html(html, jobs):

    soup = BeautifulSoup(html, "html.parser")

    for link in soup.find_all("a", href=True):

        job_id = collector.extract_linkedin_job_id(
            link["href"]
        )

        if job_id not in SAMPLE_JOB_IDS:
            continue

        segments = list(link.stripped_strings)

        if not segments:
            continue

        signature = (job_id, tuple(segments))

        if signature in inspected:
            continue

        inspected.add(signature)

        print("\n" + "=" * 60)

        print("JOB ID:", job_id)

        print("\nTEXT SEGMENTS:")

        for number, segment in enumerate(
            segments,
            start=1
        ):

            print(f"{number}. {segment}")

        print("\nHTML TEXT ELEMENTS:")

        for element in link.find_all(True):

            if element.find(True):
                continue

            text = element.get_text(
                separator=" ",
                strip=True
            )

            if text:

                print(
                    f"Tag: {element.name}"
                    f" | Text: {text}"
                )

        print("=" * 60)

    original_extractor(html, jobs)


# ==========================================
# MAIN PROGRAM
# ==========================================

def main():

    print("=" * 60)

    print("AI JOB SEARCH - EMAIL INSPECTOR")

    print("=" * 60)

    collector.extract_html_jobs = inspect_html

    jobs, processed, failed = (
        collector.collect_gmail_jobs()
    )

    print("\nEMAIL INSPECTION SUMMARY")

    print("=" * 60)

    print("Emails processed:", processed)

    print("Emails failed:", failed)

    print("Unique jobs found:", len(jobs))

    print(
        "Sample structures inspected:",
        len(inspected)
    )

    print("\nNo job files were modified.")

    print("Email inspection completed!")

    print("=" * 60)


if __name__ == "__main__":

    main()
