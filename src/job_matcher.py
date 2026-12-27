
import json
import re
import unicodedata

from pathlib import Path
from profile_builder import SKILL_KEYWORDS


# ==========================================
# PROJECT PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

PROFILE_PATH = (
    BASE_DIR / "profile" / "candidate_profile.json"
)

JOBS_PATH = (
    BASE_DIR / "data" / "unique_jobs.json"
)

OUTPUT_PATH = (
    BASE_DIR / "data" / "matched_jobs.json"
)


# ==========================================
# EXPERIENCE WEIGHTS
# ==========================================

EXPERIENCE_WEIGHTS = {
    "Professional": 1.00,
    "Project": 0.85,
    "Academic": 0.75,
    "Additional": 0.65
}


# ==========================================
# ADDITIONAL JOB SEARCH KEYWORDS
# ==========================================

# Include German terminology and skills
# that may not be present in the candidate CV.

ADDITIONAL_KEYWORDS = {

    "Mechanical Engineering": [
        "maschinenbau"
    ],

    "Battery Technology": [
        "bess",
        "battery energy storage system",
        "batteriespeicher",
        "batterietechnik",
        "batteriezellen"
    ],

    "Battery Degradation Analysis": [
        "batteriealterung",
        "battery degradation",
        "cell ageing"
    ],

    "Energy Storage": [
        "energiespeicher",
        "energiespeicherung"
    ],

    "Renewable Energy": [
        "erneuerbare energien",
        "erneuerbare energie"
    ],

    "Hydrogen Technology": [
        "wasserstoff",
        "brennstoffzellen",
        "elektrolyse"
    ],

    "Material Testing": [
        "werkstoffprüfung",
        "materialprüfung",
        "material testing"
    ],

    "Material Science": [
        "werkstoffwissenschaft",
        "materialwissenschaft"
    ],

    "Laboratory Testing": [
        "laborarbeit",
        "laborerfahrung",
        "laboratory support",
        "laboratory experience",
        "laboratory work"
    ],

    "Photovoltaics": [
        "photovoltaik",
        "solar cells",
        "solarzellen"
    ],

    "Data Analysis": [
        "datenanalyse",
        "data analytics",
        "data evaluation",
        "datenauswertung"
    ],

    "Machine Learning": [
        "maschinelles lernen"
    ],

    "Data Visualization": [
        "datenvisualisierung"
    ],

    "Sustainability": [
        "nachhaltigkeit"
    ],

    "Recycling": [
        "kreislaufwirtschaft"
    ],

    "Thermodynamics": [
        "thermodynamik"
    ],

    "Heat Transfer": [
        "wärmeübertragung"
    ],

    "Microsoft Excel": [
        "ms excel",
        "microsoft excel"
    ],

    "CAD": [
        "cad konstruktion",
        "computer-aided design"
    ],

    # Additional skills employers may request.

    "MATLAB": [
        "matlab"
    ],

    "Simulink": [
        "simulink"
    ],

    "SQL": [
        "sql"
    ],

    "Power BI": [
        "power bi"
    ],

    "SAP": [
        "sap"
    ],

    "ANSYS": [
        "ansys"
    ],

    "COMSOL": [
        "comsol"
    ],

    "SolidWorks": [
        "solidworks"
    ],

    "AutoCAD": [
        "autocad"
    ],

    "CATIA": [
        "catia"
    ],

    "CFD": [
        "cfd",
        "computational fluid dynamics"
    ],

    "Battery Management Systems": [
        "battery management system",
        "battery management systems",
        "bms"
    ],

    "Electrical Engineering": [
        "electrical engineering",
        "elektrotechnik"
    ],

    "Project Management": [
        "project management",
        "projektmanagement"
    ],

    "Supply Chain Management": [
        "supply chain management",
        "supply chain"
    ],

    "Procurement": [
        "procurement",
        "einkauf",
        "beschaffung"
    ],

    "Logistics": [
        "logistics",
        "logistik"
    ],

    "Inventory Management": [
        "inventory management",
        "inventory",
        "bestandsmanagement"
    ],

    "Artificial Intelligence": [
        "artificial intelligence",
        "ai",
        "künstliche intelligenz"
    ],

    "Legal Studies": [
        "legal trainee",
        "legal research",
        "law degree",
        "legal studies",
        "rechtswissenschaften",
        "jura"
    ]

}


