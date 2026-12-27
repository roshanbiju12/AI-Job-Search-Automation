
import json
import re

from pathlib import Path
from collections import Counter


# ==========================================
# PROJECT PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"

INPUT_PATH = DATA_DIR / "unique_jobs.json"

OUTPUT_PATH = DATA_DIR / "filtered_jobs.json"

EXCLUDED_PATH = DATA_DIR / "excluded_jobs.json"

REVIEW_PATH = DATA_DIR / "location_review_jobs.json"


# ==========================================
# TARGET COUNTRIES
# ==========================================

TARGET_COUNTRIES = {
    "Germany",
    "Netherlands",
    "Switzerland"
}


# ==========================================
# COUNTRY CODES
# ==========================================

COUNTRY_CODES = {

    "DE": "Germany",
    "DEU": "Germany",

    "NL": "Netherlands",
    "NLD": "Netherlands",

    "CH": "Switzerland",
    "CHE": "Switzerland",

    "US": "United States",
    "USA": "United States",

    "UK": "United Kingdom",
    "GB": "United Kingdom",
    "GBR": "United Kingdom",

    "SE": "Sweden",
    "SWE": "Sweden",

    "NO": "Norway",
    "NOR": "Norway",

    "DK": "Denmark",
    "DNK": "Denmark",

    "FI": "Finland",
    "FIN": "Finland",

    "AT": "Austria",
    "FR": "France",
    "IT": "Italy",
    "ES": "Spain",
    "BE": "Belgium",
    "CA": "Canada",
    "IN": "India",
    "JP": "Japan",
    "AU": "Australia",
    "PL": "Poland",
    "IE": "Ireland",
    "PT": "Portugal",
    "CZ": "Czech Republic",
    "LU": "Luxembourg",
    "CN": "China",
    "SG": "Singapore"

}


# ==========================================
# COUNTRY NAME KEYWORDS
# ==========================================

COUNTRY_KEYWORDS = {

    "Germany": [
        "germany",
        "deutschland",
        "allemagne"
    ],

    "Netherlands": [
        "netherlands",
        "nederland",
        "niederlande",
        "holland"
    ],

    "Switzerland": [
        "switzerland",
        "schweiz",
        "suisse",
        "svizzera"
    ],

    "United States": [
        "united states",
        "usa"
    ],

    "United Kingdom": [
        "united kingdom",
        "great britain",
        "england",
        "scotland",
        "wales"
    ],

    "Sweden": [
        "sweden",
        "schweden",
        "sverige"
    ],

    "Norway": [
        "norway",
        "norwegen",
        "norge"
    ],

    "Denmark": [
        "denmark",
        "dänemark",
        "danmark"
    ],

    "Finland": [
        "finland",
        "finnland",
        "suomi"
    ],

    "Austria": [
        "austria",
        "österreich"
    ],

    "France": [
        "france",
        "frankreich"
    ],

    "Italy": [
        "italy",
        "italien",
        "italia"
    ],

    "Spain": [
        "spain",
        "spanien",
        "españa"
    ],

    "Belgium": [
        "belgium",
        "belgien",
        "belgië"
    ],

    "Canada": [
        "canada",
        "kanada"
    ],

    "India": [
        "india",
        "indien"
    ],

    "Japan": [
        "japan"
    ],

    "Australia": [
        "australia",
        "australien"
    ],

    "Poland": [
        "poland",
        "polen",
        "polska"
    ],

    "Ireland": [
        "ireland",
        "irland"
    ],

    "Portugal": [
        "portugal"
    ],

    "Czech Republic": [
        "czech republic",
        "czechia",
        "tschechien"
    ],

    "Luxembourg": [
        "luxembourg",
        "luxemburg"
    ],

    "China": [
        "china"
    ],

    "Singapore": [
        "singapore",
        "singapur"
    ]

}


# ==========================================
# CITY-BASED LOCATION IDENTIFICATION
# ==========================================

