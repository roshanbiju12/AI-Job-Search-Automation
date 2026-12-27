
import json
import re
import unicodedata

from pathlib import Path
from collections import Counter


# ==========================================
# PROJECT PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"

INPUT_PATH = DATA_DIR / "filtered_jobs.json"

PRIORITY_PATH = DATA_DIR / "priority_jobs.json"

REVIEW_PATH = DATA_DIR / "relevance_review_jobs.json"

LOW_PRIORITY_PATH = DATA_DIR / "low_priority_jobs.json"

SUMMARY_PATH = DATA_DIR / "job_priority_summary.json"


# ==========================================
# HIGH-PRIORITY TECHNICAL FIELDS
# ==========================================

CORE_FIELDS = {

    "Battery Technology": [
        "battery",
        "batterie",
        "batteriespeicher",
        "bess",
        "state of health",
        "state of charge",
        "cell testing",
        "zelltesting",
        "zelltechnologie",
        "elektrochemie",
        "electrochemistry",
        "charging algorithm",
        "ladealgorithmus"
    ],

    "Hydrogen Technology": [
        "hydrogen",
        "wasserstoff",
        "fuel cell",
        "brennstoffzelle",
        "electrolyser",
        "electrolyzer",
        "elektrolyse"
    ],

    "Renewable Energy": [
        "renewable energy",
        "renewable energies",
        "erneuerbare energien",
        "photovoltaic",
        "photovoltaik",
        "solar energy",
        "solar technology",
        "wind energy",
        "windenergie",
        "virtual power plant",
        "virtuelles kraftwerk",
        "energy storage",
        "energiespeicher"
    ],

    "Thermal Engineering": [
        "heat pump",
        "warmepump",
        "waermepump",
        "thermodynam",
        "heat transfer",
        "warmeubertragung",
        "thermal management",
        "thermal engineering",
        "thermal simulation",
        "cooling system",
        "kuhlsystem",
        "thermal energy",
        "thermisch"
    ],

    "Materials Science": [
        "material science",
        "materials science",
        "materialwissenschaft",
        "material testing",
        "materialpruf",
        "werkstoff",
        "polymer",
        "graphene",
        "membrane",
        "membran",
        "thin film",
        "dunnschicht",
        "oberflachenbeschichtung",
        "epitaxie",
        "semiconductor",
        "halbleiter"
    ],

    "Recycling and Sustainability": [
        "recycling",
        "circular economy",
        "kreislaufwirtschaft",
        "life cycle assessment",
        "okobilanz",
        "decarbonization",
        "decarbonisation",
        "dekarbonisierung",
        "biofuel",
        "biopolymer",
        "energy efficiency",
        "energieeffizienz"
    ],

    "Energy Systems": [
        "energy systems",
        "energiesystem",
        "energietechnik",
        "energy technology",
        "power systems",
        "energy engineering",
        "grid integration",
        "netzintegration",
        "clean energy",
        "energy transition",
        "energiewende"
    ],

    "Laboratory and Testing": [
        "laboratory",
        "labor",
        "prufstand",
        "test engineering",
        "experimental",
        "experimentell",
        "insulating oil",
        "isolierol",
        "characterization",
        "charakterisierung",
        "lab accreditation",
        "laborakkreditierung"
    ]

}


# ==========================================
# RELATED ENGINEERING FIELDS
# ==========================================

