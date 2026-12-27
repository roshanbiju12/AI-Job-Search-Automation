
import argparse
import hashlib
import json
import os
import time
import requests

from pathlib import Path
from datetime import datetime, timezone

import job_matcher as v1
import job_matcher_v2 as v2
import job_matcher_v3 as v3


# ==========================================
# PROJECT PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"

FILTERED_JOBS_PATH = DATA_DIR / "filtered_jobs.json"

CACHE_PATH = DATA_DIR / "ai_match_cache.json"

OUTPUT_PATH = DATA_DIR / "matched_jobs.json"


# ==========================================
# CACHE CONFIGURATION
# ==========================================

CACHE_VERSION = "1.0"

VOLATILE_FIELDS = {
    "collected_at",
    "updated_at"
}


# ==========================================
# LOAD JSON
# ==========================================

def load_json(path, default=None):

    if not path.exists():

        if default is not None:

            return default

        raise FileNotFoundError(
            f"File not found: {path}"
        )

    with open(
        path, "r", encoding="utf-8"
    ) as file:

        return json.load(file)


# ==========================================
# SAFELY SAVE JSON
# ==========================================

def save_json(data, path):

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_path = path.with_suffix(
        ".json.tmp"
    )

    with open(
        temporary_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False
        )

    os.replace(
        temporary_path,
        path
    )


# ==========================================
# GENERATE SHA-256 FINGERPRINT
# ==========================================