CITY_KEYWORDS = {

    "Germany": [

        "berlin",
        "munich",
        "münchen",
        "muenchen",
        "erlangen",
        "nuremberg",
        "nürnberg",
        "nuernberg",
        "fürth",
        "stuttgart",
        "hamburg",
        "frankfurt",
        "dresden",
        "leipzig",
        "aachen",
        "karlsruhe",
        "darmstadt",
        "freiburg",
        "regensburg",
        "ingolstadt",
        "wolfsburg",
        "augsburg",
        "bremen",
        "hanover",
        "hannover",
        "düsseldorf",
        "duesseldorf",
        "dortmund",
        "cologne",
        "köln",
        "koeln",
        "bonn",
        "jena",
        "potsdam",
        "greifswald",
        "parsdorf",
        "ottobrunn",
        "garching",
        "freising",
        "ulm",
        "mannheim",
        "heidelberg",
        "essen",
        "bochum",
        "kassel",
        "magdeburg",
        "kiel",
        "rostock",
        "saarbrücken",
        "wuppertal",
        "würzburg",
        "chemnitz",
        "reutlingen",
        "tübingen",
        "heilbronn",
        "bayreuth",
        "bavaria",
        "bayern"

    ],

    "Netherlands": [

        "amsterdam",
        "rotterdam",
        "eindhoven",
        "utrecht",
        "delft",
        "the hague",
        "den haag",
        "groningen",
        "enschede",
        "arnhem",
        "nijmegen",
        "tilburg",
        "maastricht",
        "leiden",
        "veldhoven",
        "wageningen",
        "breda",
        "apeldoorn",
        "almere"

    ],

    "Switzerland": [

        "zurich",
        "zürich",
        "zuerich",
        "basel",
        "bern",
        "geneva",
        "genève",
        "lausanne",
        "winterthur",
        "zug",
        "lucerne",
        "luzern",
        "st. gallen",
        "baden bei zürich",
        "lugano",
        "dübendorf",
        "villigen",
        "aarau",
        "spreitenbach",
        "schaffhausen"

    ],

    "United Kingdom": [

        "london",
        "manchester",
        "oxford",
        "cambridge",
        "edinburgh",
        "bristol",
        "birmingham",
        "glasgow"

    ],

    "United States": [

        "new york",
        "san francisco",
        "los angeles",
        "houston",
        "boulder",
        "broomfield",
        "albuquerque",
        "seattle",
        "chicago",
        "austin",
        "san diego"

    ],

    "Sweden": [

        "kiruna",
        "norrbotten",
        "stockholm",
        "gothenburg",
        "göteborg",
        "malmö",
        "uppsala",
        "luleå",
        "skellefteå",
        "västerås"

    ],

    "Norway": [

        "oslo",
        "bergen",
        "trondheim",
        "stavanger"

    ],

    "Denmark": [

        "copenhagen",
        "københavn",
        "aarhus",
        "odense",
        "aalborg"

    ],

    "Finland": [

        "helsinki",
        "espoo",
        "tampere",
        "turku"

    ],

    "Austria": [

        "vienna",
        "wien",
        "graz",
        "linz",
        "salzburg",
        "innsbruck"

    ],

    "France": [

        "paris",
        "lyon",
        "grenoble",
        "toulouse",
        "marseille"

    ]

}


# ==========================================
# TEXT MATCHING
# ==========================================

def contains_keyword(text, keyword):

    pattern = (
        r"(?<!\w)"
        + re.escape(keyword.casefold())
        + r"(?!\w)"
    )

    return bool(
        re.search(pattern, text.casefold())
    )


# ==========================================
# DETECT EXPLICIT COUNTRY INFORMATION
# ==========================================

def detect_explicit_countries(text):

    detected = set()

    for country, keywords in COUNTRY_KEYWORDS.items():

        if any(
            contains_keyword(text, keyword)
            for keyword in keywords
        ):

            detected.add(country)

    # Recognize country codes such as:
    # Berlin (DE), US Broomfield, UK London.

    for code, country in COUNTRY_CODES.items():

        pattern = (
            r"(?:^|[\s,(;/])"
            + re.escape(code)
            + r"(?=$|[\s,);/])"
        )

        if re.search(pattern, text):

            detected.add(country)

    return detected


# ==========================================
# DETECT COUNTRIES FROM CITY NAMES
# ==========================================

def detect_city_countries(text):

    detected = set()

    for country, cities in CITY_KEYWORDS.items():

        if any(
            contains_keyword(text, city)
            for city in cities
        ):

            detected.add(country)

    return detected


# ==========================================
# IDENTIFY JOB COUNTRY
# ==========================================

def identify_country(job):

    location = str(
        job.get("location") or ""
    )

    country_code = str(
        job.get("country_code") or ""
    ).strip().upper()

    all_locations = job.get(
        "all_locations", []
    ) or []

    if not isinstance(all_locations, list):

        all_locations = [all_locations]

    location_texts = [location]

    for item in all_locations:

        if isinstance(item, str):

            location_texts.append(item)

    explicit_countries = set()

    # Structured country information
    # provided by the recruitment platform.

    if country_code in COUNTRY_CODES:

        explicit_countries.add(
            COUNTRY_CODES[country_code]
        )

    elif (
        re.fullmatch(r"[A-Z]{2}", country_code)
        and country_code not in {"EU", "XX", "ZZ"}
    ):

        explicit_countries.add(
            f"Other country ({country_code})"
        )

    # Check primary and alternative locations.

    for text in location_texts:

        explicit_countries.update(
            detect_explicit_countries(text)
        )

    # Explicit country information is preferred
    # over city-based identification.

    if explicit_countries:

        return (
            explicit_countries,
            "Country information"
        )

    city_countries = set()

    for text in location_texts:

        city_countries.update(
            detect_city_countries(text)
        )

    if city_countries:

        return (
            city_countries,
            "City-based identification"
        )

    return set(), "Location unclear"


