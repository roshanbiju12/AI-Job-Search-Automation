
import re

import job_matcher as v1


# ==========================================
# MATCHING ENGINE VERSION 2
# ==========================================

MIN_RECOGNIZED_SKILLS = 3


# ==========================================
# JOB TITLE RELEVANCE
# ==========================================

OUTSIDE_TARGET_PATTERNS = [
    r"\binternal communications?\b",
    r"\bcorporate communications?\b",
    r"\bpublic relations\b",
    r"\bmarketing\b",
    r"\blegal\b",
    r"\bhuman resources\b",
    r"\brecruiting\b",
    r"\baccounting\b",
    r"\bfinance\b",
    r"\bit helpdesk\b",
    r"\bit support\b",
    r"\bprocurement\b",
    r"\blogistics\b",
    r"\bsupply chain\b",
    r"\bpersonalwesen\b",
    r"\bbuchhaltung\b",
    r"\beinkauf\b"
]


TECHNICAL_PATTERNS = [
    r"\bengineering\b",
    r"\bengineer\b",
    r"\bmechanical\b",
    r"\bmaschinenbau\b",
    r"\bbattery\b",
    r"\bbatteries\b",
    r"\bbess\b",
    r"\bbatterietechnik\b",
    r"\benergy storage\b",
    r"\benergiespeicher\b",
    r"\bhydrogen\b",
    r"\bwasserstoff\b",
    r"\bphotovoltaics?\b",
    r"\bphotovoltaik\b",
    r"\bsolar\b",
    r"\brenewable energy\b",
    r"\bclean energy\b",
    r"\bthermal\b",
    r"\bmaterials?\b",
    r"\blaboratory\b",
    r"\blabor\b",
    r"\bmaterial testing\b",
    r"\bwerkstoffprüfung\b",
    r"\bmanufacturing\b",
    r"\bproduction\b",
    r"\bsustainability\b",
    r"\bnachhaltigkeit\b",
    r"\brecycling\b",
    r"\bmachine learning\b",
    r"\bdata science\b",
    r"\bdata analysis\b",
    r"\bsimulation\b",
    r"\bthermodynamics\b",
    r"\bcombustion\b",
    r"\belectrolysis\b",
    r"\bfuel cells?\b",
    r"\bquality control\b",
    r"\bquality engineering\b",
    r"\bprocess technology\b",
    r"\bverfahrenstechnik\b",
    r"\bentwicklung\b",
    r"\bkonstruktion\b",
    r"\bfertigung\b",
    r"\bproduktion\b"
]


ADJACENT_PATTERNS = [
    r"\benergy markets?\b",
    r"\benergy trading\b",
    r"\bmarket communication\b",
    r"\bbalancing group\b",
    r"\bventure development\b",
    r"\benergy management\b",
    r"\bproject management\b",
    r"\btechnical sales\b"
]


# ==========================================
# IMPROVE REQUIREMENTS IDENTIFICATION
# ==========================================

v1.REQUIREMENT_HEADINGS.update({

    "who you are",
    "your background",
    "your experience",
    "what we expect",
    "what we expect from you",
    "what you need",
    "essential skills",
    "desired skills",
    "skills and qualifications",
    "experience and qualifications",
    "minimum requirements",
    "preferred requirements",
    "requirements and qualifications",
    "what makes you a great fit",
    "what makes you stand out",
    "what you should bring",
    "was wir erwarten",
    "dein hintergrund",
    "deine erfahrung",
    "dein skillset",
    "was du mitbringen solltest",
    "fachliche anforderungen",
    "das zeichnet dich aus"

})


v1.STOP_HEADINGS.update({

    "your mission",
    "your role",
    "your impact",
    "your benefits",
    "why us",
    "our benefits",
    "our offer",
    "your opportunity",
    "about the role",
    "deine mission",
    "deine rolle",
    "deine vorteile",
    "warum wir",
    "unsere benefits"

})


# Avoid counting specific CAD software
# automatically as a second generic software skill.

v1.JOB_SKILLS["Engineering Software"] = [
    "engineering software",
    "ingenieursoftware"
]


# ==========================================
# CHECK TITLE PATTERNS
# ==========================================

def contains_pattern(text, patterns):

    return any(

        re.search(pattern, text)

        for pattern in patterns

    )


# ==========================================
# CLASSIFY JOB RELEVANCE
# ==========================================

def classify_job_relevance(title):

    title = v1.normalize_text(title)

    if contains_pattern(
        title,
        OUTSIDE_TARGET_PATTERNS
    ):

        return "Outside target field"

    if contains_pattern(
        title,
        TECHNICAL_PATTERNS
    ):

        return "Technical"

    if contains_pattern(
        title,
        ADJACENT_PATTERNS
    ):

        return "Related field"

    return "Manual relevance review"


# ==========================================
# IMPROVED INDIVIDUAL JOB MATCHING
# ==========================================

