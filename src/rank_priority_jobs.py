"""Preview a candidate-focused processing order without changing job records or cache."""
import argparse
import json
import math
import os
import re
import sys
import unicodedata
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / 'data'
INPUT = DATA / 'priority_jobs.json'
OUTPUT = DATA / 'ranked_priority_jobs.json'
REPORT = DATA / 'priority_ranking_review.json'

# Title preferences for this clean-energy / mechanical engineering profile.
# Weights are a scheduling heuristic, NOT a hiring or AI match percentage.
TITLE_RULES = (
    (40, 'Battery / energy storage', r'\b(?:batter\w*|bess|state of health|soh|energiespeicher\w*|energy storage|bidirectional charging|bidirektional\w* lad\w*|vehicle to x)\b'),
    (36, 'Materials / recycling / testing', r'\b(?:recycl\w*|biopolymer\w*|polymer\w*|werkstoff\w*|material science|materials science|materialwissenschaft\w*|material testing|werkstoffpruf\w*|laborakkreditierung|laborator\w*|testlabor\w*|material characterization|materialcharakteris\w*)\b'),
    (34, 'Hydrogen / electrolysis', r'\b(?:hydrogen\w*|wasserstoff\w*|electrolys\w*|elektrolys\w*|fuel cells?|brennstoffzell\w*)\b'),
    (32, 'Renewable / energy systems', r'\b(?:renewable\w*|erneuerbar\w* energ\w*|photovolta\w*|solar\w*|wind energy|windenergie\w*|energietechnik|energiemanagement|energy management|energy engineering|energy systems?|energy networks?|virtual power plant|virtuell\w* kraftwerk\w*)\b'),
    (30, 'Thermal / combustion', r'\b(?:heat pumps?|warmepump\w*|waermepump\w*|thermodynam\w*|thermal engineering|combustion|brennverfahren|alternative fuels?|alternativ\w* kraftstoff\w*)\b'),
    (20, 'Mechanical / engineering development', r'\b(?:mechanical engineering|maschinenbau|mechanikentwicklung|systems engineering|test rigs?|prufstand\w*|prufstands\w*|prototyp\w*|simulation\w*|modellierung|modeling|modelling)\b'),
    (12, 'Manufacturing / data / automation', r'\b(?:manufacturing\w*|fertigung\w*|automation\w*|automatisierung\w*|data science|data analysis|datenanalyse|machine learning|quality management|qualitatsmanagement|qualitaetsmanagement)\b'),
)


def normalize(text):
    text = unicodedata.normalize('NFKD', str(text or '').casefold())
    text = ''.join(c for c in text if not unicodedata.combining(c))
    return ' '.join(re.sub(r'[^a-z0-9]+', ' ', text).split())


def rank_job(job, preliminary):
    title = normalize(job.get('job_title'))
    hits = [(weight, label) for weight, label, pattern in TITLE_RULES
            if re.search(pattern, title)]
    title_points = max((weight for weight, _ in hits), default=0)
    raw = preliminary.get('match_score')
    keyword_score = None
    if isinstance(raw, (int, float)) and not isinstance(raw, bool) and math.isfinite(raw):
        keyword_score = min(100.0, max(0.0, float(raw)))
    # Missing preliminary scores are unknown; use a neutral scheduling value.
    queue_points = title_points + 0.6 * (keyword_score if keyword_score is not None else 50)
    outside = preliminary.get('job_relevance') == 'Outside target field'
    has_description = bool(str(job.get('description') or '').strip())
    tier = 2 if not outside and has_description else 1 if not outside else 0
    return {
        'job_id': job.get('job_id'), 'company': job.get('company'),
        'job_title': job.get('job_title'), 'location': job.get('location'),
        'apply_link': job.get('apply_link'),
        'queue_points': round(queue_points, 2),
        'title_points': title_points, 'title_signals': [label for _, label in hits],
        'preliminary_keyword_score': keyword_score,
        'existing_relevance': preliminary.get('job_relevance'),
        'has_description': has_description, 'queue_tier': tier,
    }


def save_json(path, value):
    tmp = path.with_suffix('.json.tmp')
    with tmp.open('w', encoding='utf-8') as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true', help='After preview, run existing batch matcher on ranked queue')
    parser.add_argument('--limit', type=int, default=5, help='Maximum new AI requests when --run is used')
    args = parser.parse_args()
    if args.limit < 1:
        parser.error('--limit must be positive')

    import job_matcher as v1
    import job_matcher_v2 as v2
    jobs = v1.load_json(INPUT)
    if not isinstance(jobs, list) or not jobs or not all(isinstance(j, dict) for j in jobs):
        raise SystemExit('Missing or invalid priority database. Existing outputs preserved.')
    evidence = v1.build_candidate_evidence(v1.load_json(v1.PROFILE_PATH))
    rows = [(job, rank_job(job, v2.match_job_v2(job, evidence))) for job in jobs]
    rows.sort(key=lambda pair: (-pair[1]['queue_tier'], -pair[1]['queue_points'], -pair[1]['title_points'], str(pair[0].get('job_title') or '').casefold()))
    # Keep the original dictionaries unchanged to preserve cache keys.
    save_json(OUTPUT, [job for job, _ in rows])
    save_json(REPORT, [row for _, row in rows])

    print('\n' + '=' * 60 + '\nPRIORITY QUEUE RANKING SUMMARY\n' + '=' * 60)
    print('Input vacancies:', len(jobs))
    print('Retained vacancies:', len(rows))
    print('With descriptions and not outside target field:', sum(row['queue_tier'] == 2 for _, row in rows))
    print('Missing descriptions, not outside target field:', sum(row['queue_tier'] == 1 for _, row in rows))
    print('Outside field according to existing V2 rules:', sum(row['queue_tier'] == 0 for _, row in rows))
    print('New AI requests in ranking stage: 0')
    print('\nTOP 15 PROCESSING PRIORITIES (not AI match scores):')
    for i, (_, row) in enumerate(rows[:15], 1):
        print(f"\n{i}. {row['job_title']} | {row['company']}")
        print('Location:', row['location'])
        print('Queue points:', row['queue_points'], '| Preliminary keyword score:', row['preliminary_keyword_score'])
        print('Title signals:', ', '.join(row['title_signals']) or 'None')
    print('\nRanked queue:', OUTPUT)
    print('Ranking review:', REPORT)
    print('Original priority jobs unchanged. Ranking stage did not write the AI cache.')
    if args.run:
        import priority_matcher
        priority_matcher.INPUT_PATH = OUTPUT
        previous_argv = sys.argv[:]
        try:
            sys.argv = ['priority_matcher.py', '--limit', str(args.limit)]
            priority_matcher.main()
        finally:
            sys.argv = previous_argv
    print('=' * 60)


if __name__ == '__main__':
    main()
