"""Generate a private, self-contained, read-only HTML dashboard from the hybrid snapshot."""
import argparse
import html
import math
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

import hybrid_excel_export as excel

BASE = Path(__file__).resolve().parent.parent
INPUT = BASE / 'data' / 'hybrid_batch_results.json'
REPORTS = BASE / 'reports'


def esc(value):
    return html.escape(str(value if value is not None else ''), quote=True)


def link(url):
    if not isinstance(url, str):
        return '—'
    try:
        p = urlsplit(url)
        if p.scheme.lower() in ('https', 'http') and p.hostname and not p.username and not p.password and not any(ord(c) < 33 for c in url):
            return f'<a href="{esc(url)}" target="_blank" rel="noopener noreferrer">Open vacancy</a>'
    except ValueError:
        pass
    return '—'


def requirement_html(row):
    reqs = [q for q in (row.get('requirements') or []) if isinstance(q, dict)]
    reason = row.get('review_reason') or row.get('deferred_reason') or ''
    pieces = []
    if reason:
        pieces.append(f'<p>{esc(reason)}</p>')
    if reqs:
        pieces.append('<table class="req"><thead><tr><th>Requirement</th><th>Importance / status</th><th>Candidate evidence</th></tr></thead><tbody>')
        for q in reqs:
            pieces.append(f'<tr><td>{esc(q.get("requirement_quote"))}<small>{esc(q.get("category"))}</small></td><td>{esc(q.get("importance"))}<br>{esc(q.get("status"))}</td><td>{esc(q.get("candidate_quote") or "Not evidenced")}</td></tr>')
        pieces.append('</tbody></table>')
    else:
        pieces.append('<p>No extracted requirements available in this snapshot.</p>')
    return '<details><summary>Inspect requirements</summary>' + ''.join(pieces) + '</details>'


def options(values):
    return '<option value="">All</option>' + ''.join(f'<option value="{esc(v)}">{esc(v)}</option>' for v in sorted(set(values), key=str.casefold) if v)


STYLE = '''
:root{color-scheme:light;--ink:#172c40;--muted:#526679;--line:#dce4eb;--accent:#087f8c;--paper:#f4f7fa}*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.5 system-ui,sans-serif}main{max-width:1460px;margin:auto;padding:28px}h1{font-size:30px;margin:0 0 4px}h2{font-size:19px;margin:0 0 12px}.muted,small{color:var(--muted)}small{display:block;font-size:12px;margin-top:3px}.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin:22px 0}.metric,.panel{background:white;border:1px solid var(--line);border-radius:12px;padding:16px}.metric strong{display:block;font-size:27px;font-variant-numeric:tabular-nums}.progress{height:9px;background:#dce4eb;border-radius:20px;overflow:hidden}.progress span{display:block;background:var(--accent);height:100%}.filters{display:flex;flex-wrap:wrap;gap:12px;align-items:end;margin:16px 0}label{display:flex;flex-direction:column;gap:4px;font-size:13px;font-weight:600}input,select,button{font:inherit;background:white;color:var(--ink);border:1px solid #aebdca;border-radius:6px;padding:8px}input[type=search]{min-width:220px}button{cursor:pointer}.tablewrap{overflow:auto}table{border-collapse:collapse;width:100%;text-align:left}th,td{border-bottom:1px solid var(--line);padding:10px;vertical-align:top}th{background:#eaf1f5;font-size:12px;text-transform:uppercase;letter-spacing:.03em}td{overflow-wrap:anywhere}.score{font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap}a{color:#006674}summary{cursor:pointer;font-weight:600;color:#006674}details{min-width:150px}details[open]{min-width:320px}.req{font-size:12px;margin-top:8px}.req td,.req th{padding:7px}.req th{text-transform:none}tr[hidden]{display:none}footer{margin-top:20px;font-size:13px;color:var(--muted)}@media(max-width:700px){main{padding:14px}.metric strong{font-size:23px}.tablewrap{max-height:none}}
'''
SCRIPT = '''
const ids=['search','company','state','kind','provider','minimum'];
const controls=Object.fromEntries(ids.map(id=>[id,document.getElementById(id)]));
const rows=Array.from(document.querySelectorAll('#jobs > tbody > tr'));
function filter(){
 const query=controls.search.value.trim().toLowerCase(); const min=controls.minimum.value;
 let shown=0;
 for(const row of rows){const d=row.dataset; const yes=(!query||d.search.toLowerCase().includes(query))&&(!controls.company.value||d.company===controls.company.value)&&(!controls.state.value||d.state===controls.state.value)&&(!controls.kind.value||d.kind===controls.kind.value)&&(!controls.provider.value||d.provider===controls.provider.value)&&(!min||(d.score!==''&&Number(d.score)>=Number(min)));row.hidden=!yes;if(yes)shown++;}
 document.getElementById('visible').textContent=shown+' of '+rows.length+' vacancies';
}
for(const c of Object.values(controls)){c.addEventListener('input',filter);c.addEventListener('change',filter);}
document.getElementById('reset').addEventListener('click',()=>{for(const c of Object.values(controls))c.value='';filter();});filter();
'''