def match_job_v2(job, candidate_evidence):

    original_title = job.get(
        "job_title", ""
    )

    relevance = classify_job_relevance(
        original_title
    )

    # Evaluate qualifications without treating
    # the job title itself as a required skill.

    job_for_matching = dict(job)

    job_for_matching["job_title"] = ""

    result = v1.match_job(
        job_for_matching,
        candidate_evidence
    )

    # Restore the original job information.

    result["job_title"] = original_title

    result["job_relevance"] = relevance

    result["matching_version"] = "2.0"

    original_score = result.get(
        "match_score"
    )

    result["raw_skill_score_v2"] = (
        original_score
    )


    # ======================================
    # HANDLE UNRELATED JOBS
    # ======================================

    if relevance == "Outside target field":

        result["match_score"] = None

        result["match_category"] = (
            "Outside target field"
        )

        result["score_is_provisional"] = True

        result["review_flags"].append(

            "Job title is outside the configured "
            "engineering and clean energy priorities."

        )


    # ======================================
    # HANDLE UNCLEAR QUALIFICATIONS
    # ======================================

    elif not result.get(
        "requirements_section_found", False
    ):

        result["match_score"] = None

        result["match_category"] = (
            "Qualifications need review"
        )

        result["score_is_provisional"] = True

        result["review_flags"].append(

            "No reliable numerical score assigned "
            "because the qualifications section "
            "could not be isolated."

        )


    # ======================================
    # HANDLE LIMITED SKILL INFORMATION
    # ======================================

    elif result.get(
        "recognized_skill_count", 0
    ) < MIN_RECOGNIZED_SKILLS:

        result["match_score"] = None

        result["match_category"] = (
            "Insufficient skill information"
        )

        result["score_is_provisional"] = True

        result["review_flags"].append(

            "Fewer than three recognized skills. "
            "Manual assessment required."

        )


    # ======================================
    # HANDLE VALID NUMERICAL SCORES
    # ======================================

    else:

        result["match_category"] = (
            v1.classify_match(original_score)
        )

        if relevance == "Manual relevance review":

            result["score_is_provisional"] = True

            result["review_flags"].append(

                "Job title relevance needs "
                "manual confirmation."

            )


    result["review_flags"].append(

        f"Job field classification: {relevance}"

    )

    return result


# ==========================================
# SORT JOBS
# ==========================================

def sort_jobs(jobs):

    relevance_priority = {

        "Technical": 3,

        "Related field": 2,

        "Manual relevance review": 1,

        "Outside target field": 0

    }

    return sorted(

        jobs,

        key=lambda job: (

            job["match_score"] is not None,

            job["match_score"]
            if job["match_score"] is not None
            else -1,

            relevance_priority.get(
                job["job_relevance"], 0
            )

        ),

        reverse=True

    )


# ==========================================
# MAIN PROGRAM
# ==========================================

def main():

    print("=" * 60)

    print("AI JOB SEARCH - MATCHING ENGINE V2")

    print("=" * 60)

    profile = v1.load_json(
        v1.PROFILE_PATH
    )

    jobs = v1.load_json(
        v1.JOBS_PATH
    )

    candidate_evidence = (
        v1.build_candidate_evidence(profile)
    )

    target_jobs = [

        job for job in jobs

        if job.get("target_role", False)

    ]

    print(
        "\nCandidate skills loaded:",
        len(candidate_evidence)
    )

    print(
        "Total unique jobs:",
        len(jobs)
    )

    print(
        "Target job types:",
        len(target_jobs)
    )

    matched_jobs = [

        match_job_v2(
            job,
            candidate_evidence
        )

        for job in target_jobs

    ]

    matched_jobs = sort_jobs(
        matched_jobs
    )

    v1.save_results(
        matched_jobs
    )


    # ======================================
    # DISPLAY RESULTS
    # ======================================

    print("\n" + "=" * 60)

    print("IMPROVED MATCHING RESULTS")

    print("=" * 60)

    for number, job in enumerate(
        matched_jobs,
        start=1
    ):

        v1.display_job(number, job)

        print(
            "Job relevance:",
            job["job_relevance"]
        )


    # ======================================
    # SUMMARY STATISTICS
    # ======================================

    scored_jobs = [

        job for job in matched_jobs

        if job["match_score"] is not None

    ]

    outside_target = [

        job for job in matched_jobs

        if job["job_relevance"]
        == "Outside target field"

    ]

    technical_jobs = [

        job for job in matched_jobs

        if job["job_relevance"]
        == "Technical"

    ]

    related_jobs = [

        job for job in matched_jobs

        if job["job_relevance"]
        == "Related field"

    ]

    manual_review = [

        job for job in matched_jobs

        if job["match_score"] is None

        and job["job_relevance"]
        != "Outside target field"

    ]

    print("\n" + "=" * 60)

    print("MATCHING V2 SUMMARY")

    print("=" * 60)

    print(
        "Total jobs analysed:",
        len(matched_jobs)
    )

    print(
        "Technical positions:",
        len(technical_jobs)
    )

    print(
        "Related field positions:",
        len(related_jobs)
    )

    print(
        "Outside target field:",
        len(outside_target)
    )

    print(
        "Jobs with numerical scores:",
        len(scored_jobs)
    )

    print(
        "Jobs requiring manual review:",
        len(manual_review)
    )

    if scored_jobs:

        average_score = sum(

            job["match_score"]

            for job in scored_jobs

        ) / len(scored_jobs)

        print(
            f"Average skill match: "
            f"{average_score:.1f}%"
        )

        best_job = scored_jobs[0]

        print("\nHIGHEST SCORING JOB:")

        print(best_job["job_title"])

        print(best_job["company"])

        print(
            f"Match: "
            f"{best_job['match_score']}%"
        )

    else:

        print(
            "\nNo jobs currently have "
            "sufficient information for "
            "a reliable numerical score."
        )

    print(
        f"\nResults saved to: "
        f"{v1.OUTPUT_PATH}"
    )

    print(
        "\nMatching V2 completed successfully!"
    )

    print("=" * 60)


if __name__ == "__main__":

    main()