RELATED_FIELDS = {

    "Mechanical Engineering": [
        "mechanical",
        "maschinenbau",
        "mechanisch",
        "mechatronik",
        "mechatronics",
        "konstruktion",
        "cad",
        "aircraft design",
        "product development",
        "produktentwicklung"
    ],

    "Manufacturing Engineering": [
        "manufacturing",
        "fertigung",
        "production engineering",
        "produktionstechnik",
        "process engineering",
        "verfahrenstechnik",
        "industrialization",
        "industrialisierung",
        "quality engineering",
        "qualitatsmanagement"
    ],

    "Modelling and Simulation": [
        "simulation",
        "modellierung",
        "modeling",
        "modelling",
        "cfd",
        "finite element",
        "systems engineering"
    ],

    "Data and Machine Learning": [
        "machine learning",
        "deep learning",
        "data analysis",
        "data analytics",
        "data science",
        "datenanalyse",
        "python",
        "zeitreihendaten",
        "time series",
        "quantitative analyst"
    ],

    "Automation and Electrical Engineering": [
        "automation",
        "automatisierung",
        "robotik",
        "robotics",
        "electrical engineering",
        "elektrotechnik",
        "power electronics",
        "leistungselektronik",
        "embedded software",
        "steuergerat",
        "sensorik"
    ],

    "Energy Markets": [
        "energy market",
        "energiemarkt",
        "energy trading",
        "stromhandel",
        "intraday trading"
    ]

}


# ==========================================
# CLEARLY UNRELATED FIELDS
# ==========================================

OUTSIDE_FIELDS = {

    "Human Resources": [
        "human resources",
        "hr recruiting",
        "hr betreuung",
        "talent attraction",
        "talent acquisition",
        "people and culture",
        "personalentwicklung",
        "fuhrungskrafteentwicklung"
    ],

    "Marketing and Communications": [
        "marketing",
        "social media",
        "paid social",
        "marketingkommunikation",
        "produktkommunikation",
        "video content",
        "eventmanagement"
    ],

    "Sales and Customer Service": [
        "outbound sales",
        "customer service",
        "sales performance",
        "sales operations",
        "kundenauftragsabwicklung",
        "booking manager"
    ],

    "Finance and Legal": [
        "accounting",
        "controlling",
        "credit operations",
        "legal counsel",
        "data protection",
        "tax accounting"
    ],

    "Purchasing and Procurement": [
        "strategischer einkauf",
        "strategischen einkauf",
        "materialfeldeinkauf",
        "projekteinkauf",
        "procurement",
        "purchasing"
    ],

    "Other": [
        "deutschsprachlehre",
        "unternehmenssicherheit",
        "corporate security",
        "e commerce",
        "e-commerce"
    ]

}


# ==========================================
# NORMALIZE ENGLISH AND GERMAN TEXT
# ==========================================

def normalize(text):

    text = str(text or "").casefold()

    text = unicodedata.normalize("NFKD", text)

    text = "".join(
        char for char in text
        if not unicodedata.combining(char)
    )

    text = re.sub(
        r"[^a-z0-9]+",
        " ",
        text
    )

    return " ".join(text.split())


# ==========================================
# DETECT RELEVANT FIELDS
# ==========================================

def detect_fields(text, dictionary):

    text = normalize(text)

    detected = []

    for field, keywords in dictionary.items():

        for keyword in keywords:

            keyword = normalize(keyword)

            if len(keyword) <= 3:

                found = bool(
                    re.search(
                        r"\b" + re.escape(keyword) + r"\b",
                        text
                    )
                )

            else:

                found = keyword in text

            if found:

                detected.append(field)

                break

    return detected


# ==========================================
# CLASSIFY JOB PRIORITY
# ==========================================

def classify_job(job):

    title = normalize(
        job.get("job_title", "")
    )

    core = detect_fields(
        title,
        CORE_FIELDS
    )

    related = detect_fields(
        title,
        RELATED_FIELDS
    )

    outside = detect_fields(
        title,
        OUTSIDE_FIELDS
    )

    # Doctoral positions are not master's theses.

    if re.match(
        r"^(phd|doctoral|doctorate|doktorand)",
        title
    ):

        priority = "Outside target"
        reason = "Doctoral position"

    # Mixed technical and non-technical titles
    # should not be automatically rejected.

    elif outside and (core or related):

        priority = "Manual review"
        reason = "Mixed technical and business role"

    elif core:

        priority = "High priority"
        reason = "Direct target-field relevance"

    elif related:

        priority = "Related engineering"
        reason = "Transferable technical relevance"

    elif outside:

        priority = "Outside target"
        reason = "Title indicates unrelated field"

    else:

        priority = "Manual review"
        reason = "Insufficient information from title"

    return {
        "priority": priority,
        "reason": reason,
        "core_fields": core,
        "related_fields": related,
        "outside_fields": outside
    }