# ==========================================
# MERGE SKILL DICTIONARIES
# ==========================================

def build_skill_dictionary():

    combined = {
        skill: list(keywords)
        for skill, keywords
        in SKILL_KEYWORDS.items()
    }

    for skill, keywords in ADDITIONAL_KEYWORDS.items():

        combined.setdefault(skill, [])

        combined[skill].extend(keywords)

    return combined


JOB_SKILLS = build_skill_dictionary()


# ==========================================
# LOAD JSON FILES
# ==========================================

def load_json(path):

    if not path.exists():

        raise FileNotFoundError(
            f"Required file not found: {path}"
        )

    with open(path, "r", encoding="utf-8") as file:

        return json.load(file)


# ==========================================
# NORMALIZE TEXT
# ==========================================

def normalize_text(text):

    text = unicodedata.normalize(
        "NFKC", text or ""
    ).casefold()

    text = re.sub(
        r"[‐‑–—]", "-", text
    )

    return " ".join(text.split())


# ==========================================
# DETECT SKILLS IN JOB DESCRIPTION
# ==========================================

def detect_job_skills(text):

    text = normalize_text(text)

    detected_skills = []

    for skill, keywords in JOB_SKILLS.items():

        for keyword in keywords:

            keyword = normalize_text(keyword)

            pattern = (
                r"(?<!\w)"
                + re.escape(keyword)
                + r"(?!\w)"
            )

            if re.search(pattern, text):

                detected_skills.append(skill)

                break

    return sorted(set(detected_skills))


# ==========================================
# EXTRACT QUALIFICATION SECTION
# ==========================================

REQUIREMENT_HEADINGS = {
    "requirements",
    "job requirements",
    "qualifications",
    "required qualifications",
    "minimum qualifications",
    "preferred qualifications",
    "your profile",
    "your qualifications",
    "your skills",
    "what you bring",
    "what you'll bring",
    "what you will bring",
    "what we are looking for",
    "what we're looking for",
    "about you",
    "must have",
    "nice to have",
    "dein profil",
    "ihr profil",
    "deine qualifikationen",
    "ihre qualifikationen",
    "das bringst du mit",
    "das bringen sie mit",
    "was du mitbringst",
    "anforderungen",
    "voraussetzungen",
    "qualifikationen"
}


STOP_HEADINGS = {
    "responsibilities",
    "your responsibilities",
    "your tasks",
    "what you will do",
    "what we offer",
    "what we provide",
    "benefits",
    "about us",
    "about the company",
    "why join us",
    "how to apply",
    "deine aufgaben",
    "ihre aufgaben",
    "das bieten wir",
    "was wir bieten",
    "über uns",
    "bewerbung",
    "unser angebot"
}


def extract_requirements(description):

    lines = description.splitlines()

    requirements = []

    collecting = False

    for line in lines:

        line = line.strip()

        if not line:
            continue

        heading = normalize_text(line)

        heading = heading.strip(":?.! ")

        if heading in REQUIREMENT_HEADINGS:

            collecting = True

            continue

        if heading in STOP_HEADINGS:

            collecting = False

            continue

        if collecting:

            requirements.append(line)

    if requirements:

        return "\n".join(requirements), True

    # Fallback if no clear requirements
    # section could be identified.

    return description, False


# ==========================================
# BUILD CANDIDATE SKILL EVIDENCE
# ==========================================

def build_candidate_evidence(profile):

    evidence = {}

    categories = [

        ("professional_skills", "Professional"),

        ("project_skills", "Project"),

        ("academic_skills", "Academic"),

        ("additional_skills", "Additional")

    ]

    for field, experience_type in categories:

        for skill in profile.get(field, []):

            if skill not in evidence:

                evidence[skill] = experience_type

    return evidence


# ==========================================
# EXTRACT ELIGIBILITY STATEMENTS
# ==========================================

def extract_eligibility_statements(text):

    patterns = {

        "education": (
            r"\b(master|bachelor|degree|student|"
            r"studium|studierende|immatrikuliert|"
            r"enrolled|enrollment|enrolment)\b"
        ),

        "languages": (
            r"\b(english|german|dutch|french|"
            r"englisch|deutsch|niederländisch|"
            r"französisch|b1|b2|c1|c2)\b"
        ),

        "experience": (
            r"\b(experience|erfahrung|"
            r"berufserfahrung|years of|jahre)\b"
        ),

        "work_authorization": (
            r"\b(work permit|work authorization|"
            r"visa|citizenship|security clearance|"
            r"arbeitserlaubnis|aufenthaltstitel)\b"
        )

    }

    results = {
        category: []
        for category in patterns
    }

    for line in text.splitlines():

        line = line.strip()

        if not line:
            continue

        for category, pattern in patterns.items():

            if re.search(
                pattern,
                line,
                flags=re.IGNORECASE
            ):

                if line not in results[category]:

                    results[category].append(line)

    return results