def generate(rows, source, tracker, tracker_label):
    jobs = sorted(rows, key=excel.sort_key)
    counts = Counter(excel.job_status(r) for r in jobs)
    good = [r for r in jobs if excel.analysed(r)]
    providers = Counter(str(r.get('provider') or 'Unknown') for r in good)
    progress = 100 * len(good) / len(jobs)
    metrics = [('Shortlisted',len(jobs)),('Analysed',len(good)),('Pending',counts['Pending AI analysis']),('Needs review',counts['Needs review']),('Failed',counts['AI analysis failed']),('Missing description',counts['Missing description']),('Gemini',providers['Gemini']),('Ollama',providers['Ollama'])]
    cards = ''.join(f'<div class="metric"><small>{esc(k)}</small><strong>{v}</strong></div>' for k,v in metrics)
    body=[]
    rank=0
    for r in jobs:
        is_good=excel.analysed(r)
        if is_good: rank+=1
        status=excel.job_status(r)
        score=r['technical_fit'] if is_good else None
        company=str(r.get('company') or 'Unknown')
        title=str(r.get('job_title') or 'Unknown')
        loc=str(r.get('location') or 'Unknown')
        kind=str(r.get('job_type') or 'Unknown')
        provider=str(r.get('provider') or 'Not analysed')
        prior=tracker.get(str(r['job_id']))
        app=str(prior[6] or 'Not applied') if prior else 'Not tracked'
        opened=r.get('open_required') if is_good else None
        search=' '.join((company,title,loc,kind,status,app))
        attrs={'company':company,'state':status,'kind':kind,'provider':provider,'score':score,'search':search}
        attr=' '.join(f'data-{k}="{esc(v)}"' for k,v in attrs.items())
        body.append(f'<tr {attr}><td>{rank if is_good else "—"}</td><td><strong>{esc(title)}</strong><small>{esc(company)} · {esc(loc)}</small><small>{esc(kind)}</small></td><td class="score">{f"{score:.1f}%" if is_good else "—"}</td><td>{esc(opened) if opened is not None else "—"}</td><td>{esc(status)}<small>{esc(provider)}</small></td><td>{esc(app)}</td><td>{link(r.get("apply_link"))}</td><td>{requirement_html(r)}</td></tr>')
    companies=[str(r.get('company') or 'Unknown') for r in jobs]
    types=[str(r.get('job_type') or 'Unknown') for r in jobs]
    prov=[str(r.get('provider') or 'Not analysed') for r in jobs]
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="referrer" content="no-referrer"><title>AI Job Search | Dashboard</title><style>{STYLE}</style></head><body><main>
<h1>AI Job Search</h1><div class="muted">Local dashboard · snapshot generated {datetime.now():%Y-%m-%d %H:%M:%S}</div><small>Results snapshot: {esc(source.name)} · modified {datetime.fromtimestamp(source.stat().st_mtime):%Y-%m-%d %H:%M:%S}</small>
<div class="metrics">{cards}</div><section class="panel"><h2>Analysis progress — {progress:.1f}%</h2><div class="progress" role="progressbar" aria-label="Analysis progress" aria-valuenow="{progress:.1f}" aria-valuemin="0" aria-valuemax="100"><span style="width:{progress:.3f}%"></span></div><p class="muted">Technical fit is provisional, not hiring probability or eligibility. Mandatory counts cover extracted requirements only. Missing scores are not zero.</p></section>
<section><div class="filters"><label>Search<input type="search" id="search" placeholder="Job, company, location"></label><label>Company<select id="company">{options(companies)}</select></label><label>Analysis status<select id="state">{options(counts.keys())}</select></label><label>Job type<select id="kind">{options(types)}</select></label><label>Provider<select id="provider">{options(prov)}</select></label><label>Minimum technical fit<select id="minimum"><option value="">Any / unscored</option><option value="0">Scored only</option><option value="50">50%</option><option value="70">70%</option><option value="80">80%</option><option value="90">90%</option></select></label><button id="reset" type="button">Reset</button></div><p id="visible" aria-live="polite">{len(jobs)} vacancies</p><div class="panel tablewrap"><table id="jobs"><thead><tr><th>Rank</th><th>Vacancy</th><th>Technical fit</th><th>Open mandatory</th><th>Analysis</th><th>Application status</th><th>Apply</th><th>Evidence</th></tr></thead><tbody>{''.join(body)}</tbody></table></div></section>
<footer>Read-only dashboard. Application statuses loaded from {esc(tracker_label)}. Edit and save the Excel Application Tracker, then regenerate this dashboard. Contains private candidate evidence; keep local and do not publish. No external scripts or analytics. Opening vacancy links visits external sites.</footer></main><script>{SCRIPT}</script></body></html>'''


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,default=INPUT)
    p.add_argument('--previous',type=Path,help='Excel workbook containing the latest saved application tracking')
    a=p.parse_args()
    try:
        rows=excel.read_results(a.input)
        REPORTS.mkdir(parents=True,exist_ok=True)
        reports=sorted((r for r in REPORTS.glob(excel.PREFIX+'*.xlsx') if not r.name.startswith('~$')),key=lambda r:r.stat().st_mtime,reverse=True)
        previous=a.previous or (reports[0] if reports else None)
        tracker=excel.prior_tracker(previous)
        out=REPORTS/'Job_Search_Dashboard.html'
        temp=out.with_suffix('.tmp.html')
        temp.write_text(generate(rows,a.input,tracker,previous.name if previous else 'no workbook'),encoding='utf-8')
        temp.replace(out)
        print('DASHBOARD SUMMARY')
        print('Total queued:',len(rows))
        for k,v in sorted(Counter(excel.job_status(r) for r in rows).items()): print(f'{k}: {v}')
        print('Tracker:',previous or 'No previous workbook')
        print('Dashboard:',out)
        print('No API requests sent. JSON, cache and Excel unchanged.')
    except (OSError,ValueError,TypeError) as e:
        p.exit(1,f'Dashboard generation failed: {e}\n')


if __name__=='__main__':
    main()