# ==========================================
# SAVE JSON FILE
# ==========================================

def save_json(data, path):

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False
        )


# ==========================================
# MAIN PROGRAM
# ==========================================

def main():

    print("=" * 60)

    print("AI JOB SEARCH - INTELLIGENT PRIORITIZATION")

    print("=" * 60)

    if not INPUT_PATH.exists():

        raise SystemExit(
            "filtered_jobs.json not found. "
            "Run filter_jobs.py first."
        )

    with open(
        INPUT_PATH,
        "r",
        encoding="utf-8"
    ) as file:

        jobs = json.load(file)

    if not isinstance(jobs, list):

        raise ValueError(
            "Invalid filtered job database."
        )

    priority_jobs = []

    review_jobs = []

    low_priority_jobs = []

    priority_summary = []

    counts = Counter()

    for job in jobs:

        classification = classify_job(job)

        priority = classification["priority"]

        counts[priority] += 1

        # Preserve original job records so that
        # existing AI cache fingerprints still work.

        summary = {

            "job_id": job.get("job_id", ""),

            "job_title": job.get("job_title", ""),

            "company": job.get("company", ""),

            "location": job.get("location", ""),

            "apply_link": job.get("apply_link", ""),

            **classification

        }

        priority_summary.append(summary)

        if priority in {
            "High priority",
            "Related engineering"
        }:

            priority_jobs.append(
                (job, classification)
            )

        elif priority == "Manual review":

            review_jobs.append(job)

        else:

            low_priority_jobs.append(job)

    # Directly relevant jobs appear first.

    priority_jobs.sort(

        key=lambda item: (

            item[1]["priority"] != "High priority",

            -len(item[1]["core_fields"]),

            -len(item[1]["related_fields"]),

            item[0].get("job_title", "").casefold()

        )

    )

    shortlisted_jobs = [

        job for job, classification
        in priority_jobs

    ]

    # Save separate datasets without modifying
    # the original filtered job database.

    save_json(
        shortlisted_jobs,
        PRIORITY_PATH
    )

    save_json(
        review_jobs,
        REVIEW_PATH
    )

    save_json(
        low_priority_jobs,
        LOW_PRIORITY_PATH
    )

    save_json(
        priority_summary,
        SUMMARY_PATH
    )

    print("\nJOB PRIORITIZATION SUMMARY")

    print("=" * 60)

    print(
        "Total filtered jobs:",
        len(jobs)
    )

    print(
        "High-priority jobs:",
        counts["High priority"]
    )

    print(
        "Related engineering jobs:",
        counts["Related engineering"]
    )

    print(
        "Jobs requiring manual review:",
        counts["Manual review"]
    )

    print(
        "Jobs outside target fields:",
        counts["Outside target"]
    )

    print(
        "Total shortlisted for AI:",
        len(shortlisted_jobs)
    )

    print("\nTOP 20 PRIORITY OPPORTUNITIES:")

    for number, item in enumerate(
        priority_jobs[:20],
        start=1
    ):

        job, classification = item

        print(
            f"\n{number}. "
            f"{job.get('job_title', '')}"
        )

        print(
            "Company:",
            job.get("company", "")
        )

        print(
            "Location:",
            job.get("location", "")
        )

        print(
            "Priority:",
            classification["priority"]
        )

        print(
            "Relevant fields:",
            ", ".join(
                classification["core_fields"]
                + classification["related_fields"]
            )
        )

        print(
            "Apply:",
            job.get("apply_link", "")
        )

    print("\nOUTPUT FILES:")

    print(PRIORITY_PATH)
    print(REVIEW_PATH)
    print(LOW_PRIORITY_PATH)
    print(SUMMARY_PATH)

    print("\nJob prioritization completed!")

    print("=" * 60)


if __name__ == "__main__":

    main()
