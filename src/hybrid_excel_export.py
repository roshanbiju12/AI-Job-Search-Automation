"""Export the hybrid batch snapshot to a local Excel report. No API calls.
Run from the project: python src/hybrid_excel_export.py
Optional: --previous path/to/edited_report.xlsx to carry application notes forward.
"""
import argparse
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from openpyxl import Workbook, load_workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

BASE = Path(__file__).resolve().parent.parent
INPUT = BASE / 'data' / 'hybrid_batch_results.json'
REPORTS = BASE / 'reports'
PREFIX = 'Hybrid_Job_Report_'
STATUSES = ['Not applied', 'Interested', 'Preparing', 'Applied', 'Interview', 'Offer', 'Rejected', 'Withdrawn']
NAVY, TEAL, PALE, GRAY = '17324D', '087F8C', 'E8F4F5', '64748B'
TRACKER_HEADERS = ['Job ID','Company','Job title','Location','Application link','Queue status','Application status','Applied date','Follow-up date','Notes']


def text_value(v):
    if v is None:
        return None
    if isinstance(v, str):
        return ILLEGAL_CHARACTERS_RE.sub('', v)[:32767]
    return v


def put(ws, row, col, value):
    value = text_value(value)
    cell = ws.cell(row, col, value)
    # Treat external text as text, never as an Excel formula.
    if isinstance(value, str):
        cell.data_type = 's'
    return cell


def safe_url(value):
    if not isinstance(value, str):
        return None
    try:
        p = urlsplit(value)
        if p.scheme.lower() in {'https','http'} and p.hostname and not p.username and not p.password:
            return value
    except ValueError:
        pass
    return None


def add_link(cell, url):
    url = safe_url(url)
    if url:
        cell.hyperlink = url
        cell.font = Font(color='0563C1', underline='single', size=10)


def table(ws, headers, rows, widths, wrap_cols=(), links=(), height=32):
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = 'C2' if len(headers) > 2 else 'A2'
    for i, h in enumerate(headers, 1):
        c = put(ws, 1, i, h)
        c.fill = PatternFill('solid', fgColor=NAVY)
        c.font = Font(color='FFFFFF', bold=True, size=10)
        c.alignment = Alignment(vertical='center', wrap_text=True)
    ws.row_dimensions[1].height = 32
    for r, values in enumerate(rows, 2):
        for c, value in enumerate(values, 1):
            cell = put(ws, r, c, value)
            cell.font = Font(name='Calibri', size=10, color=NAVY)
            cell.alignment = Alignment(vertical='top', wrap_text=c in wrap_cols)
            if r % 2 == 0:
                cell.fill = PatternFill('solid', fgColor='F1F6FA')
            if c in links:
                add_link(cell, value)
        ws.row_dimensions[r].height = height
    for c, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(c)].width = width
    ws.auto_filter.ref = f'A1:{get_column_letter(len(headers))}{max(1,ws.max_row)}'


def read_results(path):
    rows = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(rows, list) or not rows or not all(isinstance(r,dict) for r in rows):
        raise ValueError('Expected a non-empty list of hybrid job results.')
    ids = [str(r.get('job_id') or '') for r in rows]
    if not all(ids) or len(set(ids)) != len(ids):
        raise ValueError('Missing or duplicate job IDs in result snapshot.')
    return rows


def analysed(r):
    score = r.get('technical_fit')
    return r.get('status') == 'analysed' and isinstance(score, (int,float)) and not isinstance(score,bool) and 0 <= score <= 100


def job_status(r):
    if analysed(r):
        return 'Analysed'
    return {'pending':'Pending AI analysis','missing description':'Missing description','failed':'AI analysis failed'}.get(r.get('status'),'Needs review')


def sort_key(r):
    score = r.get('technical_fit') if analysed(r) else -1
    opened = r.get('open_required')
    return (not analysed(r), -score, opened if isinstance(opened,int) else 999999, str(r.get('company') or ''), str(r.get('job_title') or ''))


def prior_tracker(path):
    if path is None:
        return {}
    wb = load_workbook(path, read_only=True, data_only=False)
    try:
        if 'Application Tracker' not in wb.sheetnames:
            raise ValueError('Previous workbook has no Application Tracker sheet.')
        sheet = wb['Application Tracker']
        rows = sheet.iter_rows(values_only=True)
        header = list(next(rows))
        if header[:len(TRACKER_HEADERS)] != TRACKER_HEADERS:
            raise ValueError('Previous tracker columns do not match this exporter.')
        result = {}
        for row in rows:
            if row and row[0]:
                values = list(row[:len(TRACKER_HEADERS)])
                values += [None] * (len(TRACKER_HEADERS)-len(values))
                result[str(row[0])] = values
        return result
    finally:
        wb.close()


