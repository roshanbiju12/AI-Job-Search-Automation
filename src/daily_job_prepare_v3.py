"""V3: daily collection and reports, with optional explicitly authorized AI matching.
Default/--saved: no AI calls. --run --auto-match requires the approved evidence
file SHA256. Existing matching preview and shared rolling quota remain enforced.
Run separately from other project scripts. Never submits applications.
"""
import argparse
import hashlib
import re
import json
from datetime import datetime
from pathlib import Path
import subprocess
import sys

BASE = Path(__file__).resolve().parent.parent
SRC = BASE / 'src'
DATA = BASE / 'data'
LOCK = DATA / 'daily_job_prepare.lock'
MAX_LOSS = 0.20  # conservative review threshold, not proof of closure
EVIDENCE = BASE / "profile" / "verified_ai_evidence.txt"
MAX_AUTO_BATCH = 10


def run_script(name, args, log):
    path = SRC / name
    print(f'\n>>> {name} {" ".join(args)}', flush=True)
    log.write(f'\n>>> {name} {" ".join(args)}\n')
    log.flush()
    subprocess.run([sys.executable, '-u', str(path), *args], cwd=BASE,
                   stdout=log, stderr=subprocess.STDOUT, check=True)
    print('Completed. Details in log.', flush=True)


def check_review():
    # The existing validator also checks timestamps, ID differences and missing groups.
    import apply_job_refresh as apply_refresh
    old, fresh, review, missing = apply_refresh.validate()
    from collections import Counter
    def groups(rows):
        return Counter((apply_refresh.refresh.source_of(r), str(r.get('company', ''))) for r in rows)
    before, after = groups(old), groups(fresh)
    old_ids = {r['job_id']: (apply_refresh.refresh.source_of(r), str(r.get('company',''))) for r in old}
    absent = Counter(old_ids[r['job_id']] for r in missing)
    if len(missing) / len(old) > MAX_LOSS:
        raise ValueError('More than 20% of old job IDs are absent. Review manually; live database unchanged.')
    for group, n in before.items():
        # Even if new postings offset removals, substantial disappearance requires review.
        if absent[group] / n > MAX_LOSS or (n - after[group]) / n > MAX_LOSS:
            raise ValueError(f'More than 20% of records disappeared for {group[0]} / {group[1]}. Review manually; live database unchanged.')
    return len(old), len(fresh), len(review['new_job_ids']), len(missing)