# ==========================================
# CLASSIFY MATCH SCORE
# ==========================================

def classify_match(score):

    if score is None:

        return "Insufficient information"

    if score >= 85:

        return "Excellent skill match"

    if score >= 70:

        return "Strong skill match"

    if score >= 50:

        return "Moderate skill match"

    if score >= 30:

        return "Low skill match"

    return "Very low skill match"


# ==========================================
# MATCH INDIVIDUAL JOB
# ==========================================

def match_job(job, candidate_evidence):

    title = job.get("job_title", "")

    description = job.get("description", "")

    requirements, section_found = (
        extract_requirements(description)
    )

    # Include the job title because it may
    # contain important technical requirements.

    matching_text = (
        title + "\n" + requirements
    )

    required_skills = detect_job_skills(
        matching_text
    )

    matched_skills = []

    missing_skills = []

    matched_evidence = {}

    weighted_score = 0.0

    for skill in required_skills:

        if skill in candidate_evidence:

            experience_type = (
                candidate_evidence[skill]
            )

            matched_skills.append(skill)

            matched_evidence[skill] = (
                experience_type
            )

            weighted_score += (
                EXPERIENCE_WEIGHTS[experience_type]
            )

        else:

            missing_skills.append(skill)

    # Calculate weighted skill match.

    if required_skills:

        score = round(
            weighted_score
            / len(required_skills)
            * 100,
            1
        )

    else:

        score = None

    # Separate professional, academic
    # and project matches.

    professional_matches = [

        skill for skill in matched_skills

        if matched_evidence[skill]
        == "Professional"

    ]

    project_matches = [

        skill for skill in matched_skills

        if matched_evidence[skill]
        == "Project"

    ]

    academic_matches = [

        skill for skill in matched_skills

        if matched_evidence[skill]
        == "Academic"

    ]

    additional_matches = [

        skill for skill in matched_skills

        if matched_evidence[skill]
        == "Additional"

    ]

    eligibility = extract_eligibility_statements(
        requirements
    )

    review_flags = []

    if not section_found:

        review_flags.append(
            "Requirements section not identified. "
            "Full description used for provisional matching."
        )

    if len(required_skills) < 3:

        review_flags.append(
            "Limited recognized skill evidence. "
            "Review score manually."
        )

    if eligibility["languages"]:

        review_flags.append(
            "Language requirements need verification."
        )

    if eligibility["education"]:

        review_flags.append(
            "Educational eligibility needs verification."
        )

    if eligibility["work_authorization"]:

        review_flags.append(
            "Work authorization needs verification."
        )

    if eligibility["experience"]:

        review_flags.append(
            "Experience requirements need verification."
        )

    # Preserve all original job information.

    result = dict(job)

    result.update({

        "match_score": score,

        "match_category": classify_match(score),

        "score_is_provisional": (
            not section_found
            or len(required_skills) < 3
        ),

        "recognized_job_skills": required_skills,

        "matched_skills": matched_skills,

        "missing_skills": missing_skills,

        "matched_skill_count": len(
            matched_skills
        ),

        "recognized_skill_count": len(
            required_skills
        ),

        "professional_matches": (
            professional_matches
        ),

        "project_matches": project_matches,

        "academic_matches": academic_matches,

        "additional_matches": (
            additional_matches
        ),

        "matched_evidence": matched_evidence,

        "requirements_section_found": (
            section_found
        ),

        "qualifications_text": requirements,

        "education_requirements": (
            eligibility["education"]
        ),

        "language_requirements": (
            eligibility["languages"]
        ),

        "experience_requirements": (
            eligibility["experience"]
        ),

        "work_authorization_requirements": (
            eligibility["work_authorization"]
        ),

        "review_flags": review_flags

    })

    return result


# ==========================================
# SAVE MATCHING RESULTS
# ==========================================