def generate_hash(data):

    serialized = json.dumps(
        data,
        sort_keys=True,
        ensure_ascii=False
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


# ==========================================
# IDENTIFY THE INSTALLED AI MODEL
# ==========================================

def get_model_identity():

    try:

        response = requests.get(
            "http://localhost:11434/api/tags",
            timeout=10
        )

        response.raise_for_status()

        models = response.json().get(
            "models", []
        )

        for model in models:

            if model.get("name") == v3.MODEL:

                digest = model.get("digest")

                if not digest:

                    raise SystemExit(
                        "Could not verify the model digest."
                    )

                print(
                    "Ollama connection successful!"
                )

                print(
                    f"AI model: {v3.MODEL}"
                )

                return {
                    "name": v3.MODEL,
                    "digest": digest
                }

        raise SystemExit(
            f"Model not found: {v3.MODEL}"
        )

    except (
        requests.RequestException,
        ValueError
    ) as error:

        raise SystemExit(
            f"Cannot connect to Ollama: {error}"
        )


# ==========================================
# MATCHING ENGINE FINGERPRINT
# ==========================================

def get_engine_hash():

    source_files = [

        Path(__file__),

        Path(v1.__file__),

        Path(v2.__file__),

        Path(v3.__file__),

        BASE_DIR / "src" / "profile_builder.py"

    ]

    source_hashes = {}

    for path in source_files:

        if path.exists():

            source_hashes[path.name] = (
                hashlib.sha256(
                    path.read_bytes()
                ).hexdigest()
            )

    return generate_hash(source_hashes)


# ==========================================
# GENERATE JOB CACHE KEY
# ==========================================

def generate_cache_key(
    job,
    profile_hash,
    engine_hash,
    model_identity
):

    # Ignore collection timestamps.
    # These can change even when the
    # actual vacancy remains unchanged.

    stable_job = {

        key: value

        for key, value in job.items()

        if key not in VOLATILE_FIELDS

    }

    cache_input = {

        "cache_version": CACHE_VERSION,

        "job": stable_job,

        "profile_hash": profile_hash,

        "engine_hash": engine_hash,

        "model": model_identity

    }

    return generate_hash(cache_input)


# ==========================================
# LOAD EXISTING AI CACHE
# ==========================================

def load_cache():

    cache = load_json(
        CACHE_PATH,
        default={}
    )

    if not isinstance(cache, dict):

        raise ValueError(
            "Invalid AI cache format."
        )

    return cache


# ==========================================
# PREPARE FALLBACK RESULT
# ==========================================

def create_fallback(
    job,
    candidate_evidence,
    error
):

    result = v2.match_job_v2(
        job,
        candidate_evidence
    )

    result["match_score"] = None

    result["match_category"] = (
        "AI analysis unsuccessful"
    )

    result["score_is_provisional"] = True

    result["matching_version"] = (
        "2.0 fallback"
    )

    result["cache_hit"] = False

    result["review_flags"].append(
        f"AI analysis failed: {error}"
    )

    return result


# ==========================================
# ANALYSE OR REUSE SAVED RESULT
# ==========================================

def analyse_job(
    job,
    profile,
    candidate_evidence,
    profile_hash,
    engine_hash,
    model_identity,
    cache,
    refresh=False
):

    cache_key = generate_cache_key(

        job,

        profile_hash,

        engine_hash,

        model_identity

    )

    # Reuse an unchanged successful analysis.

    if not refresh and cache_key in cache:

        cached_entry = cache[cache_key]

        result = dict(
            cached_entry["result"]
        )

        # Refresh the job's collection metadata.

        for field in VOLATILE_FIELDS:

            if field in job:

                result[field] = job[field]

        result["cache_hit"] = True

        result["analysis_status"] = (
            "Cached AI result"
        )

        print(
            "CACHE HIT - Reusing previous AI analysis"
        )

        return result, "cached"

    # Check job relevance before calling Ollama.

    preliminary_result = v2.match_job_v2(
        job,
        candidate_evidence
    )

    if (
        preliminary_result["job_relevance"]
        == "Outside target field"
    ):

        preliminary_result["match_score"] = None

        preliminary_result["matching_version"] = "3.1"

        preliminary_result["score_is_provisional"] = True

        preliminary_result["cache_hit"] = False

        preliminary_result["analysis_status"] = (
            "Outside target field"
        )

        preliminary_result["review_flags"].append(
            "AI analysis skipped: outside target field."
        )

        print(
            "SKIPPED - Outside target field"
        )

        return preliminary_result, "skipped"

    print(
        "CACHE MISS - Running new AI analysis",
        flush=True
    )

    start_time = time.perf_counter()

    # Reuse our existing Version 3.1 engine.

    result = v3.match_job(
        job,
        profile,
        candidate_evidence
    )

    elapsed = time.perf_counter() - start_time

    result["cache_hit"] = False

    result["analysis_status"] = (
        "New AI analysis"
    )

    result["analysis_duration_seconds"] = round(
        elapsed, 2
    )

    result["analysed_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    # Cache only successful analyses with
    # verified requirements.

    if result.get("ai_requirements"):

        cache[cache_key] = {

            "job_id": job.get("job_id", ""),

            "company": job.get("company", ""),

            "job_title": job.get("job_title", ""),

            "cached_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "result": result

        }

        # Save after every successful analysis.
        # Progress is retained if processing stops.

        save_json(
            cache,
            CACHE_PATH
        )

        print(
            "AI result saved to cache."
        )

    else:

        print(
            "No verified requirements. "
            "Result not cached."
        )

    print(
        f"Analysis duration: {elapsed:.1f} seconds"
    )

    return result, "new"


# ==========================================
# MAIN PROGRAM
# ==========================================

def main():

    parser = argparse.ArgumentParser(
        description="Cached local AI job matching"
    )

    parser.add_argument(
        "--test",
        action="store_true",
        help="Test one filtered vacancy"
    )

    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Ignore existing cached results"
    )

    args = parser.parse_args()

    print("=" * 60)

    print("AI JOB SEARCH - CACHED MATCHING ENGINE")

    print("=" * 60)

    overall_start = time.perf_counter()

    # Load original candidate profile.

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

    # Read filtered jobs instead of all unique jobs.

    jobs = load_json(
        FILTERED_JOBS_PATH
    )

    target_jobs = [

        job for job in jobs

        if job.get("target_role", False)

    ]

    if not target_jobs:

        raise SystemExit(
            "No filtered target vacancies found. "
            "Previous matching results were preserved."
        )

    # Generate fingerprints.

    profile_hash = generate_hash(
        original_profile
    )

    engine_hash = get_engine_hash()

    model_identity = get_model_identity()

    cache = load_cache()

    initial_cache_size = len(cache)

    print(
        "\nExisting cache entries:",
        initial_cache_size
    )

    # ======================================
    # SINGLE JOB TEST
    # ======================================

    if args.test:

        preferred_jobs = [

            job for job in target_jobs

            if "bess" in job.get(
                "job_title", ""
            ).lower()

            and job.get(
                "company", ""
            ).casefold() == "second foundation"

        ]

        if preferred_jobs:

            target_jobs = preferred_jobs[:1]

        else:

            suitable_jobs = [

                job for job in target_jobs

                if v2.match_job_v2(
                    job,
                    candidate_evidence
                )["job_relevance"]
                != "Outside target field"

            ]

            if not suitable_jobs:

                raise SystemExit(
                    "No suitable test vacancy found."
                )

            target_jobs = suitable_jobs[:1]

        print(
            "\nTEST MODE: One vacancy only."
        )

    if args.refresh:

        print(
            "REFRESH MODE: Existing cache ignored."
        )

    print(
        "Jobs to process:",
        len(target_jobs)
    )

    results = []

    cache_hits = 0

    new_analyses = 0

    skipped_jobs = 0

    failed_jobs = 0

    # ======================================
    # PROCESS FILTERED VACANCIES
    # ======================================

    for number, job in enumerate(
        target_jobs,
        start=1
    ):

        print(
            "\n" + "-" * 60
        )

        print(
            f"[{number}/{len(target_jobs)}] "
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

        try:

            result, status = analyse_job(

                job,

                profile,

                candidate_evidence,

                profile_hash,

                engine_hash,

                model_identity,

                cache,

                refresh=args.refresh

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

            print(
                f"AI analysis failed: {error}"
            )

            result = create_fallback(
                job,
                candidate_evidence,
                error
            )

        results.append(result)

        score = result.get(
            "match_score"
        )

        if score is not None:

            print(
                f"Match: {score}%"
            )

        else:

            print(
                "Match: Manual review required"
            )

        if args.test:

            v3.display_requirements(result)

    # ======================================
    # SORT AND SUMMARIZE
    # ======================================

    results = v2.sort_jobs(results)

    scored_jobs = [

        job for job in results

        if job.get("match_score") is not None

    ]

    elapsed = (
        time.perf_counter() - overall_start
    )

    ai_jobs = (
        cache_hits + new_analyses + failed_jobs
    )

    cache_hit_rate = (

        cache_hits / ai_jobs * 100

        if ai_jobs else 0

    )

    print("\n" + "=" * 60)

    print("CACHED AI MATCHING SUMMARY")

    print("=" * 60)

    print(
        "Filtered jobs processed:",
        len(results)
    )

    print(
        "Cached results reused:",
        cache_hits
    )

    print(
        "New AI analyses:",
        new_analyses
    )

    print(
        "Jobs outside target field:",
        skipped_jobs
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
        f"Cache hit rate: "
        f"{cache_hit_rate:.1f}%"
    )

    print(
        f"Total processing time: "
        f"{elapsed:.2f} seconds"
    )

    if scored_jobs:

        best = scored_jobs[0]

        print("\nHIGHEST SCORING JOB:")

        print(
            best["job_title"]
        )

        print(
            best["company"]
        )

        print(
            f"Match: {best['match_score']}%"
        )

    # ======================================
    # SAVE MATCHING RESULTS
    # ======================================

    if args.test:

        print(
            "\nTest completed."
        )

        print(
            "Cache updated when applicable."
        )

        print(
            "Previous matching results were not overwritten."
        )

    else:

        if (
            ai_jobs > 0
            and failed_jobs == ai_jobs
        ):

            raise SystemExit(
                "All AI analyses failed. "
                "Previous matching results were preserved."
            )

        save_json(
            results,
            OUTPUT_PATH
        )

        print(
            f"\nMatching results saved to:\n"
            f"{OUTPUT_PATH}"
        )

    print(
        f"\nCache file:\n{CACHE_PATH}"
    )

    print("=" * 60)


if __name__ == "__main__":

    main()
