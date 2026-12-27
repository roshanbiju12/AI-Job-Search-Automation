"""Safely activate a reviewed company-source preview; never infer closure.
Place in src/ alongside refresh_job_sources.py. Default is read-only.
"""
import argparse
import shutil
from datetime import datetime, timezone, timedelta
from pathlib import Path
import json
import refresh_job_sources as refresh


def validate():
    old = refresh.load_rows(refresh.LIVE)
    fresh = refresh.load_rows(refresh.PREVIEW)
    review = json.loads(refresh.REVIEW.read_text(encoding='utf-8-sig'))
    if not old or not fresh:
        raise ValueError('Empty database or preview.')
    for name, rows in [('live', old), ('preview', fresh)]:
        if len({r['job_id'] for r in rows}) != len(rows):
            raise ValueError(f'Duplicate job IDs in {name}; investigate before applying.')
    created = datetime.fromisoformat(review['created_at'])
    age = datetime.now(timezone.utc) - created
    if not timedelta(minutes=-5) <= age <= timedelta(hours=24):
        raise ValueError('Preview is older than 24 hours or its timestamp is invalid. Refresh again.')
    if refresh.PREVIEW.stat().st_mtime_ns < refresh.LIVE.stat().st_mtime_ns:
        raise ValueError('Live database is newer than preview. Refresh again.')
    current = refresh.compare(old, fresh)
    for k, v in current.items():
        if k not in ('created_at', 'warning') and review.get(k) != v:
            raise ValueError(f'Preview/review/live mismatch ({k}). Refresh again.')
    if current['previous_companies_not_returned']:
        raise ValueError('At least one entire company/source group is missing. Investigate before applying.')
    missing_ids = {r['job_id'] for r in current['not_returned_job_ids']}
    missing = [r for r in old if r['job_id'] in missing_ids]
    return old, fresh, review, missing


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--apply', action='store_true', help='Activate reviewed preview with backup')
    args = p.parse_args()
    refresh.DATA.mkdir(parents=True, exist_ok=True)
    try:
        with refresh.LOCK.open('x', encoding='utf-8') as f:
            f.write('Applying job refresh\n')
    except FileExistsError:
        raise SystemExit('Another pipeline may be running. Do not remove its lock.') from None
    try:
        old, fresh, review, missing = validate()
        print('Previous records:', len(old))
        print('Fresh records:', len(fresh))
        print('New job IDs:', len(review['new_job_ids']))
        print('Changed job IDs:', len(review['changed_job_ids']))
        print('Not returned (closure unconfirmed):', len(missing))
        if not args.apply:
            print('Read-only validation passed. Review fresh_collection_review.json before --apply.')
            return
        backup = refresh.DATA / 'refresh_backups' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        backup.mkdir(parents=True, exist_ok=False)
        for path in (refresh.LIVE, refresh.PREVIEW, refresh.REVIEW):
            shutil.copy2(path, backup / path.name)
        refresh.atomic_json(backup / 'not_returned_jobs.json', {
            'status': 'not_returned_closure_unconfirmed',
            'observed_at': review['created_at'], 'jobs': missing})
        # Only commit after backups succeed; atomic write leaves previous file intact on write failure.
        refresh.atomic_json(refresh.LIVE, fresh)
        print('\nFRESH DATABASE UPDATE SUMMARY')
        print('Active records:', len(fresh))
        print('Previous database backup:', backup / refresh.LIVE.name)
        print('Not-returned archive:', backup / 'not_returned_jobs.json')
        print('AI cache, existing reports and application files unchanged.')
        print('No AI requests sent. Rebuild queue next with run_job_pipeline.py --rebuild --limit 3.')
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise SystemExit(f'Update stopped: {exc}') from None
    finally:
        refresh.LOCK.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
