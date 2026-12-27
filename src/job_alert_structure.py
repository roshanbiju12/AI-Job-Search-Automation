"""Inspect selected job-alert email structures locally, without following links.
Print only counts and generic link patterns; no subjects, private links or bodies.
"""
import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
from email import policy
from email.parser import BytesParser
import imaplib
import os
import re
from urllib.parse import urlsplit
from bs4 import BeautifulSoup
from dotenv import dotenv_values
from job_alert_inventory import BASE, PROVIDERS, classify

TARGETS = ('StepStone', 'Agentur fuer Arbeit', 'Indeed', 'Glassdoor')
ALERT = re.compile(r'job.?alert|job.?agent|job.?mail|stellenangebote|stellenempfehlung|neue jobs|neue stellen|jobsuche|job recommendations|jobs for you', re.I)
ACCOUNT = re.compile(r'best[aä]tig|verifiz|aktivier|passwort|password|verify|confirm|anmeld|registrier|security|sicherheit', re.I)
PLAIN_URL = re.compile(r'https?://[^\s<>"\']+', re.I)

def provider_host(host, provider):
    return any(host == d or host.endswith('.' + d) for d in PROVIDERS[provider])

def link_kind(url, provider):
    try:
        u = urlsplit(url)
        host = (u.hostname or '').lower().rstrip('.')
    except ValueError:
        return 'invalid'
    if u.scheme.lower() not in ('http', 'https') or not host:
        return 'non-web'
    if not provider_host(host, provider):
        return 'external-host (not followed)'
    path = u.path.lower()
    if re.search(r'unsubscribe|abmelden|opt.?out|preferences|einstellungen|privacy|datenschutz|impressum', path):
        return 'account/preferences'
    if provider == 'StepStone' and ('/stellenangebote--' in path or re.search(r'/job(?:s)?/[^/]+', path)):
        return 'possible direct job: /stellenangebote--... or /job/...'
    if provider == 'Agentur fuer Arbeit' and '/jobsuche/jobdetail/' in path:
        return 'possible direct job: /jobsuche/jobdetail/...'
    if provider == 'Indeed' and (path.rstrip('/') in ('/viewjob','/rc/clk','/pagead/clk') or '/job/' in path):
        return 'possible job: /viewjob or job redirect'
    if provider == 'Glassdoor' and ('job-listing' in path or '/job/' in path):
        return 'possible job: /job-listing/...'
    if re.search(r'click|track|redirect|/r/|/c/|/clk|/link|/email', path) or host.startswith(('click.','track.','links.','email.','mail.')):
        return 'provider tracking/redirect (not followed)'
    return 'other provider link'

def examine(raw, provider):
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    subject = str(msg.get('Subject',''))
    subject_type = 'account-like' if ACCOUNT.search(subject) else 'alert-like' if ALERT.search(subject) else 'other subject'
    links = set()
    for part in msg.walk():
        if part.get_content_disposition() == 'attachment' or part.get_content_type() not in ('text/plain','text/html'):
            continue
        try:
            value = part.get_content()
        except (ValueError, LookupError, UnicodeError):
            continue
        if not isinstance(value, str):
            continue
        if part.get_content_type() == 'text/html':
            soup = BeautifulSoup(value, 'html.parser')
            links.update(str(a['href']).strip() for a in soup.find_all('a', href=True))
        else:
            links.update(u.rstrip('.,);]') for u in PLAIN_URL.findall(value))
    counts = Counter(link_kind(u, provider) for u in links)
    return subject_type, counts

def extract_record(records):
    return next((r[1] for r in records or [] if isinstance(r, tuple) and isinstance(r[1], bytes)), None)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--days', type=int, default=30)
    p.add_argument('--limit', type=int, default=200)
    a = p.parse_args()
    if not 1 <= a.days <= 90 or not 1 <= a.limit <= 500:
        p.error('days must be 1-90 and limit 1-500')
    cfg = dotenv_values(BASE / '.env')
    address = os.environ.get('GMAIL_ADDRESS') or cfg.get('GMAIL_ADDRESS')
    password = os.environ.get('GMAIL_APP_PASSWORD') or cfg.get('GMAIL_APP_PASSWORD')
    if not address or not password:
        raise SystemExit('Missing Gmail credentials in project .env.')
    messages = Counter(); subject_types = Counter(); links = {p:Counter() for p in TARGETS}
    failures = 0; oversized = 0; conn = None
    try:
        conn = imaplib.IMAP4_SSL('imap.gmail.com', 993, timeout=30)
        conn.login(address, password.replace(' ', ''))
        status, _ = conn.select('INBOX', readonly=True)
        if status != 'OK': raise RuntimeError('Cannot select inbox')
        since = (datetime.now(timezone.utc)-timedelta(days=a.days)).strftime('%d-%b-%Y')
        status, data = conn.uid('search', None, 'SINCE', since)
        if status != 'OK': raise RuntimeError('Cannot search inbox')
        ids = data[0].split() if data and data[0] else []
        for uid in reversed(ids[-a.limit:]):
            status, records = conn.uid('fetch', uid, '(RFC822.SIZE BODY.PEEK[HEADER.FIELDS (FROM SENDER SUBJECT)])')
            header = extract_record(records)
            if status != 'OK' or header is None:
                failures += 1; continue
            provider, _ = classify(header)
            if provider not in TARGETS: continue
            size = next((re.search(rb'RFC822\.SIZE\s+(\d+)', r[0], re.I) for r in records if isinstance(r,tuple) and isinstance(r[0],bytes) and re.search(rb'RFC822\.SIZE\s+(\d+)',r[0],re.I)), None)
            if not size or int(size.group(1)) > 2_000_000:
                oversized += 1; continue
            status, records = conn.uid('fetch', uid, '(BODY.PEEK[])')
            raw = extract_record(records)
            if status != 'OK' or raw is None:
                failures += 1; continue
            try:
                kind, counts = examine(raw, provider)
            except (ValueError, TypeError, UnicodeError):
                failures += 1; continue
            messages[provider] += 1
            subject_types[provider,kind] += 1
            links[provider].update(counts)
        print('\nJOB ALERT STRUCTURE SUMMARY')
        print(f'Inbox messages: {len(ids)} | Header scan limited: {len(ids)>a.limit}')
        for provider in TARGETS:
            print(f'\n{provider}: {messages[provider]} messages inspected')
            print('  Subject categories: ' + ', '.join(f'{k}={subject_types[provider,k]}' for k in ('alert-like','account-like','other subject')))
            for k,n in sorted(links[provider].items()): print(f'  {k}: {n}')
        print(f'Failed inspections: {failures} | Oversized/unknown-size messages skipped: {oversized}')
        print('Counts are heuristic link occurrences, not confirmed unique vacancies.')
        print('No links followed, no emails changed, no AI requests sent, no message contents saved.')
    except (OSError, imaplib.IMAP4.error, RuntimeError) as e:
        raise SystemExit(f'Inspection stopped ({type(e).__name__}). Check Gmail locally.') from None
    finally:
        if conn is not None:
            try: conn.logout()
            except (OSError, imaplib.IMAP4.error): pass

if __name__ == '__main__': main()
