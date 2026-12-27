"""Combine saved job-alert snapshots in a private, read-only HTML report.
Default: local report only. --refresh: first run the two existing Gmail collectors.
No AI calls, automatic link visits, or changes to the main job database.
"""
import argparse
from collections import Counter
from datetime import datetime
import html
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlsplit

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / 'data'
REPORTS = BASE / 'reports'
INPUTS = ('email_jobs_v2.json', 'portal_email_jobs_preview.json')
COLLECTORS = ('gmail_job_collector_v2.py', 'portal_email_collector.py')


def esc(value):
    return html.escape(str(value if value is not None else ''), quote=True)


def canonical(row):
    """Accept only known HTTPS vacancy URL patterns, with tracking stripped."""
    url = row.get('apply_link')
    if not isinstance(url, str) or any(ord(c) < 33 for c in url):
        return None
    try:
        u = urlsplit(url)
        host = (u.hostname or '').lower()
        if u.scheme != 'https' or u.username or u.password or u.port not in (None, 443):
            return None
        if host in ('linkedin.com', 'www.linkedin.com'):
            m = re.fullmatch(r'/jobs/view/(\d+)/?', u.path)
            if m:
                return 'LinkedIn', 'linkedin_'+m[1], 'https://www.linkedin.com/jobs/view/'+m[1]+'/'
        if host in ('arbeitsagentur.de', 'www.arbeitsagentur.de'):
            m = re.fullmatch(r'/jobsuche/jobdetail/([A-Za-z0-9][A-Za-z0-9_-]{5,100})/?',u.path,re.I)
            if m and any(c.isdigit() for c in m[1]):
                return 'Agentur fuer Arbeit', 'ba_'+m[1], 'https://www.arbeitsagentur.de/jobsuche/jobdetail/'+m[1]
        if host in ('stepstone.de','www.stepstone.de'):
            m = re.fullmatch(r'/stellenangebote--[A-Za-z0-9._~%\-]+--(\d{5,15})-inline\.html/?',u.path,re.I)
            if m:
                return 'StepStone', 'stepstone_'+m[1], 'https://www.stepstone.de'+u.path.rstrip('/')
    except ValueError:
        pass
    return None


def load_snapshots(data):
    jobs = {}; rejected = 0; notes = []
    for name in INPUTS:
        path = data / name
        if not path.is_file():
            notes.append(f'{name}: missing; source not included')
            continue
        rows = json.loads(path.read_text(encoding='utf-8-sig'))
        if not isinstance(rows,list) or not all(isinstance(r,dict) for r in rows):
            raise ValueError(f'Invalid job list in {name}')
        notes.append(f'{name}: {len(rows)} records; saved {datetime.fromtimestamp(path.stat().st_mtime):%Y-%m-%d %H:%M:%S}')
        for row in rows:
            ref = canonical(row)
            if not ref:
                rejected += 1
                continue
            provider,key,link = ref
            new = {'source':provider,'job_id':key,'apply_link':link}
            for k in ('job_title','company','location','job_type','collected_at'):
                v = row.get(k)
                new[k] = v.strip() if isinstance(v,str) else ''
            old = jobs.get(key)
            if old:
                for k,v in new.items():
                    if v and v != 'Unknown' and old.get(k) in (None,'','Unknown'):
                        old[k] = v
            else:
                jobs[key] = new
    partial = data / 'portal_email_jobs_partial.json'
    complete = data / 'portal_email_jobs_preview.json'
    if partial.is_file() and (not complete.is_file() or partial.stat().st_mtime >= complete.stat().st_mtime):
        notes.append('WARNING: a partial portal scan exists and is at least as recent as the complete snapshot. Partial records are not included; complete results may be stale.')
    return sorted(jobs.values(),key=lambda j:(j['source'],not bool(j['job_title']),j['company'].casefold(),j['job_title'].casefold(),j['job_id'])),notes,rejected


STYLE = '''
*{box-sizing:border-box}body{font:15px/1.5 system-ui,sans-serif;background:#f4f7fa;color:#172c40;margin:0}main{max-width:1300px;margin:auto;padding:28px}h1{font-size:30px;margin:0}p{color:#526679}.cards{display:flex;flex-wrap:wrap;gap:12px;margin:20px 0}.card{background:white;border:1px solid #dce4eb;padding:15px;border-radius:10px;min-width:145px}.card strong{display:block;font-size:26px}label{display:inline-flex;flex-direction:column;margin:0 12px 12px 0}input,select{font:inherit;padding:8px;border:1px solid #aebdca;border-radius:6px;background:white}input{min-width:230px}.tablewrap{overflow:auto;background:white;border:1px solid #dce4eb;border-radius:10px}table{width:100%;border-collapse:collapse;text-align:left}th,td{padding:10px;border-bottom:1px solid #dce4eb;vertical-align:top}th{background:#eaf1f5}a{color:#006674}small{color:#526679}tr[hidden]{display:none}footer{margin-top:20px}li{overflow-wrap:anywhere}@media(max-width:700px){main{padding:15px}}
'''
SCRIPT = '''
const search=document.getElementById('search'), source=document.getElementById('source'), rows=[...document.querySelectorAll('tbody tr')];
function filter(){let n=0;for(const r of rows){const ok=(!source.value||source.value===r.dataset.source)&&r.textContent.toLowerCase().includes(search.value.trim().toLowerCase());r.hidden=!ok;if(ok)n++;}document.getElementById('count').textContent=n+' of '+rows.length+' references';}search.addEventListener('input',filter);source.addEventListener('change',filter);filter();
'''


