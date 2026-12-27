"""Run the existing job pipeline in two safe stages.
Default: rebuild the ranking from the existing priority database and preview.
--run: execute the exact reviewed preview and export Excel.
--rebuild: optionally regenerate filtering from the saved collected database.
V2: automatic dashboard export and report-only mode without AI requests.
This script does not fetch new jobs or submit applications.
"""
import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
SRC = BASE / 'src'
DATA = BASE / 'data'
REPORTS = BASE / 'reports'
LOCK = DATA / 'job_pipeline.lock'


def run_script(name, *args):
    path = SRC / name
    if not path.is_file():
        raise RuntimeError(f'Missing script: {path}')
    print(f'\n>>> {name} {" ".join(args)}', flush=True)
    subprocess.run([sys.executable, str(path), *args], cwd=BASE, check=True)


def read_records(path):
    data = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(data, list) or not all(isinstance(row, dict) for row in data):
        raise ValueError(f'Expected a list of job records: {path}')
    return data


def rebuild():
    rows = read_records(DATA / 'collected_jobs.json')
    if not rows:
        raise ValueError('Collected database is empty; refusing to rebuild.')
    backup = DATA / 'pipeline_backups' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    backup.mkdir(parents=True)
    names = ('unique_jobs.json', 'duplicate_jobs.json', 'multilingual_unique_jobs.json',
             'multilingual_duplicate_review.json', 'filtered_jobs.json', 'excluded_jobs.json',
             'location_review_jobs.json', 'priority_jobs.json', 'relevance_review_jobs.json',
             'low_priority_jobs.json', 'job_priority_summary.json', 'ranked_priority_jobs.json',
             'priority_ranking_review.json', 'hybrid_batch_preview.txt')
    for name in names:
        src = DATA / name
        if src.is_file():
            shutil.copy2(src, backup / name)
    print('Previous intermediate files backed up to:', backup, flush=True)
    # Confirmed reference matches only; uncertain pairs remain in the database.
    run_script('deduplicate_jobs.py')
    run_script('multilingual_deduplicator.py', '--apply')
    run_script('filter_jobs.py')
    run_script('prioritize_jobs.py')


def prepare(limit, rebuild_requested):
    if rebuild_requested:
        rebuild()
    run_script('rank_priority_jobs.py')
    run_script('hybrid_batch_matcher.py', '--limit', str(limit))
    print('\nPIPELINE PREPARATION SUMMARY')
    print('Preview:', DATA / 'hybrid_batch_preview.txt')
    print('No AI requests sent by this preparation stage.')
    print('Review the preview, confirm billing is disabled, then run:')
    print(f'python src/run_job_pipeline.py --run --limit {limit}')


def execute(limit, local_only=False, report_only=False):
    path = DATA / 'hybrid_batch_results.json'
    old_stamp = path.stat().st_mtime_ns if path.exists() else None
    run_script('hybrid_batch_matcher.py', '--report-only' if report_only else ('--local-only' if local_only else '--run'), '--limit', str(limit))
    if not path.exists() or path.stat().st_mtime_ns == old_stamp:
        raise RuntimeError('No fresh hybrid results found. Excel export stopped.')
    rows = read_records(path)
    queue = read_records(DATA / 'ranked_priority_jobs.json')
    ids = [r.get('job_id') for r in rows]
    queue_ids = [r.get('job_id') for r in queue]
    if not ids or not all(ids) or len(set(ids)) != len(ids) or set(ids) != set(queue_ids):
        raise ValueError('Hybrid results do not match the ranked queue. Excel export stopped.')
    before = set(REPORTS.glob('Hybrid_Job_Report_*.xlsx'))
    run_script('hybrid_excel_export.py')
    created = set(REPORTS.glob('Hybrid_Job_Report_*.xlsx')) - before
    if not created:
        raise RuntimeError('Excel exporter did not create a new report.')
    report = max(created, key=lambda p: p.stat().st_mtime_ns)
    dashboard = REPORTS / 'Job_Search_Dashboard.html'
    old_dashboard_stamp = dashboard.stat().st_mtime_ns if dashboard.exists() else None
    run_script('job_dashboard.py', '--previous', str(report))
    if not dashboard.is_file() or dashboard.stat().st_mtime_ns == old_dashboard_stamp:
        raise RuntimeError('No fresh dashboard found. The new Excel report has already been saved.')
    print('\n' + '=' * 60 + '\nJOB PIPELINE SUMMARY\n' + '=' * 60)
    print('Mode:', 'Report only (no AI requests)' if report_only else ('Local only' if local_only else 'Approved hybrid batch'))
    print('Total queued:', len(rows))
    for status in ('analysed', 'pending', 'needs review', 'missing description', 'failed'):
        print(f'{status.capitalize()}:', sum(r.get('status') == status for r in rows))
    print('Gemini results in snapshot:', sum(r.get('status') == 'analysed' and r.get('provider') == 'Gemini' for r in rows))
    print('Ollama results in snapshot:', sum(r.get('status') == 'analysed' and r.get('provider') == 'Ollama' for r in rows))
    print('Report:', report)
    print('Dashboard:', dashboard)
    print('Existing legacy matching results and cache unchanged by runner.')
    print('All scores provisional. No applications submitted.')
    print('=' * 60)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--run', action='store_true', help='Run matching against the reviewed preview and export Excel')
    mode.add_argument('--local-only', action='store_true', help='Run local matching and Excel export; no cloud requests')
    mode.add_argument('--report-only', action='store_true', help='Refresh snapshot, Excel and dashboard using cache and review holds; no AI requests')
    parser.add_argument('--rebuild', action='store_true', help='Rebuild intermediate data from saved collected_jobs.json during preparation')
    parser.add_argument('--limit', type=int, default=3, help='Maximum new vacancies to analyse (1-14)')
    args = parser.parse_args()
    if not 1 <= args.limit <= 14:
        parser.error('--limit must be 1 through 14')
    if args.rebuild and (args.run or args.local_only or args.report_only):
        parser.error('--rebuild is only for preview preparation')
    DATA.mkdir(parents=True, exist_ok=True)
    try:
        with LOCK.open('x', encoding='utf-8') as f:
            f.write(f'Started {datetime.now().isoformat()}\n')
    except FileExistsError:
        raise SystemExit(f'Another runner may be active. Check before removing {LOCK}.')
    try:
        if args.run or args.local_only or args.report_only:
            execute(args.limit, args.local_only, args.report_only)
        else:
            prepare(args.limit, args.rebuild)
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f'Pipeline stopped: a child script exited with code {exc.returncode}. No later stages executed.') from None
    except (OSError, ValueError, RuntimeError) as exc:
        raise SystemExit(f'Pipeline stopped: {exc}') from None
    finally:
        LOCK.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