# ==========================================
# FILTER JOBS
# ==========================================

def filter_jobs(jobs):

    included = []

    excluded = []

    manual_review = []

    for job in jobs:

        record = dict(job)

        countries, method = identify_country(job)

        record["detected_countries"] = sorted(
            countries
        )

        record["country_detection_method"] = method

        target_matches = countries.intersection(
            TARGET_COUNTRIES
        )

        outside_matches = countries - TARGET_COUNTRIES

        title = str(
            job.get("job_title") or ""
        )

        title_countries = detect_explicit_countries(
            title
        )

        # Multiple countries containing both
        # target and non-target countries.

        if target_matches and outside_matches:

            record["location_filter_status"] = (
                "Multiple countries - verify location"
            )

            manual_review.append(record)

        # Jobs inside target countries.

        elif target_matches:

            record["location_filter_status"] = (
                "Target country"
            )

            included.append(record)

        # Conflicting job title and location.

        elif (
            outside_matches
            and title_countries.intersection(
                TARGET_COUNTRIES
            )
        ):

            record["location_filter_status"] = (
                "Conflicting title and location"
            )

            manual_review.append(record)

        # Jobs outside target countries.

        elif outside_matches:

            record["location_filter_status"] = (
                "Outside target countries"
            )

            excluded.append(record)

        # Unclear locations.

        else:

            record["location_filter_status"] = (
                "Location needs verification"
            )

            manual_review.append(record)

    return included, excluded, manual_review


# ==========================================
# SAVE JSON FILE
# ==========================================

def save_json(records, path):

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
            records,
            file,
            indent=4,
            ensure_ascii=False
        )


# ==========================================
# MAIN PROGRAM
# ==========================================

def main():

    print("=" * 60)

    print("AI JOB SEARCH - COUNTRY FILTER V1.1")

    print("=" * 60)

    if not INPUT_PATH.exists():

        raise FileNotFoundError(
            "unique_jobs.json not found. "
            "Run deduplicate_jobs.py first."
        )

    with open(
        INPUT_PATH,
        "r",
        encoding="utf-8"
    ) as file:

        all_jobs = json.load(file)

    # Only process the preferred job types.

    target_jobs = [

        job for job in all_jobs

        if job.get("target_role", False)

    ]

    included, excluded, manual_review = filter_jobs(
        target_jobs
    )

    # Save the three separate datasets.

    save_json(included, OUTPUT_PATH)

    save_json(excluded, EXCLUDED_PATH)

    save_json(manual_review, REVIEW_PATH)

    # ======================================
    # DISPLAY SUMMARY
    # ======================================

    print("\nCOUNTRY FILTER SUMMARY")

    print("=" * 60)

    print(
        "Total unique jobs:",
        len(all_jobs)
    )

    print(
        "Target job types:",
        len(target_jobs)
    )

    print(
        "Jobs inside target countries:",
        len(included)
    )

    print(
        "Jobs outside target countries:",
        len(excluded)
    )

    print(
        "Jobs requiring location review:",
        len(manual_review)
    )

    country_counts = Counter()

    for job in included:

        for country in job["detected_countries"]:

            country_counts[country] += 1

    print("\nJOBS BY TARGET COUNTRY:")

    for country in sorted(TARGET_COUNTRIES):

        print(
            f" - {country}: "
            f"{country_counts[country]}"
        )

    # ======================================
    # INCLUDED OPPORTUNITIES
    # ======================================

    print("\nTARGET JOB OPPORTUNITIES:")

    for number, job in enumerate(
        included,
        start=1
    ):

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
            "Country:",
            ", ".join(
                job["detected_countries"]
            )
        )

        print(
            "Apply:",
            job.get("apply_link", "")
        )

    # ======================================
    # EXCLUDED OPPORTUNITIES
    # ======================================

    if excluded:

        print("\nEXCLUDED JOB OPPORTUNITIES:")

        for job in excluded:

            print(
                f" - {job.get('job_title', '')}"
                f" | {job.get('location', '')}"
                f" | "
                f"{', '.join(job['detected_countries'])}"
            )

    # ======================================
    # MANUAL REVIEW OPPORTUNITIES
    # ======================================

    if manual_review:

        print("\nJOBS REQUIRING LOCATION REVIEW:")

        for job in manual_review:

            print(
                f" - {job.get('job_title', '')}"
                f" | {job.get('location', '')}"
                f" | {job['location_filter_status']}"
            )

    # ======================================
    # OUTPUT FILES
    # ======================================

    print("\nFiltered jobs saved to:")

    print(OUTPUT_PATH)

    print("\nExcluded jobs saved to:")

    print(EXCLUDED_PATH)

    print("\nLocation review jobs saved to:")

    print(REVIEW_PATH)

    print("\nCountry filtering completed successfully!")

    print("=" * 60)


if __name__ == "__main__":

    main()
