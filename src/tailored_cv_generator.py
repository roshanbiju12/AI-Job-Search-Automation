"""Create a local, editable CV draft from reviewed evidence and hybrid results.
Default lists analysed jobs. --rank N or --job-id ID creates a draft and review.
No API requests, no changes to CV.pdf, matching data, cache or evidence.
"""
import argparse
import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.shared import Cm, Pt, RGBColor

BASE = Path(__file__).resolve().parent.parent
RESULTS = BASE / 'data' / 'hybrid_batch_results.json'
EVIDENCE = BASE / 'profile' / 'verified_ai_evidence.txt'
OUTPUT = BASE / 'applications'
TAGS = {'EDUCATION','ACADEMIC','EXPERIENCE','PROJECT','SKILL','SAFETY','LANGUAGE','ELIGIBILITY','DOCUMENT'}
FACT = re.compile(r'^\[([A-Z]+)\]\s+(.+)$')
CONCEPTS = (
    r'batter\w*|\bbess\b|energiespeicher\w*|energy storage|\bsoh\b|state of health|charging|lade\w*|degradation',
    r'\blab\w*|test\w*|pruf\w*|werkstoff\w*|material\w*|corrosion|korrosion|characteriz\w*|charakteris\w*',
    r'\bcad\b|autocad|catia|revit|konstruktion|mechanical design',
    r'excel|office|spreadsheet',
    r'python|pandas|numpy|scikit.learn|matplotlib|machine learning|datenanalyse|data analysis|regression|modelling|modeling|modellierung',
    r'hydrogen|wasserstoff|electrolys\w*|elektrolys\w*|fuel cell|brennstoffzell\w*',
    r'recycl\w*|polymer\w*|biopolymer\w*|kreislauf\w*',
    r'photovolta\w*|renewable|erneuerbar\w*|solar|clean energy|energietechnik',
    r'combustion|verbrennung|internal combustion|emission\w*|thermal|thermisch\w*|heat pump|warmepump\w*',
    r'safety|sicherheit\w*|gefahrstoff\w*|hazardous',
)
STOP = set('the and for with from using into through during of in at to a an is as on or your you ein eine einer und oder mit von fur der die das den dem des im zu bei auf bist du sie experience practical completed used project knowledge coursework engineering'.split())


def norm(value):
    t = unicodedata.normalize('NFKD', str(value or '').casefold())
    return ' '.join(re.sub(r'[^a-z0-9]+',' ',''.join(c for c in t if not unicodedata.combining(c))).split())