def auto_match_decision(approved_hash, preview, expected_preview, limit):
    """Return a safe skip reason, or None when execution is permitted."""
    try:
        if hashlib.sha256(EVIDENCE.read_bytes()).hexdigest() != approved_hash.lower():
            return 'Verified evidence changed; reapprove the file before cloud matching.'
        if preview.read_bytes() != expected_preview:
            return 'AI preview changed after preparation; automatic matching skipped.'
        if not any(line.startswith('JOB ID: ') for line in expected_preview.decode('utf-8').splitlines()):
            return 'No uncached vacancies selected.'
        if (DATA / 'job_pipeline.lock').exists():
            return 'Another pipeline is active.'
        import hybrid_matcher_pilot as pilot
        remaining = max(0, pilot.PILOT_BUDGET - len(pilot.usage()))
        if remaining == 0:
            return 'Shared rolling 24-hour request budget exhausted.'
        return None
    except (OSError, ValueError, ImportError, AttributeError):
        return 'Evidence, preview or request-budget check failed; no automatic AI calls.'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_mutually_exclusive_group()
    modes.add_argument('--saved', action='store_true', help='Test rebuild using the current saved database')
    modes.add_argument('--run', action='store_true', help='Fetch and activate fresh company records if checks pass')
    p.add_argument('--limit', type=int, default=3)
    p.add_argument('--auto-match', action='store_true', help='Opt in to daily Gemini matching after successful preparation')
    p.add_argument('--approved-evidence-sha256', help='SHA256 of the explicitly reviewed evidence file')
    a = p.parse_args()
    if not 1 <= a.limit <= 14:
        p.error('--limit must be 1 through 14')
    if a.auto_match:
        if not a.run or a.saved:
            p.error('--auto-match requires --run (saved tests never call AI)')
        if a.limit > MAX_AUTO_BATCH:
            p.error('--auto-match permits at most 10 new vacancies per run')
        if not a.approved_evidence_sha256 or not re.fullmatch(r'[0-9a-fA-F]{64}', a.approved_evidence_sha256):
            p.error('--auto-match requires a valid --approved-evidence-sha256')
    elif a.approved_evidence_sha256:
        p.error('--approved-evidence-sha256 requires --auto-match')
    if not (a.run or a.saved):
        print('Plan: refresh company postings -> validate and archive -> rebuild queue -> generate private AI preview.')
        print('Also updates Excel and both dashboards. No AI requests unless --auto-match is explicitly enabled.')
        print('Use --saved for a local test, or --run for fresh collection.')
        return
    DATA.mkdir(parents=True, exist_ok=True)
    logs = BASE / 'logs'
    logs.mkdir(exist_ok=True)
    path = logs / ('daily_prepare_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.log')
    if (DATA / 'job_pipeline.lock').exists():
        raise SystemExit('Existing pipeline lock detected. Finish the other run first.')
    try:
        with LOCK.open('x', encoding='utf-8') as f:
            f.write(datetime.now().isoformat())
    except FileExistsError:
        raise SystemExit('Daily runner lock exists; check for another running instance.') from None
    try:
        with path.open('w', encoding='utf-8') as log:
            print('Log:', path, flush=True)
            scripts = ['run_job_pipeline.py', 'email_job_report.py', 'hybrid_batch_matcher.py', 'hybrid_excel_export.py', 'job_dashboard.py']
            if a.run:
                scripts += ['gmail_job_collector_v2.py', 'portal_email_collector.py']
            if a.run:
                scripts += ['refresh_job_sources.py', 'apply_job_refresh.py']
            for name in scripts:
                if not (SRC / name).is_file():
                    raise FileNotFoundError(SRC / name)
            if a.run:
                run_script('refresh_job_sources.py', ['--run'], log)
                counts = check_review()
                message = f'Guard checks passed: previous={counts[0]}, fresh={counts[1]}, new IDs={counts[2]}, unreturned IDs={counts[3]}'
                print(message)
                log.write(message + '\n')
                log.flush()
                run_script('apply_job_refresh.py', ['--apply'], log)
            run_script('run_job_pipeline.py', ['--rebuild', '--limit', str(a.limit)], log)
            rows = json.loads((DATA / 'ranked_priority_jobs.json').read_text(encoding='utf-8-sig'))
            preview = DATA / 'hybrid_batch_preview.txt'
            if not isinstance(rows, list) or not preview.is_file():
                raise ValueError('Missing ranked queue or AI preview.')
            preview_before = preview.read_bytes()
            reports = BASE / 'reports'
            old_reports = set(reports.glob('Hybrid_Job_Report_*.xlsx'))
            run_script('run_job_pipeline.py', ['--report-only', '--limit', str(a.limit)], log)
            if preview.read_bytes() != preview_before:
                raise ValueError('Report-only unexpectedly changed the AI-input preview. Prepare a new preview before AI matching.')
            created = set(reports.glob('Hybrid_Job_Report_*.xlsx')) - old_reports
            dashboard = reports / 'Job_Search_Dashboard.html'
            if not created or not dashboard.is_file():
                raise ValueError('Expected company report or dashboard missing.')
            report = max(created, key=lambda x: x.stat().st_mtime_ns)
            email_dashboard = reports / 'Email_Job_Opportunities.html'
            before = email_dashboard.stat().st_mtime_ns if email_dashboard.is_file() else None
            email_ok = True
            try:
                run_script('email_job_report.py', ['--refresh'] if a.run else [], log)
                if not email_dashboard.is_file() or email_dashboard.stat().st_mtime_ns == before:
                    raise ValueError('No fresh email dashboard generated.')
            except (OSError, ValueError, subprocess.CalledProcessError) as exc:
                email_ok = False
                warning = f'Email stage incomplete: {exc}. See log and email dashboard warnings; company report already saved.'
                print(warning, flush=True)
                log.write(warning + '\n')
            # First create cached reports as in V2. Only then attempt the explicitly
            # authorized cloud batch. This preserves usable reports on AI errors.
            ai_stage = 'Not requested; no AI requests sent.'
            ai_ok = True
            if a.auto_match:
                reason = ('Email stage incomplete; automatic matching skipped.' if not email_ok
                          else auto_match_decision(a.approved_evidence_sha256, preview, preview_before, a.limit))
                if reason:
                    ai_stage = 'Skipped: ' + reason + ' No AI requests sent by this stage.'
                else:
                    before_ai = set(reports.glob('Hybrid_Job_Report_*.xlsx'))
                    try:
                        # Reuses the existing exact-preview check and quota reservation.
                        # Do not rerank or change --limit between preview and execution.
                        run_script('run_job_pipeline.py', ['--run', '--limit', str(a.limit)], log)
                        after_ai = set(reports.glob('Hybrid_Job_Report_*.xlsx')) - before_ai
                        if not after_ai or not dashboard.is_file():
                            raise ValueError('AI stage did not generate the expected reports.')
                        report = max(after_ai, key=lambda x: x.stat().st_mtime_ns)
                        ai_stage = 'Completed; see HYBRID BATCH SUMMARY in log for actual requests, scores and deferrals.'
                    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
                        ai_ok = False
                        ai_stage = f'Incomplete: {type(exc).__name__}. Check log; earlier reports and any committed analyses retained.'
                        newer = set(reports.glob('Hybrid_Job_Report_*.xlsx')) - before_ai
                        if newer:
                            report = max(newer, key=lambda x: x.stat().st_mtime_ns)
            lines = ['DAILY PREPARATION SUMMARY', 'Mode: ' + ('Fresh company and email refresh' if a.run else 'Saved database test (no email refresh)'),
                     f'Queued jobs: {len(rows)}', f'New jobs in AI preview: {sum(s.startswith("JOB ID: ") for s in preview.read_text(encoding="utf-8").splitlines())}',
                     f'Preview: {preview}', f'Excel report: {report}', f'Company dashboard: {dashboard}',
                     f'Email dashboard: {email_dashboard}', 'Email stage: ' + ('Completed' if email_ok else 'Incomplete; inspect log'),
                     'Automatic AI stage: ' + ai_stage,
                     'Email references remain separate. Scores provisional; no applications submitted.',
                     f'Log: {path}']
            if not a.auto_match:
                lines.insert(-1, f'After reviewing preview, run: python src/run_job_pipeline.py --run --limit {a.limit}')
            print('\n' + '\n'.join(lines))
            log.write('\n' + '\n'.join(lines) + '\n')
            if not email_ok or not ai_ok:
                raise SystemExit(1)
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.CalledProcessError) as e:
        message = f'Daily preparation stopped: {e}. Check {path}. Earlier successful stages may have committed; no later stage ran.'
        with path.open('a', encoding='utf-8') as log:
            log.write('\n' + message + '\n')
        raise SystemExit(message) from None
    finally:
        LOCK.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