def build_report(rows, previous, source):
    jobs = sorted(rows,key=sort_key)
    good = [r for r in jobs if analysed(r)]
    pending = [r for r in jobs if not analysed(r)]
    counts = Counter(job_status(r) for r in jobs)
    providers = Counter(str(r.get('provider') or 'Unknown') for r in good)
    wb = Workbook()
    dash = wb.active
    dash.title = 'Dashboard'
    dash.sheet_view.showGridLines = False
    dash.merge_cells('A1:D1')
    c=put(dash,1,1,'AI JOB SEARCH | HYBRID REPORT')
    c.font=Font(name='Calibri',size=20,bold=True,color='FFFFFF')
    c.fill=PatternFill('solid',fgColor=NAVY)
    dash.row_dimensions[1].height=38
    for n,line in enumerate([
        f'Generated locally: {datetime.now():%Y-%m-%d %H:%M:%S}',
        f'Source: {source.name} | modified {datetime.fromtimestamp(source.stat().st_mtime):%Y-%m-%d %H:%M:%S}',
        'Snapshot only. Run the hybrid matcher before exporting updated results.',
        'Technical fit is provisional, not eligibility or hiring probability.',
        'Open mandatory counts cover extracted requirements only; coverage may be incomplete.',
        'Edit application status and notes only in Application Tracker; save before regenerating.'
    ],3):
        dash.merge_cells(start_row=n,start_column=1,end_row=n,end_column=4)
        c=put(dash,n,1,line); c.font=Font(size=10,color=GRAY); c.alignment=Alignment(wrap_text=True,vertical='center')
        dash.row_dimensions[n].height=26
    metrics=[('Total queued',len(jobs)),('Analysed',len(good)),('Pending AI analysis',counts['Pending AI analysis']),('Missing description',counts['Missing description']),('AI analysis failed',counts['AI analysis failed']),('Needs review',counts['Needs review']),('Progress',len(good)/len(jobs)),('Mean technical fit',sum(r['technical_fit'] for r in good)/len(good)/100 if good else None),('Analysed with open mandatory',sum(isinstance(r.get('open_required'),int) and r['open_required']>0 for r in good)),('Gemini results',providers['Gemini']),('Ollama results',providers['Ollama'])]
    for i,(label,value) in enumerate(metrics,10):
        a=put(dash,i,1,label); b=put(dash,i,2,value)
        a.font=Font(bold=True,color=NAVY,size=11); b.font=Font(bold=True,color=TEAL,size=12)
        if i%2==0:
            for x in (a,b): x.fill=PatternFill('solid',fgColor=PALE)
        if label in {'Progress','Mean technical fit'}: b.number_format='0.0%'
        dash.row_dimensions[i].height=22
    for col,w in {'A':37,'B':18,'C':24,'D':30,'E':19,'F':19,'G':19,'H':19}.items(): dash.column_dimensions[col].width=w
    put(dash,23,1,'Processing status'); put(dash,23,2,'Vacancies')
    for i,label in enumerate(['Analysed','Pending AI analysis','Missing description','AI analysis failed','Needs review'],24):
        put(dash,i,1,label); put(dash,i,2,counts[label])
    chart=BarChart(); chart.type='bar'; chart.title='Processing status'; chart.y_axis.title=None; chart.x_axis.title='Vacancies'; chart.legend=None
    chart.add_data(Reference(dash,min_col=2,min_row=23,max_row=28),titles_from_data=True)
    chart.set_categories(Reference(dash,min_col=1,min_row=24,max_row=28)); chart.width=16; chart.height=9
    dash.add_chart(chart,'D10')

    ranked=wb.create_sheet('Ranked Jobs')
    headers=['Rank','Company','Job title','Location','Job type','Technical fit','Open extracted mandatory','Analysis status','AI provider','Model','Seconds','Requirements extracted','Matched','Partial','Not evidenced','Application link','Source','Job ID','Coverage note']
    rr=[]
    for i,r in enumerate(good,1):
        reqs=r.get('requirements') or []
        rc=Counter(x.get('status') for x in reqs if isinstance(x,dict))
        rr.append([i,r.get('company'),r.get('job_title'),r.get('location'),r.get('job_type'),r['technical_fit']/100,r.get('open_required'),job_status(r),r.get('provider'),r.get('model'),r.get('seconds'),len(reqs),rc['matched'],rc['partial'],rc['not_evidenced'],r.get('apply_link'),r.get('source'),r.get('job_id'),'Provisional; extracted requirements may be incomplete.'])
    table(ranked,headers,rr,[9,23,55,26,18,16,19,19,14,24,12,17,12,12,15,37,22,32,40],wrap_cols=(3,4,19),links=(16,),height=43)
    for row in range(2,ranked.max_row+1):
        ranked.cell(row,6).number_format='0.0%'; ranked.cell(row,11).number_format='0.00'
    if good:
        ranked.conditional_formatting.add(f'F2:F{ranked.max_row}',ColorScaleRule(start_type='num',start_value=0,start_color='FCE8E6',mid_type='num',mid_value=.5,mid_color='FFF4CC',end_type='num',end_value=1,end_color='D6EEE6'))

    requirements=wb.create_sheet('Job Requirements')
    details=[]
    for r in good:
        for q in r.get('requirements') or []:
            if not isinstance(q,dict): continue
            details.append([r.get('company'),r.get('job_title'),q.get('category'),q.get('importance'),q.get('status'),q.get('requirement_quote'),q.get('candidate_quote'),r.get('job_id'),r.get('provider')])
    table(requirements,['Company','Job title','Category','Importance','Evidence status','Employer requirement (quote)','Candidate evidence (quote)','Job ID','AI provider'],details,[23,47,19,15,20,68,64,32,15],wrap_cols=(2,6,7),height=65)
    for row in range(2,requirements.max_row+1):
        s=requirements.cell(row,5)
        s.fill=PatternFill('solid',fgColor={'matched':'D6EEE6','partial':'FFF4CC','not_evidenced':'FCE8E6'}.get(s.value,'F1F6FA'))

    todo=wb.create_sheet('Pending Jobs')
    table(todo,['Queue order','Company','Job title','Location','Job type','Analysis status','Application link','Source','Job ID'],[[i,r.get('company'),r.get('job_title'),r.get('location'),r.get('job_type'),job_status(r),r.get('apply_link'),r.get('source'),r.get('job_id')] for i,r in enumerate(rows,1) if not analysed(r)],[14,25,58,27,19,25,42,22,34],wrap_cols=(3,4),links=(7,),height=43)

    tracker=wb.create_sheet('Application Tracker')
    tr=[]; current=set()
    for r in jobs:
        jid=str(r['job_id']); current.add(jid)
        old=previous.get(jid,[None]*len(TRACKER_HEADERS))
        tr.append([jid,r.get('company'),r.get('job_title'),r.get('location'),r.get('apply_link'),'Current queue',old[6] or 'Not applied',old[7],old[8],old[9]])
    for jid,old in previous.items():
        if jid not in current:
            old=list(old); old[5]='Not in current queue'; tr.append(old)
    table(tracker,TRACKER_HEADERS,tr,[34,24,55,27,38,25,20,17,17,48],wrap_cols=(3,4,10),links=(5,),height=43)
    dv=DataValidation(type='list',formula1='"'+','.join(STATUSES)+'"',allow_blank=True)
    dv.showErrorMessage=True; dv.errorTitle='Choose a status'; dv.error='Select an application status from the list.'
    tracker.add_data_validation(dv); dv.add(f'G2:G{max(2,tracker.max_row)}')
    for row in range(2,tracker.max_row+1):
        for col in (8,9): tracker.cell(row,col).number_format='yyyy-mm-dd'
    return wb,counts,providers,len(details)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--previous',type=Path,help='Edited report to carry application tracking fields forward')
    p.add_argument('--input',type=Path,default=INPUT,help='Hybrid results JSON snapshot')
    args=p.parse_args()
    try:
        rows=read_results(args.input)
        REPORTS.mkdir(parents=True,exist_ok=True)
        prior=args.previous
        if prior is None:
            reports=sorted(REPORTS.glob(PREFIX+'*.xlsx'),key=lambda p:p.stat().st_mtime,reverse=True)
            prior=reports[0] if reports else None
        previous=prior_tracker(prior)
        wb,counts,providers,n=build_report(rows,previous,args.input)
        output=REPORTS/f'{PREFIX}{datetime.now():%Y-%m-%d_%H-%M-%S_%f}.xlsx'
        temp=output.with_suffix('.tmp.xlsx')
        try:
            wb.save(temp)
            temp.replace(output)
        finally:
            if temp.exists(): temp.unlink()
            wb.close()
    except (OSError,ValueError,TypeError,KeyError) as exc:
        raise SystemExit(f'Export failed: {exc}')
    print('='*60+'\nHYBRID EXCEL REPORT SUMMARY\n'+'='*60)
    print('Total queued:',len(rows))
    for key in ['Analysed','Pending AI analysis','Missing description','AI analysis failed','Needs review']:
        print(key+':',counts[key])
    print('Gemini results:',providers['Gemini'])
    print('Ollama results:',providers['Ollama'])
    print('Requirement rows:',n)
    print('Tracking data carried from:',prior or 'No previous report')
    print('Report saved:',output)
    print('No API requests sent. Matching JSON and cache unchanged.')
    print('='*60)

if __name__=='__main__':
    main()