def read_evidence(path):
    facts = []
    section = ''
    seen = set()
    for i, raw in enumerate(path.read_text(encoding='utf-8-sig').splitlines(),1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith('#'):
            if re.match(r'^#\s*\d+[.)]\s+',line):
                section = re.sub(r'^#\s*\d+[.)]\s+','',line)
            continue
        m = FACT.fullmatch(line)
        if not m or m[1] not in TAGS or m[2].strip() in {'...', '…'}:
            raise ValueError(f'Invalid evidence line {i}.')
        key = (m[1],norm(m[2]))
        if key not in seen:
            seen.add(key)
            facts.append({'tag':m[1],'text':m[2].strip(),'line':line,'section':section})
    if not facts:
        raise ValueError('Evidence file is empty.')
    return facts


def read_jobs(path):
    rows = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(rows,list) or not all(isinstance(r,dict) for r in rows):
        raise ValueError('Invalid hybrid result snapshot.')
    ids = [r.get('job_id') for r in rows]
    if not all(isinstance(i,str) and i for i in ids) or len(set(ids)) != len(ids):
        raise ValueError('Missing or duplicate job IDs.')
    good = [r for r in rows if r.get('status')=='analysed' and isinstance(r.get('technical_fit'),(int,float)) and not isinstance(r.get('technical_fit'),bool) and 0<=r['technical_fit']<=100]
    return sorted(good,key=lambda r:(-r['technical_fit'],r['open_required'] if isinstance(r.get('open_required'),int) else 999999,str(r.get('company') or ''),str(r.get('job_title') or '')))


def select(facts, job):
    requirements = [r for r in job.get('requirements',[]) if isinstance(r,dict)]
    lookup = {norm(f['line']):f for f in facts}
    lookup.update({norm(f['text']):f for f in facts})
    credits = {}
    stale = []
    for r in requirements:
        if r.get('status') not in {'matched','partial'} or not r.get('candidate_quote'):
            continue
        f = lookup.get(norm(r['candidate_quote']))
        if f is None:
            stale.append(r.get('requirement_quote',''))
            continue
        points = (8 if r.get('importance')=='required' else 5) * (1 if r['status']=='matched' else .5)
        credits[f['line']] = max(credits.get(f['line'],0),points)
    target = norm(' '.join([str(job.get('job_title') or '')]+[str(r.get('requirement_quote') or '') for r in requirements]))
    target_tokens = set(target.split())-STOP
    target_concepts = [p for p in CONCEPTS if re.search(p,target)]
    def relevance(f):
        t=norm(f['text'])
        overlap=len((set(t.split())-STOP)&target_tokens)
        return credits.get(f['line'],0)+2*sum(bool(re.search(p,t)) for p in target_concepts)+min(overlap,4)*.5
    def top(tags,n=None):
        subset=[f for f in facts if f['tag'] in tags]
        if n is None:
            return subset
        return sorted(subset,key=lambda f:-relevance(f))[:n]
    # Keep education and all recorded employment. Only reorder/select optional content.
    sections=[('Education',top({'EDUCATION'})),('Professional experience',top({'EXPERIENCE','SAFETY'})),
              ('Selected projects',top({'PROJECT'},5)),('Technical skills',top({'SKILL'},7)),
              ('Relevant coursework',top({'ACADEMIC'},5)),('Languages',top({'LANGUAGE'}))]
    return sections, stale


def build_cv(sections):
    doc=Document()
    doc.core_properties.author=''
    doc.core_properties.title='Tailored CV draft'
    page=doc.sections[0]
    page.page_width=Cm(21); page.page_height=Cm(29.7)
    page.top_margin=Cm(1.65); page.bottom_margin=Cm(1.65)
    page.left_margin=Cm(1.9); page.right_margin=Cm(1.9)
    for sty in ('Normal','List Bullet'):
        style=doc.styles[sty]; style.font.name='Calibri'; style.font.size=Pt(10.5)
        style.font.color.rgb=RGBColor.from_string('263442')
        style.paragraph_format.space_after=Pt(3)
        style.paragraph_format.line_spacing=1.05
    h=doc.styles['Heading 1']; h.font.name='Calibri'; h.font.size=Pt(13)
    h.font.color.rgb=RGBColor.from_string('17324D')
    h.paragraph_format.space_before=Pt(9); h.paragraph_format.space_after=Pt(3)
    p=doc.add_paragraph(); r=p.add_run('[Full name]'); r.bold=True; r.font.size=Pt(22); r.font.color.rgb=RGBColor.from_string('17324D')
    doc.add_paragraph('[City, Country] | [Phone] | [Email] | [Optional professional link]')
    p=doc.add_paragraph('CV DRAFT — complete placeholders and review before submission'); p.runs[0].italic=True
    for heading,facts in sections:
        if not facts:
            continue
        doc.add_heading(heading,level=1)
        previous=None
        for f in facts:
            if heading=='Professional experience' and f['section']!=previous and f['section']:
                group=f['section']; p=doc.add_paragraph(); p.paragraph_format.keep_with_next=True
                p.add_run(group+' | [Confirm role and dates]').bold=True
                previous=group
            doc.add_paragraph(f['text'],style='List Bullet')
    return doc


def generate(job,facts,root):
    sections,stale=select(facts,job)
    slug=re.sub(r'[^a-zA-Z0-9]+','_',str(job.get('company') or 'company')).strip('_')[:40] or 'company'
    folder=root/(slug+'_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
    folder.mkdir(parents=True,exist_ok=False)
    cv=folder/'Tailored_CV_DRAFT.docx'
    build_cv(sections).save(cv)
    lines=['PRIVATE REVIEW — DO NOT SUBMIT','',str(job.get('company',''))+' | '+str(job.get('job_title','')),
           'Job ID: '+job['job_id'],'Application link: '+str(job.get('apply_link') or ''),
           'Provisional technical fit: '+str(job.get('technical_fit'))+'%',
           'Outstanding extracted mandatory requirements: '+str(job.get('open_required','Unknown')),
           '', 'Complete name, contact details, exact degree/employer dates, institutions and role titles from your original CV.',
           'Restore any relevant omitted work history; this is an evidence-based draft, not a complete reconstruction of CV.pdf.',
           'Review all facts, ordering and employer requirements. Language is English by default; adapt if the vacancy requires German.',
           'Do not claim unverified software proficiency, documents or work authorization. Never submit automatically.',
           'AI requirement coverage is not guaranteed. Verify against original posting.', '', 'EXTRACTED OPEN REQUIREMENTS:']
    for r in job.get('requirements',[]):
        if isinstance(r,dict) and r.get('status')!='matched':
            lines.append(f"- {r.get('importance','Unknown')} | {r.get('status','Unknown')} | {r.get('requirement_quote','')}")
    lines+=['','Evidence references not found exactly in current profile (not credited):']+['- '+str(s) for s in stale]
    lines+=['','Other verified evidence (not automatically included in CV):']+['- '+f['line'] for f in facts if f['tag'] in {'ELIGIBILITY','DOCUMENT'}]
    lines+=['','SELECTED EVIDENCE:']
    for heading,rows in sections:
        lines.append(heading)
        lines.extend('- '+f['line'] for f in rows)
    review=folder/'Application_review.txt'; review.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return cv,review


def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(); g.add_argument('--rank',type=int); g.add_argument('--job-id')
    args=p.parse_args()
    try:
        jobs=read_jobs(RESULTS)
        if not jobs:
            raise ValueError('No analysed hybrid jobs. Run a hybrid batch first.')
        print('TAILORED CV GENERATOR — local draft')
        print('Analysed vacancies:',len(jobs))
        if args.rank is None and args.job_id is None:
            for i,j in enumerate(jobs,1):
                print(f"{i}. {j.get('company')} | {j.get('job_title')} | {j['technical_fit']}% | open mandatory: {j.get('open_required','Unknown')}")
            print('Choose a vacancy with --rank N or --job-id ID. No files written or API requests sent.')
            return
        if args.rank is not None:
            if not 1<=args.rank<=len(jobs):
                raise ValueError('Rank outside analysed job list.')
            job=jobs[args.rank-1]
        else:
            job=next((j for j in jobs if j['job_id']==args.job_id),None)
            if job is None: raise ValueError('Job ID not found in analysed jobs.')
        facts=read_evidence(EVIDENCE)
        cv,review=generate(job,facts,OUTPUT)
        print('\nTAILORED CV SUMMARY')
        print('Company:',job.get('company'))
        print('Job:',job.get('job_title'))
        print('Reviewed evidence statements:',len(facts))
        print('CV draft:',cv)
        print('Private review:',review)
        print('API requests: 0. Original CV and matching data unchanged.')
        print('Complete placeholders and review before submitting.')
    except (OSError,ValueError,TypeError) as exc:
        raise SystemExit(str(exc)) from exc


if __name__=='__main__':
    main()
