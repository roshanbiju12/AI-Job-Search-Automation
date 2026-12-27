"""Preview a fresh company-source collection without replacing live job data.
Run from the project src folder. No Gemini/Ollama requests are made.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
SRC = BASE / 'src'
DATA = BASE / 'data'
LIVE = DATA / 'collected_jobs.json'
PREVIEW = DATA / 'fresh_collected_jobs_preview.json'
REVIEW = DATA / 'fresh_collection_review.json'
LOCK = DATA / 'job_pipeline.lock'
COLLECTORS = (
    ('Greenhouse', 'job_collector.py'),
    ('Lever', 'lever_collector.py'),
    ('Ashby', 'ashby_collector.py'),
    ('SmartRecruiters', 'smartrecruiters_collector.py'),
)


def load_rows(path):
    rows = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(rows, list) or not all(isinstance(r, dict) and isinstance(r.get('job_id'), str) and r['job_id'].strip() for r in rows):
        raise ValueError(f'Invalid job database: {path}')
    return rows


def source_of(row):
    source = str(row.get('source', '')).casefold()
    job_id = row['job_id'].casefold()
    for name, _ in COLLECTORS:
        prefix = name.casefold()
        if source == prefix or source.startswith(prefix + ' ') or job_id.startswith((prefix + '_', prefix + ':', prefix + '-')):
            return name
    return 'Other'


def count_by_source(rows):
    return Counter(source_of(row) for row in rows)


def atomic_json(path, value):
    fd, filename = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp', dir=path.parent)
    temp = Path(filename)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(value, f, ensure_ascii=False, indent=2)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def compact(row):
    return {key: row.get(key, '') for key in ('job_id', 'source', 'company', 'job_title', 'location', 'apply_link', 'updated_at')}


def compare(old, fresh):
    # Compare job IDs, not language variants; normal deduplication happens later.
    old_by_id = {r['job_id']: r for r in old}
    fresh_by_id = {r['job_id']: r for r in fresh}
    new_ids = fresh_by_id.keys() - old_by_id.keys()
    absent_ids = old_by_id.keys() - fresh_by_id.keys()
    stable = lambda r: {k: v for k, v in r.items() if k not in ('collected_at', 'updated_at')}
    updated = [compact(fresh_by_id[i]) for i in sorted(old_by_id.keys() & fresh_by_id.keys()) if stable(old_by_id[i]) != stable(fresh_by_id[i])]
    company_counts = Counter((source_of(r), str(r.get('company', ''))) for r in old if source_of(r) != 'Other')
    fresh_counts = Counter((source_of(r), str(r.get('company', ''))) for r in fresh if source_of(r) != 'Other')
    return {
        'created_at': datetime.now(timezone.utc).isoformat(),
        'previous_records': len(old), 'preview_records': len(fresh),
        'previous_by_source': dict(count_by_source(old)), 'preview_by_source': dict(count_by_source(fresh)),
        'new_job_ids': [compact(fresh_by_id[i]) for i in sorted(new_ids)],
        'changed_job_ids': updated,
        'not_returned_job_ids': [compact(old_by_id[i]) for i in sorted(absent_ids)],
        'previous_companies_not_returned': [{'source': s, 'company': c, 'previous_records': count} for (s, c), count in sorted(company_counts.items()) if not fresh_counts[(s, c)]],
        'warning': 'Not returned does not prove a vacancy closed. Partial collector failures or changed results may be responsible. Review before replacing live data.',
    }


def refresh():
    old = load_rows(LIVE)
    if not old:
        raise ValueError('Live collected_jobs.json is empty; check your existing database first.')
    for _, script in COLLECTORS:
        if not (SRC / script).is_file():
            raise FileNotFoundError(SRC / script)
    # Separate temporary project tree: legacy collectors calculate paths from __file__.
    # No credentials or private profile are copied to it.
    with tempfile.TemporaryDirectory(prefix='source_refresh_', dir=DATA) as directory:
        root = Path(directory)
        stage_src = root / 'src'
        stage_data = root / 'data'
        stage_src.mkdir()
        stage_data.mkdir()
        for path in SRC.glob('*.py'):
            shutil.copy2(path, stage_src / path.name)
        stage_file = stage_data / LIVE.name
        atomic_json(stage_file, [])
        previous = []
        for name, script in COLLECTORS:
            print(f'\n>>> Refreshing {name}: {script}', flush=True)
            subprocess.run([sys.executable, str(stage_src / script)], cwd=root, check=True)
            rows = load_rows(stage_file)
            current_count = sum(source_of(r) == name for r in rows)
            if not current_count:
                raise RuntimeError(f'{name} returned no recognizable records; refusing to publish preview.')
            # Later collectors must retain every record from earlier sources.
            before = {r['job_id']: r for r in previous}
            after = {r['job_id']: r for r in rows}
            if any(after.get(i) != row for i, row in before.items()):
                raise RuntimeError(f'{name} unexpectedly changed or removed records from an earlier collector.')
            previous = rows
            print(f'{name} staged records: {current_count}', flush=True)
        # Preserve sources not handled by this refresh, e.g. future email integrations.
        ids = {r['job_id'] for r in previous}
        fresh = previous + [r for r in old if source_of(r) == 'Other' and r['job_id'] not in ids]
        review = compare(old, fresh)
        atomic_json(PREVIEW, fresh)
        atomic_json(REVIEW, review)
    print('\n' + '=' * 60)
    print('FRESH JOB COLLECTION SUMMARY')
    print('=' * 60)
    print('Previous collected records:', review['previous_records'])
    print('Fresh preview records:', review['preview_records'])
    for name, _ in COLLECTORS:
        print(f'{name}: {review["previous_by_source"].get(name, 0)} -> {review["preview_by_source"].get(name, 0)}')
    print('New job IDs:', len(review['new_job_ids']))
    print('Changed job IDs:', len(review['changed_job_ids']))
    print('Previous job IDs not returned:', len(review['not_returned_job_ids']))
    print('Previous company/source groups not returned:', len(review['previous_companies_not_returned']))
    for item in review['previous_companies_not_returned']:
        print(f'  REVIEW: {item["source"]} | {item["company"]} | {item["previous_records"]} previous records')
    print('Preview:', PREVIEW)
    print('Review:', REVIEW)
    print('Live collected_jobs.json, AI cache and Excel reports unchanged.')
    print('No AI requests sent. Preview only; missing jobs are not confirmed closed.')
    print('=' * 60)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true', help='Fetch company jobs into an isolated preview')
    args = parser.parse_args()
    if not args.run:
        print('Preview-only refresh. Use --run to fetch fresh company jobs.')
        return
    DATA.mkdir(parents=True, exist_ok=True)
    try:
        with LOCK.open('x', encoding='utf-8') as f:
            f.write(f'Fresh collection started {datetime.now().isoformat()}\n')
    except FileExistsError:
        raise SystemExit(f'Another pipeline may be running. Check before removing {LOCK}.') from None
    try:
        refresh()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f'Refresh stopped: {exc}. Live database unchanged. Do not apply an older preview.') from None
    finally:
        LOCK.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
