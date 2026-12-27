"""Read-only inventory of likely job-alert providers in the dedicated Gmail inbox.
Only message headers are fetched. No bodies, links, credentials or subjects printed.
"""
import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses
import imaplib
import os
from pathlib import Path
import re
from dotenv import dotenv_values

BASE = Path(__file__).resolve().parent.parent
PROVIDERS = {
    'LinkedIn': ('linkedin.com',),
    'Indeed': ('indeed.com', 'indeed.de', 'indeed.nl', 'indeed.ch'),
    'StepStone': ('stepstone.de', 'stepstone.com', 'stepstone.nl', 'stepstone.ch'),
    'Glassdoor': ('glassdoor.com', 'glassdoor.de', 'glassdoor.nl', 'glassdoor.ch'),
    'Agentur fuer Arbeit': ('arbeitsagentur.de',),
}
SUBJECTS = {
    'LinkedIn': r'\blinkedin\b', 'Indeed': r'\bindeed\b',
    'StepStone': r'\bstepstone\b', 'Glassdoor': r'\bglassdoor\b',
    'Agentur fuer Arbeit': r'\b(?:agentur f[üu]r arbeit|arbeitsagentur|jobsuche der bundesagentur)\b',
}

def classify(header):
    msg = BytesParser(policy=policy.default).parsebytes(header)
    addresses = getaddresses([str(msg.get('From', '')), str(msg.get('Sender', ''))])
    domains = [a.rsplit('@', 1)[-1].lower().rstrip('.') for _, a in addresses if '@' in a]
    sender = {p for p, ds in PROVIDERS.items() if any(d == s or d.endswith('.' + s) for d in domains for s in ds)}
    subject = str(msg.get('Subject', ''))
    possible = {p for p, pattern in SUBJECTS.items() if re.search(pattern, subject, re.I)}
    if len(sender) == 1:
        return next(iter(sender)), 'sender-domain'
    if len(sender) == 0 and len(possible) == 1:
        return next(iter(possible)), 'subject-only'
    return 'Unclassified', 'unknown'

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--days', type=int, default=30)
    parser.add_argument('--limit', type=int, default=200)
    a = parser.parse_args()
    if not 1 <= a.days <= 90 or not 1 <= a.limit <= 500:
        parser.error('days must be 1-90 and limit 1-500')
    cfg = dotenv_values(BASE / '.env')
    address = os.environ.get('GMAIL_ADDRESS') or cfg.get('GMAIL_ADDRESS')
    password = os.environ.get('GMAIL_APP_PASSWORD') or cfg.get('GMAIL_APP_PASSWORD')
    if not address or not password:
        raise SystemExit('Missing GMAIL_ADDRESS or GMAIL_APP_PASSWORD in project .env.')
    counts = Counter()
    failures = 0
    conn = None
    try:
        conn = imaplib.IMAP4_SSL('imap.gmail.com', 993, timeout=30)
        conn.login(address, password.replace(' ', ''))
        status, _ = conn.select('INBOX', readonly=True)
        if status != 'OK':
            raise RuntimeError('Cannot select inbox')
        since = (datetime.now(timezone.utc) - timedelta(days=a.days)).strftime('%d-%b-%Y')
        status, data = conn.uid('search', None, 'SINCE', since)
        if status != 'OK':
            raise RuntimeError('Cannot search inbox')
        ids = data[0].split() if data and data[0] else []
        for uid in reversed(ids[-a.limit:]):
            status, records = conn.uid('fetch', uid, '(BODY.PEEK[HEADER.FIELDS (FROM SENDER SUBJECT)])')
            header = next((r[1] for r in records or [] if isinstance(r, tuple) and isinstance(r[1], bytes)), None)
            if status != 'OK' or header is None:
                failures += 1
                continue
            try:
                counts[classify(header)] += 1
            except (ValueError, TypeError, UnicodeError):
                failures += 1
        print('\nJOB ALERT INVENTORY SUMMARY')
        print(f'Inbox messages in last {a.days} days: {len(ids)}')
        print(f'Headers inspected: {sum(counts.values())}; failed: {failures}')
        print(f'Inspection limited to newest {a.limit} messages: {len(ids) > a.limit}')
        for p in PROVIDERS:
            print(f'{p}: sender-domain={counts[p, "sender-domain"]}, subject-only={counts[p, "subject-only"]}')
        print(f'Unclassified: {counts["Unclassified", "unknown"]}')
        print('Provider counts are indicative, not verified job alerts. Forwarded or differently branded alerts may be unclassified.')
        print('No message bodies fetched, no emails changed, no AI requests sent.')
    except (OSError, imaplib.IMAP4.error, RuntimeError) as e:
        raise SystemExit(f'Inbox inspection stopped ({type(e).__name__}). Check Gmail connection and existing credentials locally.') from None
    finally:
        if conn is not None:
            try:
                conn.logout()
            except (OSError, imaplib.IMAP4.error):
                pass

if __name__ == '__main__':
    main()
