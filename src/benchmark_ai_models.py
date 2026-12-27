"""Compare local models using the existing V3 matching engine; no cache writes."""
import argparse
import json
import time
from pathlib import Path
from statistics import mean

import job_matcher as v1
import job_matcher_v2 as v2
import job_matcher_v3 as v3

BASE = Path(__file__).resolve().parent.parent
MODELS = ('qwen3:4b', 'qwen3:1.7b')
PREFERRED = ()


def choose_jobs(jobs, evidence, count):
    eligible = [j for j in jobs if j.get('description') and
                v2.match_job_v2(j, evidence).get('job_relevance') != 'Outside target field']
    selected = []
    for company, title in PREFERRED:
        match = next((j for j in eligible if company in j.get('company', '').casefold()
                      and title in j.get('job_title', '').casefold()), None)
        if match is not None and match not in selected:
            selected.append(match)
    selected.extend(j for j in eligible if j not in selected)
    return selected[:count]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--jobs', type=int, default=2)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error('--jobs must be positive')
    original_profile = v1.load_json(v1.PROFILE_PATH)
    profile = v3.prepare_profile(original_profile)
    evidence = v1.build_candidate_evidence(original_profile)
    jobs = v1.load_json(BASE / 'data' / 'priority_jobs.json')
    selected = choose_jobs(jobs, evidence, args.jobs)
    if not selected:
        raise SystemExit('No suitable jobs with descriptions found.')
    rows = []
    original_model = v3.MODEL
    try:
        for model in MODELS:
            v3.MODEL = model
            for job in selected:
                print(f"\nMODEL: {model} | JOB: {job.get('job_title')}", flush=True)
                start = time.perf_counter()
                try:
                    result = v3.match_job(job, profile, evidence)
                    duration = round(time.perf_counter() - start, 2)
                    requirements = result.get('ai_requirements') or []
                    row = {'model': model, 'job_id': job.get('job_id'),
                           'job_title': job.get('job_title'), 'company': job.get('company'),
                           'seconds': duration, 'score': result.get('match_score'),
                           'requirements_count': len(requirements), 'requirements': requirements,
                           'review_flags': result.get('review_flags', []),
                           'status': 'analysed' if requirements else 'no AI requirements returned'}
                    print(f"Seconds: {duration} | Score: {row['score']} | Requirements: {len(requirements)} | {row['status']}")
                except Exception as exc:
                    row = {'model': model, 'job_id': job.get('job_id'),
                           'job_title': job.get('job_title'), 'seconds': round(time.perf_counter()-start, 2),
                           'status': 'failed', 'error': str(exc)}
                    print(f'Benchmark error: {exc}')
                rows.append(row)
    finally:
        v3.MODEL = original_model
    print('\n' + '='*60 + '\nAI MODEL BENCHMARK SUMMARY\n' + '='*60)
    for job in selected:
        print('\nJOB:', job.get('job_title'))
        for row in rows:
            if row['job_id'] == job.get('job_id'):
                print(f"{row['model']}: {row['seconds']} sec | score: {row.get('score')} | requirements: {row.get('requirements_count', 0)} | {row['status']}")
    complete_ids = [j.get('job_id') for j in selected if all(any(r['job_id']==j.get('job_id') and r['model']==m and r['status']=='analysed' for r in rows) for m in MODELS)]
    if complete_ids:
        averages = {m: mean(r['seconds'] for r in rows if r['model']==m and r['job_id'] in complete_ids and r['status']=='analysed') for m in MODELS}
        print('\nPaired successful jobs:', len(complete_ids))
        for m, seconds in averages.items():
            print(f'{m} mean: {seconds:.2f} sec')
        if averages[MODELS[1]] > 0:
            print(f'Speed ratio (4B / 1.7B): {averages[MODELS[0]] / averages[MODELS[1]]:.2f}x')
    else:
        print('\nNo complete successful model pairs; no speed comparison.')
    out = BASE / 'data' / 'ai_model_benchmark.json'
    out.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding='utf-8')
    print('\nBenchmark details saved:', out)
    print('Existing matching results and cache were not written by this script.')
    print('='*60)


if __name__ == '__main__':
    main()
