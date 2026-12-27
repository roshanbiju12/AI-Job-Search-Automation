
import argparse
import time
import requests

import job_matcher as v1
import job_matcher_v2 as v2
import job_matcher_v3 as v3
import cached_job_matcher as cached


# ==========================================
# PROJECT PATHS
# ==========================================

INPUT_PATH = cached.DATA_DIR / "priority_jobs.json"

OUTPUT_PATH = cached.DATA_DIR / "matched_jobs.json"


# ==========================================
# PREPARE PENDING JOB RECORD
# ==========================================

def create_pending_result(job, candidate_evidence):

    result = v2.match_job_v2(
        job,
        candidate_evidence
    )

    result["match_score"] = None

    result["match_category"] = "Pending AI analysis"

    result["matching_version"] = "Pending"

    result["score_is_provisional"] = True

    result["cache_hit"] = False

    result["analysis_status"] = "Pending AI analysis"

    result["review_flags"].append(
        "AI analysis has not yet been performed. "
        "Existing keyword information is preliminary."
    )

    return result


# ==========================================
# MAIN PROGRAM
# ==========================================

def main():

    parser = argparse.ArgumentParser(
        description="Priority-based cached AI matching"
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=10,
        help="Maximum number of new AI requests"
    )

    args = parser.parse_args()

    if args.limit < 1:

        parser.error("--limit must be at least 1")

    print("=" * 60)

    print("AI JOB SEARCH - PRIORITY MATCHING ENGINE")

    print("=" * 60)

    start_time = time.perf_counter()

    # ======================================
    # LOAD SHORTLISTED VACANCIES
    # ======================================

    jobs = cached.load_json(INPUT_PATH)

    if not isinstance(jobs, list):

        raise ValueError(
            "Invalid priority job database."
        )

    jobs = [

        job for job in jobs

        if job.get("target_role", False)

    ]

    if not jobs:

        raise SystemExit(
            "No priority jobs found. "
            "Previous matching results were preserved."
        )

    # ======================================
    # LOAD CANDIDATE PROFILE
    # ======================================

    original_profile = v1.load_json(
        v1.PROFILE_PATH
    )

    profile = v3.prepare_profile(
        original_profile
    )

    candidate_evidence = (
        v1.build_candidate_evidence(
            original_profile
        )
    )

    # ======================================
    # LOAD CACHE AND FINGERPRINTS
    # ======================================

    profile_hash = cached.generate_hash(
        original_profile
    )

    engine_hash = cached.get_engine_hash()

    model_identity = cached.get_model_identity()

    cache = cached.load_cache()

    print(
        "\nTotal priority vacancies:",
        len(jobs)
    )

    print(
        "Maximum new AI requests:",
        args.limit
    )

    print(
        "Existing cache entries:",
        len(cache)
    )

    results = []

    cache_hits = 0

    new_attempts = 0

    new_analyses = 0

    skipped_jobs = 0

    pending_jobs = 0

    failed_jobs = 0

    # ======================================
    # PROCESS PRIORITY VACANCIES
    # ======================================

    for number, job in enumerate(
        jobs,
        start=1
    ):

        print("\n" + "-" * 60)

        print(
            f"[{number}/{len(jobs)}] "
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

        # Check whether the job already
        # has a valid cached result.

        cache_key = cached.generate_cache_key(

            job,

            profile_hash,

            engine_hash,

            model_identity

        )

        has_cache = cache_key in cache

        preliminary = v2.match_job_v2(
            job,
            candidate_evidence
        )

        outside_target = (

            preliminary["job_relevance"]

            == "Outside target field"

        )

        # ==================================
        # BATCH LIMIT
        # ==================================

        # Cached jobs and skipped jobs do
        # not count towards the AI limit.

        if (
            not has_cache
            and not outside_target
            and new_attempts >= args.limit
        ):

            result = create_pending_result(
                job,
                candidate_evidence
            )

            pending_jobs += 1

            results.append(result)

            print(
                "PENDING - Batch limit reached"
            )

            continue

        # Count actual new AI attempts.

        if not has_cache and not outside_target:

            new_attempts += 1

        # ==================================
        # CACHE OR NEW AI ANALYSIS
        # ==================================

        try:

            result, status = cached.analyse_job(

                job,

                profile,

                candidate_evidence,

                profile_hash,

                engine_hash,

                model_identity,

                cache

            )

            if status == "cached":

                cache_hits += 1

            elif status == "new":

                new_analyses += 1

            elif status == "skipped":

                skipped_jobs += 1

        except (

            requests.RequestException,

            ValueError,

            KeyError,

            TypeError,

            AttributeError

        ) as error:

            failed_jobs += 1

            result = cached.create_fallback(

                job,

                candidate_evidence,

                error

            )

            print(
                f"AI analysis failed: {error}"
            )

        results.append(result)

        score = result.get("match_score")

        if score is not None:

            print(f"Match: {score}%")

        else:

            print(
                "Match: Manual review required"
            )

    # ======================================
    # SORT RESULTS
    # ======================================

    results = v2.sort_jobs(results)

    scored_jobs = [

        job for job in results

        if job.get("match_score") is not None

    ]

    elapsed = time.perf_counter() - start_time

    # ======================================
    # DISPLAY SUMMARY
    # ======================================

    print("\n" + "=" * 60)

    print("PRIORITY AI MATCHING SUMMARY")

    print("=" * 60)

    print(
        "Total priority vacancies:",
        len(jobs)
    )

    print(
        "Cached results reused:",
        cache_hits
    )

    print(
        "New AI requests attempted:",
        new_attempts
    )

    print(
        "New AI analyses completed:",
        new_analyses
    )

    print(
        "Jobs outside target field:",
        skipped_jobs
    )

    print(
        "Jobs pending AI analysis:",
        pending_jobs
    )

    print(
        "AI failures:",
        failed_jobs
    )

    print(
        "Jobs with numerical scores:",
        len(scored_jobs)
    )

    print(
        "Total saved cache entries:",
        len(cache)
    )

    print(
        f"Total processing time: "
        f"{elapsed:.2f} seconds"
    )

    # ======================================
    # DISPLAY TOP MATCHES
    # ======================================

    if scored_jobs:

        print("\nTOP 10 AI MATCHES:")

        for number, job in enumerate(
            scored_jobs[:10],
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
                f"Match: {job['match_score']}%"
            )

            print(
                "Apply:",
                job.get("apply_link", "")
            )

    # ======================================
    # SAVE RESULTS
    # ======================================

    if (
        new_attempts > 0
        and failed_jobs == new_attempts
        and cache_hits == 0
    ):

        raise SystemExit(
            "All attempted AI analyses failed. "
            "Previous matching results were preserved."
        )

    cached.save_json(
        results,
        OUTPUT_PATH
    )

    print(
        f"\nMatching results saved to:\n"
        f"{OUTPUT_PATH}"
    )

    if pending_jobs:

        print(
            "\nSome jobs are still pending."
        )

        print(
            "Run this program again to process "
            "the next batch."
        )

    if failed_jobs:

        print(
            "\nSome AI requests failed. "
            "These can be retried on the next run."
        )

    print(
        "\nPriority matching completed!"
    )

    print("=" * 60)


if __name__ == "__main__":

    main()
