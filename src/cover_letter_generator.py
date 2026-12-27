"""Generate a local English cover letter draft beside an existing tailored CV.
Uses the same analysed-job ranks and reviewed evidence as tailored_cv_generator.
No API requests, no automatic submission, no overwrite of existing documents.
"""
import argparse
import re
from pathlib import Path
from datetime import datetime

from docx import Document
from docx.shared import Cm, Pt, RGBColor
import tailored_cv_generator as cv

# Use only exact reviewed facts. This is intentionally a draft, not polished AI prose.
def clean(value):
    return ' '.join(str(value or '').split())


def letter_content(job, facts):
    title, company = clean(job.get('job_title')), clean(job.get('company'))
    if not title or not company:
        raise ValueError('Job title or company missing.')
    target = cv.norm(title + ' ' + ' '.join(str(r.get('requirement_quote') or '') for r in job.get('requirements', []) if isinstance(r, dict)))
    tokens = set(target.split()) - cv.STOP
    concepts = [p for p in cv.CONCEPTS if re.search(p, target)]
    credits = {cv.norm(r['candidate_quote']) for r in job.get('requirements', []) if isinstance(r, dict) and r.get('status') in {'matched','partial'} and r.get('candidate_quote')}
    def relevance(f):
        n = cv.norm(f['text'])
        return (4 * (cv.norm(f['line']) in credits or n in credits)
                + 2 * sum(bool(re.search(p,n)) for p in concepts)
                + min(4,len((set(n.split())-cv.STOP)&tokens)))
    education = [f for f in facts if f['tag']=='EDUCATION'][:2]
    eligible = [f for f in facts if f['tag'] in {'EXPERIENCE','PROJECT','SKILL','SAFETY','ACADEMIC'} and relevance(f)>0]
    eligible.sort(key=lambda f:-relevance(f))
    selected = education + eligible[:4]
    if not selected:
        raise ValueError('No supported relevant evidence. Draft this letter manually.')
    paragraphs = [f'I am writing to apply for the position of {title} at {company}.',
                  '[Personalize this paragraph: explain why this employer and position interest you.]',
                  'My relevant qualifications and experience include:']
    paragraphs.extend('• ' + f['text'] for f in selected)
    paragraphs.append('I would welcome the opportunity to discuss how my background relates to the role. Thank you for considering my application.')
    return title, company, paragraphs, [f['line'] for f in selected]


def existing_folder(job_id,root):
    matches=[]
    for review in root.glob('*/Application_review.txt'):
        if not (review.parent/'Tailored_CV_DRAFT.docx').is_file(): continue
        lines=review.read_text(encoding='utf-8-sig').splitlines()
        if 'Job ID: '+job_id in lines:
            matches.append(review.parent)
    if not matches:
        raise ValueError('No existing CV folder for this job. Generate the tailored CV first.')
    return max(matches,key=lambda p:p.stat().st_mtime)


def build_letter(title,company,paragraphs):
    doc=Document()
    doc.core_properties.author=''
    doc.core_properties.title='Cover letter draft'
    sec=doc.sections[0]; sec.page_width=Cm(21); sec.page_height=Cm(29.7)
    sec.top_margin=Cm(2.2); sec.bottom_margin=Cm(2.2); sec.left_margin=Cm(2.3); sec.right_margin=Cm(2.3)
    style=doc.styles['Normal']; style.font.name='Calibri'; style.font.size=Pt(11)
    style.font.color.rgb=RGBColor.from_string('263442')
    style.paragraph_format.space_after=Pt(9); style.paragraph_format.line_spacing=1.12
    p=doc.add_paragraph(); r=p.add_run('[Full name]'); r.bold=True; r.font.size=Pt(19); r.font.color.rgb=RGBColor.from_string('17324D')
    doc.add_paragraph('[City, Country] | [Phone] | [Email]')
    doc.add_paragraph(company+'\n[Recruiter / company address, if required]\n[Date]')
    p=doc.add_paragraph(); p.paragraph_format.keep_with_next=True
    r=p.add_run('Application: '+title); r.bold=True; r.font.size=Pt(12)
    doc.add_paragraph('Dear Hiring Team,')
    for text in paragraphs: doc.add_paragraph(text.strip())
    doc.add_paragraph('Kind regards,\n[Full name]')
    return doc


def generate(job,facts,root):
    folder=existing_folder(job['job_id'],root)
    title,company,paragraphs,sources=letter_content(job,facts)
    letter=folder/'Cover_Letter_DRAFT.docx'; review=folder/'Cover_Letter_review.txt'
    if letter.exists() or review.exists():
        suffix=datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        letter=folder/f'Cover_Letter_DRAFT_{suffix}.docx'; review=folder/f'Cover_Letter_review_{suffix}.txt'
    build_letter(title,company,paragraphs).save(letter)
    lines=['PRIVATE REVIEW — DO NOT SUBMIT','',company+' | '+title,'Job ID: '+job['job_id'],
           'Application link: '+str(job.get('apply_link') or ''),'',
           'Complete contact details, date, and recipient placeholders. Review the motivation and all wording.',
           'English draft; translate and review if the employer requires German.',
           'Confirm current job availability, eligibility and all requirements against the original posting.',
           'No score is included in the letter. Missing requirements are not asserted as skills.',
           'Existing job analyses can omit requirements. Evidence-based templates are not a complete CV.',
           '', 'EVIDENCE USED:']+['- '+s for s in sources]+['','OPEN EXTRACTED REQUIREMENTS:']
    lines += [f"- {r.get('importance','Unknown')} | {r.get('status','Unknown')} | {r.get('requirement_quote','')}" for r in job.get('requirements',[]) if isinstance(r,dict) and r.get('status')!='matched']
    review.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return letter,review,len(sources)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    group=p.add_mutually_exclusive_group(); group.add_argument('--rank',type=int); group.add_argument('--job-id')
    a=p.parse_args()
    try:
        jobs=cv.read_jobs(cv.RESULTS)
        print('COVER LETTER GENERATOR — local draft')
        if not jobs: raise ValueError('No analysed hybrid jobs.')
        if a.rank is None and a.job_id is None:
            for i,j in enumerate(jobs,1): print(f"{i}. {j.get('company')} | {j.get('job_title')} | {j['technical_fit']}%")
            print('Choose --rank N or --job-id ID. No files written.'); return
        if a.rank is not None:
            if not 1<=a.rank<=len(jobs): raise ValueError('Rank outside analysed job list.')
            job=jobs[a.rank-1]
        else:
            job=next((j for j in jobs if j['job_id']==a.job_id),None)
            if job is None: raise ValueError('Job ID not found in analysed jobs.')
        facts=cv.read_evidence(cv.EVIDENCE)
        letter,review,count=generate(job,facts,cv.OUTPUT)
        print('\nCOVER LETTER SUMMARY')
        print('Company:',job.get('company'))
        print('Job:',job.get('job_title'))
        print('Evidence statements used:',count)
        print('Cover letter draft:',letter)
        print('Private review:',review)
        print('API requests: 0. Existing CV and matching data unchanged.')
        print('Review and complete placeholders before submitting.')
    except (OSError,ValueError,TypeError) as exc:
        raise SystemExit(str(exc)) from exc

if __name__=='__main__': main()
