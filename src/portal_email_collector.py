"""Read-only Gmail extraction of direct BA and StepStone job links.
No redirect requests, no AI, no changes to the main database.
"""
import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
from email import policy
from email.parser import BytesParser
import imaplib
import json
import os
import re
from urllib.parse import urlsplit, parse_qsl, unquote
from bs4 import BeautifulSoup
from dotenv import dotenv_values
from job_alert_inventory import BASE, classify
from job_alert_structure import provider_host, extract_record, PLAIN_URL

TARGETS = ('Agentur fuer Arbeit', 'StepStone')
DEST_KEYS = {'url','u','target','targeturl','target_url','redirect','redirecturl','redirect_url','destination','dest','link','deeplink','deep_link','landingpage','landing_page','redirect_uri'}
MAX_BODY = 2_000_000


def canonical(url, provider):
    """Only explicit job-shaped provider URLs; drop all query and fragment data."""
    try:
        u = urlsplit(url.strip())
        host = (u.hostname or '').lower().rstrip('.')
        if u.scheme != 'https' or u.username or u.password or u.port not in (None,443):
            return None
        if not provider_host(host, provider):
            return None
        path = unquote(u.path)
        if provider == 'Agentur fuer Arbeit':
            m = re.fullmatch(r'/jobsuche/jobdetail/([A-Za-z0-9][A-Za-z0-9_-]{5,100})/?',path,re.I)
            if m and any(c.isdigit() for c in m[1]):
                return (f'ba_{m[1]}', f'https://www.arbeitsagentur.de/jobsuche/jobdetail/{m[1]}')
        elif provider == 'StepStone':
            # Recognize the German listing slug with a numeric listing ID.
            m = re.fullmatch(r'/stellenangebote--([A-Za-z0-9._~%\-]+)--(\d{5,15})-inline\.html/?',path,re.I)
            if m:
                return (f'stepstone_{m[2]}', f'https://{host}{u.path.rstrip("/")}')
    except (ValueError, UnicodeError):
        pass
    return None


def resolve_local(url, provider):
    direct = canonical(url, provider)
    if direct:
        return direct, 'direct'
    # Inspect only explicit destination query parameters on recognized provider hosts.
    # Never make network requests or decode opaque tracking tokens.
    try:
        u = urlsplit(url.strip())
        if u.scheme != 'https' or u.username or u.password or u.port not in (None,443) or not provider_host((u.hostname or '').lower().rstrip('.'),provider):
            return None, 'unresolved'
        for key, value in parse_qsl(u.query, max_num_fields=100):
            if key.lower() not in DEST_KEYS or len(value)>4000:
                continue
            for _ in range(3):
                direct = canonical(value, provider)
                if direct:
                    return direct, 'embedded'
                new = unquote(value)
                if new == value: break
                value = new
    except (ValueError, UnicodeError):
        pass
    return None, 'unresolved'


def urls_from_message(raw):
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    urls = set()
    for part in msg.walk():
        if part.get_content_disposition() == 'attachment' or part.get_content_type() not in ('text/plain','text/html'):
            continue
        try: value = part.get_content()
        except (ValueError, UnicodeError, LookupError): continue
        if not isinstance(value, str): continue
        if part.get_content_type() == 'text/html':
            soup=BeautifulSoup(value,'html.parser')
            urls.update(str(a['href']).strip() for a in soup.find_all('a',href=True))
        else:
            urls.update(v.rstrip('.,);]') for v in PLAIN_URL.findall(value))
    return urls