def generate(jobs, notes, rejected):
    counts=Counter(j['source'] for j in jobs)
    cards=''.join(f'<div class="card">{esc(k)}<strong>{v}</strong></div>' for k,v in [('Total references',len(jobs)),*((s,counts[s]) for s in ('LinkedIn','Agentur fuer Arbeit','StepStone'))])
    options=''.join(f'<option>{esc(s)}</option>' for s in sorted(counts))
    rows=[]
    for j in jobs:
        title=j['job_title'] or 'Title not extracted'
        rows.append(f'<tr data-source="{esc(j["source"])}"><td>{esc(j["source"])}</td><td><strong>{esc(title)}</strong><br><small>{esc(j["job_id"])}</small></td><td>{esc(j["company"] or "Not extracted")}</td><td>{esc(j["location"] or "Not extracted")}</td><td>{esc(j["job_type"] or "Unknown")}</td><td>Verify listing and full description</td><td><a href="{esc(j["apply_link"])}" target="_blank" rel="noopener noreferrer">Open vacancy</a></td></tr>')
    source_notes=''.join(f'<li>{esc(n)}</li>' for n in notes)
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="referrer" content="no-referrer"><title>Job alerts | Email opportunities</title><style>{STYLE}</style></head><body><main><h1>Email job opportunities</h1><p>Private local snapshot · {datetime.now():%Y-%m-%d %H:%M:%S} · <a href="Job_Search_Dashboard.html">Main AI job dashboard</a></p>{cards}<p>These are extracted references, not confirmed active or suitable vacancies. No AI match scores are assigned. Different providers may list the same vacancy. Indeed and Glassdoor are not yet integrated.</p><div><label>Search<input id="search" type="search" placeholder="Title, company, location"></label><label>Source<select id="source"><option value="">All</option>{options}</select></label></div><p id="count" aria-live="polite"></p><div class="tablewrap"><table><thead><tr><th>Source</th><th>Vacancy</th><th>Employer</th><th>Location</th><th>Type</th><th>Review status</th><th>Link</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div><footer><h2>Input snapshots</h2><ul>{source_notes}</ul><p>Rejected unsupported links: {rejected}. Only complete saved collector snapshots used; missing or stale input is not proof of no vacancies. No automatic external link visits or AI requests. Keep this report local.</p></footer></main><script>{SCRIPT}</script></body></html>'''


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--refresh',action='store_true',help='Run existing read-only Gmail collectors before reporting')
    a=p.parse_args()
    refresh_failed=False; refresh_notes=[]
    if a.refresh:
        for name,input_name in zip(COLLECTORS,INPUTS):
            path=BASE/'src'/name
            target=DATA/input_name
            before=target.stat().st_mtime_ns if target.is_file() else None
            print(f'>>> {name}',flush=True)
            if not path.is_file():
                refresh_failed=True; refresh_notes.append(f'WARNING: missing collector {name}'); continue
            result=subprocess.run([sys.executable,str(path)],cwd=BASE)
            after=target.stat().st_mtime_ns if target.is_file() else None
            if result.returncode or after is None or after==before:
                refresh_failed=True
                refresh_notes.append(f'WARNING: {name} did not confirm a new complete snapshot; using previous saved data if available.')
    try:
        jobs,notes,rejected=load_snapshots(DATA)
        notes=refresh_notes+notes
        REPORTS.mkdir(parents=True,exist_ok=True)
        out=REPORTS/'Email_Job_Opportunities.html'
        temp=out.with_suffix('.tmp.html')
        temp.write_text(generate(jobs,notes,rejected),encoding='utf-8')
        temp.replace(out)
        print('\nEMAIL OPPORTUNITIES REPORT SUMMARY')
        print('Unique provider references:',len(jobs))
        for s in ('LinkedIn','Agentur fuer Arbeit','StepStone'):
            print(f'{s}:',sum(j['source']==s for j in jobs))
        print('Titles extracted:',sum(bool(j['job_title']) for j in jobs))
        print('Unsupported links rejected:',rejected)
        for n in notes: print(n)
        print('Report:',out)
        print('No AI requests sent. Main matching database and cache unchanged.')
    except (OSError,ValueError,TypeError) as exc:
        p.exit(1,f'Email report failed: {exc}\n')
    if refresh_failed:
        p.exit(1,'One or more refreshes incomplete; report uses available saved snapshots.\n')

if __name__=='__main__':
    main()
