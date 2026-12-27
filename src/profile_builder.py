
import json
import re
from pathlib import Path


# ==========================================
# PROJECT PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

CV_TEXT_PATH = BASE_DIR / "profile" / "cv_text.txt"

OUTPUT_PATH = BASE_DIR / "profile" / "candidate_profile.json"


# ==========================================
# TECHNICAL SKILLS AND KEYWORDS
# ==========================================

SKILL_KEYWORDS = {

    "Mechanical Engineering": [
        "mechanical engineering"
    ],

    "Clean Energy": [
        "clean energy"
    ],

    "Renewable Energy": [
        "renewable energy",
        "renewable energies",
        "renewable integration"
    ],

    "Photovoltaics": [
        "photovoltaic",
        "photovoltaics"
    ],

    "Battery Technology": [
        "battery",
        "batteries",
        "electrical energy storage",
        "lithium-ion"
    ],

    "Hydrogen Technology": [
        "hydrogen",
        "fuel cells",
        "electrolysers",
        "electrolyzers"
    ],

    "Material Testing": [
        "material testing",
        "material characterization"
    ],

    "Material Science": [
        "material science",
        "materials science",
        "metallurgy"
    ],

    "Thin Film Technology": [
        "thin-film",
        "thin film"
    ],

    "Thermodynamics": [
        "thermodynamics"
    ],

    "Heat Transfer": [
        "heat transfer",
        "heat and mass transfer"
    ],

    "Fluid Mechanics": [
        "fluid mechanics",
        "fluid machinery",
        "mechanics of solids and fluids"
    ],

    "CAD": [
        "cad",
        "computer aided design",
        "computer-aided design"
    ],

    "Manufacturing": [
        "manufacturing processes",
        "manufacturing"
    ],

    "Data Analysis": [
        "data analysis",
        "analysed experimental data",
        "analyzed experimental data"
    ],

    "Microsoft Excel": [
        "excel"
    ],

    "Machine Learning": [
        "machine learning"
    ],

    "C Programming": [
        "programming in c",
        "c programming"
    ],

    "Life Cycle Assessment": [
        "life cycle assessment",
        "life cycle assesment",
        "lca"
    ],

    "Recycling": [
        "recycling"
    ],

    "Sustainability": [
        "sustainability",
        "sustainable engineering",
        "sustainable energy"
    ],

    "Combustion Technology": [
        "combustion",
        "ic engine",
        "ic engines"
    ],

    "Emission Testing": [
        "emission standards",
        "pollution testing",
        "emission testing",
        "emission measurement"
    ],

    "Gas Chromatography": [
        "gas chromatography"
    ],

    "Graphene Technology": [
        "graphene"
    ],

    "Membrane Fabrication": [
        "membrane fabrication",
        "electrospinning"
    ],

    "Biofuels": [
        "bio diesel",
        "biodiesel",
        "biofuels",
        "hydrotreated vegetable oil"
    ],

    "Energy Systems": [
        "energy system",
        "energy systems"
    ],

    "Laboratory Testing": [
        "laboratory testing",
        "testing standards",
        "laboratory operations"
    ],

    "Chemical Technologies": [
        "chemical technologies",
        "transesterification"
    ],

    "Mechatronics": [
        "mechatronics"
    ],

    "Product Development": [
        "product design and development",
        "product development"
    ],

    "Energy Efficiency": [
        "energy efficiency"
    ],

    "Insulating Oil Testing": [
        "insulating oil",
        "insulating oils"
    ],

    "Experimental Analysis": [
        "experimental data",
        "experimental analysis"
    ],


    # ======================================
    # BATTERY PERFORMANCE ANALYSIS SKILLS
    # ======================================

    "Python": [
        "python"
    ],

    "Battery Degradation Analysis": [
        "battery degradation",
        "battery ageing",
        "battery aging",
        "capacity degradation"
    ],

    "State of Health Estimation": [
        "state of health",
        "soh"
    ],

    "Regression Modelling": [
        "linear regression",
        "regression modelling",
        "regression modeling"
    ],

    "Data Visualization": [
        "data visualization",
        "data visualisation",
        "matplotlib"
    ],

    "Pandas": [
        "pandas"
    ],

    "NumPy": [
        "numpy"
    ],

    "Matplotlib": [
        "matplotlib"
    ],

    "Scikit-learn": [
        "scikit-learn",
        "sklearn"
    ],

    "Feature Engineering": [
        "feature engineering",
        "feature extraction"
    ],

    "Model Validation": [
        "model validation",
        "cross-battery validation",
        "leave-one-battery-out"
    ],

    "Git and GitHub": [
        "git",
        "github"
    ],

    "Battery Capacity Analysis": [
        "battery capacity",
        "capacity loss",
        "capacity degradation"
    ],

    "Energy Storage": [
        "energy storage",
        "battery storage"
    ],

    "Statistical Analysis": [
        "mae",
        "rmse",
        "statistical analysis"
    ],

    "Data Processing": [
        "data processing",
        "data cleaning"
    ],

    "Battery Modelling": [
        "battery modelling",
        "battery modeling",
        "state of health estimation"
    ],

    "Engineering Software": [
        "engineering software",
        "autocad",
        "catia",
        "hyperworks",
        "fusion 360"
    ]

}