def collect(raw, provider, jobs, stats):
    for url in urls_from_message(raw):
        ref, method = resolve_local(url, provider)
        if not ref:
            stats[provider,'unresolved'] += 1
            continue
        key, link = ref
        stats[provider,method] += 1
        if key in jobs: continue
        jobs[key] = {'job_id':key,'source':provider+' Email','apply_link':link,
                     'job_title':'','company':'','location':'','job_type':'Unknown',
                     'description':'','target_role':None,'technical_fit':None,
                     'analysis_status':'Manual verification required',
                     'description_status':'Missing','extraction_status':'Job reference only',
                     'collected_at':datetime.now(timezone.utc).isoformat()}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--days',type=int,default=30)
    p.add_argument('--limit',type=int,default=200)
    a=p.parse_args()
    if not 1<=a.days<=90 or not 1<=a.limit<=500: p.error('days 1-90, limit 1-500')
    cfg=dotenv_values(BASE/'.env')
    address=os.environ.get('GMAIL_ADDRESS') or cfg.get('GMAIL_ADDRESS')
    password=os.environ.get('GMAIL_APP_PASSWORD') or cfg.get('GMAIL_APP_PASSWORD')
    if not address or not password: raise SystemExit('Missing Gmail credentials in project .env.')
    jobs={}; stats=Counter(); failures=skipped=0; conn=None
    try:
        conn=imaplib.IMAP4_SSL('imap.gmail.com',993,timeout=30)
        conn.login(address,password.replace(' ',''))
        status,_=conn.select('INBOX',readonly=True)
        if status!='OK': raise RuntimeError('Cannot select inbox')
        since=(datetime.now(timezone.utc)-timedelta(days=a.days)).strftime('%d-%b-%Y')
        status,data=conn.uid('search',None,'SINCE',since)
        if status!='OK': raise RuntimeError('Cannot search inbox')
        ids=data[0].split() if data and data[0] else []
        for uid in reversed(ids[-a.limit:]):
            status, records=conn.uid('fetch',uid,'(RFC822.SIZE BODY.PEEK[HEADER.FIELDS (FROM SENDER SUBJECT)])')
            header=extract_record(records)
            if status!='OK' or header is None:
                failures+=1; continue
            provider,_=classify(header)
            if provider not in TARGETS: continue
            size=next((m for r in records or [] if isinstance(r,tuple) and isinstance(r[0],bytes) and (m:=re.search(rb'RFC822\.SIZE\s+(\d+)',r[0],re.I))),None)
            if not size or int(size[1])>MAX_BODY:
                skipped+=1; continue
            status,records=conn.uid('fetch',uid,'(BODY.PEEK[])')
            raw=extract_record(records)
            if status!='OK' or raw is None:
                failures+=1; continue
            try: collect(raw,provider,jobs,stats)
            except (ValueError,TypeError,UnicodeError): failures+=1; continue
            stats[provider,'messages']+=1
        # A partial scan is useful but should not replace a prior snapshot silently.
        if failures or skipped or len(ids)>a.limit:
            name='portal_email_jobs_partial.json'
        else: name='portal_email_jobs_preview.json'
        out=BASE/'data'/name
        out.parent.mkdir(parents=True,exist_ok=True)
        temp=out.with_suffix('.tmp')
        temp.write_text(json.dumps(list(jobs.values()),ensure_ascii=False,indent=2),encoding='utf-8')
        temp.replace(out)
        print('\nPORTAL EMAIL COLLECTION SUMMARY')
        print('Inbox messages:',len(ids),'| Scan limited:',len(ids)>a.limit)
        for provider in TARGETS:
            print(f'{provider}: messages={stats[provider,"messages"]}, direct={stats[provider,"direct"]}, embedded={stats[provider,"embedded"]}, unresolved/non-job={stats[provider,"unresolved"]}')
            print('  Unique job references:',sum(j['source']==provider+' Email' for j in jobs.values()))
        print('Total unique references:',len(jobs))
        print('Failed inspections:',failures,'| Oversized/unknown-size skipped:',skipped)
        print('Saved:',out)
        print('References require manual verification; no titles, employers or match scores inferred.')
        print('No redirects followed, no emails changed, no AI requests sent. Main database and cache unchanged.')
    except (OSError,imaplib.IMAP4.error,RuntimeError) as exc:
        raise SystemExit(f'Collection stopped ({type(exc).__name__}). Check Gmail locally.') from None
    finally:
        if conn is not None:
            try: conn.logout()
            except (OSError,imaplib.IMAP4.error): pass

if __name__=='__main__': main()