def save_results(results):

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        OUTPUT_PATH,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            results,
            file,
            indent=4,
            ensure_ascii=False
        )


# ==========================================
# DISPLAY INDIVIDUAL JOB MATCH
# ==========================================

def display_job(number, job):

    print("\n" + "-" * 60)

    print(
        f"{number}. {job['job_title']}"
    )

    print(
        f"Company: {job['company']}"
    )

    print(
        f"Location: {job['location']}"
    )

    print(
        f"Job type: {job['job_type']}"
    )

    score = job["match_score"]

    if score is None:

        print("Match score: Not available")

    else:

        print(f"Match score: {score}%")

    print(
        f"Category: {job['match_category']}"
    )

    print("\nMatching skills:")

    if job["matched_skills"]:

        for skill in job["matched_skills"]:

            evidence = job["matched_evidence"][skill]

            print(
                f" - {skill} ({evidence})"
            )

    else:

        print(" - No recognized matching skills")

    print("\nSkills not found in candidate profile:")

    if job["missing_skills"]:

        for skill in job["missing_skills"]:

            print(f" - {skill}")

    else:

        print(" - None identified")

    if job["review_flags"]:

        print("\nReview flags:")

        for flag in job["review_flags"]:

            print(f" - {flag}")

    print(
        f"\nApply: {job['apply_link']}"
    )


# ==========================================
# MAIN PROGRAM
# ==========================================

def main():

    print("=" * 60)

    print("AI JOB SEARCH - CV MATCHING ENGINE")

    print("=" * 60)

    profile = load_json(PROFILE_PATH)

    jobs = load_json(JOBS_PATH)

    candidate_evidence = (
        build_candidate_evidence(profile)
    )

    print(
        "\nCandidate skills loaded:",
        len(candidate_evidence)
    )

    print(
        "Total unique jobs loaded:",
        len(jobs)
    )

    # Process target job types only.

    target_jobs = [

        job for job in jobs

        if job.get("target_role", False)

    ]

    print(
        "Target job opportunities:",
        len(target_jobs)
    )

    matched_jobs = []

    for job in target_jobs:

        result = match_job(
            job,
            candidate_evidence
        )

        matched_jobs.append(result)

    # Rank highest-scoring jobs first.
    # Jobs without scores appear last.

    matched_jobs.sort(

        key=lambda job: (

            job["match_score"] is not None,

            job["match_score"]
            if job["match_score"] is not None
            else -1

        ),

        reverse=True

    )

    save_results(matched_jobs)

    print("\n" + "=" * 60)

    print("JOB MATCHING RESULTS")

    print("=" * 60)

    for number, job in enumerate(
        matched_jobs,
        start=1
    ):

        display_job(number, job)

    scored_jobs = [

        job for job in matched_jobs

        if job["match_score"] is not None

    ]

    excellent = [

        job for job in scored_jobs

        if job["match_score"] >= 85

    ]

    strong = [

        job for job in scored_jobs

        if 70 <= job["match_score"] < 85

    ]

    moderate = [

        job for job in scored_jobs

        if 50 <= job["match_score"] < 70

    ]

    low = [

        job for job in scored_jobs

        if job["match_score"] < 50

    ]

    print("\n" + "=" * 60)

    print("MATCHING SUMMARY")

    print("=" * 60)

    print(
        "Total jobs analysed:",
        len(matched_jobs)
    )

    print(
        "Excellent matches:",
        len(excellent)
    )

    print(
        "Strong matches:",
        len(strong)
    )

    print(
        "Moderate matches:",
        len(moderate)
    )

    print(
        "Low matches:",
        len(low)
    )

    print(
        "Jobs without sufficient skill information:",
        len(matched_jobs) - len(scored_jobs)
    )

    if scored_jobs:

        average_score = sum(

            job["match_score"]

            for job in scored_jobs

        ) / len(scored_jobs)

        print(
            f"Average match score: "
            f"{average_score:.1f}%"
        )

        best_job = scored_jobs[0]

        print("\nHIGHEST SCORING JOB:")

        print(
            best_job["job_title"]
        )

        print(
            best_job["company"]
        )

        print(
            f"Match: {best_job['match_score']}%"
        )

    print(
        f"\nResults saved to: {OUTPUT_PATH}"
    )

    print(
        "\nJob matching completed successfully!"
    )

    print("=" * 60)


if __name__ == "__main__":

    main()