# ==========================================
# LOAD EXTRACTED CV TEXT
# ==========================================

def load_cv_text():

    if not CV_TEXT_PATH.exists():

        raise FileNotFoundError(
            "cv_text.txt not found. "
            "Run cv_parser.py first."
        )

    return CV_TEXT_PATH.read_text(
        encoding="utf-8"
    )


# ==========================================
# EXTRACT CV SECTIONS
# ==========================================

def extract_sections(text):

    pattern = (
        r"(?im)^[ \t]*"
        r"(NAME|CONTACT|PROFILE|EDUCATION|"
        r"WORK EXPERIENCE|PROFESSIONAL EXPERIENCE|"
        r"PROJECTS|SKILLS|LANGUAGES|"
        r"LANGUAGES SPOKEN|CERTIFICATIONS)"
        r"[ \t]*:?[ \t]*$"
    )

    parts = re.split(pattern, text)

    sections = {}

    for i in range(1, len(parts), 2):

        section_name = parts[i].strip().lower()

        section_text = parts[i + 1].strip()

        sections[section_name] = section_text

    return sections


# ==========================================
# EXTRACT TECHNICAL SKILLS
# ==========================================

def extract_skills(text):

    text = " ".join(text.lower().split())

    detected_skills = []

    for skill, keywords in SKILL_KEYWORDS.items():

        for keyword in keywords:

            pattern = (
                r"\b"
                + re.escape(keyword.lower())
                + r"\b"
            )

            if re.search(pattern, text):

                detected_skills.append(skill)

                break

    return sorted(detected_skills)


# ==========================================
# BUILD CANDIDATE PROFILE
# ==========================================

def build_profile(sections):

    education = sections.get(
        "education", ""
    )

    experience = sections.get(
        "work experience",
        sections.get("professional experience", "")
    )

    projects = sections.get(
        "projects", ""
    )

    additional_skills = sections.get(
        "skills", ""
    )

    languages = sections.get(
        "languages",
        sections.get("languages spoken", "")
    )

    certifications = sections.get(
        "certifications", ""
    )

    if not education and not experience and not projects:

        raise ValueError(
            "No CV sections were identified."
        )


    # Extract skills according to experience type.

    academic_skills = extract_skills(
        education
    )

    professional_skills = extract_skills(
        experience
    )

    project_skills = extract_skills(
        projects
    )

    additional_detected_skills = extract_skills(
        additional_skills
    )


    # Combine all skills and remove duplicates.

    all_skills = sorted(

        set(
            academic_skills
            + professional_skills
            + project_skills
            + additional_detected_skills
        )

    )


    # ======================================
    # STRUCTURED CANDIDATE PROFILE
    # ======================================

    profile = {

        "education": education,

        "work_experience": experience,

        "projects": projects,

        "additional_skills_text": additional_skills,

        "languages_text": languages,

        "certifications": certifications,

        "academic_skills": academic_skills,

        "professional_skills": professional_skills,

        "project_skills": project_skills,

        "additional_skills": additional_detected_skills,

        "all_skills": all_skills,


        # ==================================
        # JOB SEARCH PREFERENCES
        # ==================================

        "search_preferences": {

            "countries": [
                "Germany",
                "Netherlands",
                "Switzerland"
            ],

            "job_types": [
                "Internship",
                "Working Student",
                "Werkstudent",
                "Praktikum",
                "Master Thesis",
                "Masterarbeit",
                "Abschlussarbeit",
                "Research Internship",
                "Research Assistant",
                "Student Research Assistant",
                "HiWi",
                "Wissenschaftliche Hilfskraft"
            ],

            "target_fields": [
                "Mechanical Engineering",
                "Clean Energy",
                "Renewable Energy",
                "Battery Technology",
                "Battery Engineering",
                "Energy Storage",
                "Hydrogen Technology",
                "Fuel Cells",
                "Electrolysers",
                "Photovoltaics",
                "Solar Energy",
                "Material Testing",
                "Material Science",
                "Thermal Engineering",
                "Process Engineering",
                "Sustainability",
                "Recycling",
                "Automotive Engineering",
                "Research and Development",
                "Engineering Data Analysis",
                "Machine Learning",
                "Digital Engineering",
                "Energy Systems"
            ],

            "job_posting_languages": [
                "English",
                "German"
            ],

            "work_modes": [
                "On-site",
                "Hybrid",
                "Remote"
            ]

        },

        "verified_candidate_languages": []

    }

    return profile


# ==========================================
# SAVE PROFILE AS JSON
# ==========================================

def save_profile(profile):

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
            profile,
            file,
            indent=4,
            ensure_ascii=False
        )


# ==========================================
# MAIN PROGRAM
# ==========================================

def main():

    print("=" * 60)

    print("AI JOB SEARCH - PROFILE BUILDER")

    print("=" * 60)


    # Load CV text.

    cv_text = load_cv_text()


    # Separate CV sections.

    sections = extract_sections(cv_text)


    # Build the candidate profile.

    profile = build_profile(sections)


    # Save the profile.

    save_profile(profile)


    print("\nCandidate profile created successfully!")


    print("\nACADEMIC SKILLS:")

    for skill in profile["academic_skills"]:

        print(f" - {skill}")


    print("\nPROFESSIONAL SKILLS:")

    for skill in profile["professional_skills"]:

        print(f" - {skill}")


    print("\nPROJECT SKILLS:")

    for skill in profile["project_skills"]:

        print(f" - {skill}")


    if profile["additional_skills"]:

        print("\nADDITIONAL SKILLS:")

        for skill in profile["additional_skills"]:

            print(f" - {skill}")


    print("\n" + "=" * 60)

    print("PROFILE SUMMARY")

    print("=" * 60)


    print(
        "Academic skills:",
        len(profile["academic_skills"])
    )

    print(
        "Professional skills:",
        len(profile["professional_skills"])
    )

    print(
        "Project skills:",
        len(profile["project_skills"])
    )

    print(
        "Total unique skills:",
        len(profile["all_skills"])
    )


    print("\nTARGET COUNTRIES:")

    for country in profile["search_preferences"]["countries"]:

        print(f" - {country}")


    print("\nTARGET JOB TYPES:")

    for job_type in profile["search_preferences"]["job_types"]:

        print(f" - {job_type}")


    print("\nTARGET INDUSTRIES:")

    for field in profile["search_preferences"]["target_fields"]:

        print(f" - {field}")


    print(f"\nProfile saved to: {OUTPUT_PATH}")

    print("\nProfile generation completed successfully!")

    print("=" * 60)


if __name__ == "__main__":

    main()
