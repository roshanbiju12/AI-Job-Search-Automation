"""Two-job validation with reviewed evidence, not the production matcher.
Default: create/edit evidence locally, then preview. --run sends the approved
preview to Gemini; --local-only uses Ollama. Reuses the pilot quota ledger.
"""
import argparse
import json
import os
import re
import time
from pathlib import Path

import benchmark_gemini as bench
import hybrid_matcher_pilot as pilot

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / 'data'
EVIDENCE_PATH = BASE / 'profile' / 'verified_ai_evidence.txt'
PREVIEW = DATA / 'verified_profile_preview.txt'
RESULTS = DATA / 'verified_profile_results.json'
TEMPLATE = '''# Private candidate evidence: enter ONLY facts you can verify.
# Uncomment and replace placeholders. Never include contact details, IDs or secrets.
# One fact per line; comments are not sent to AI providers.
# [EDUCATION] Completed degree: ...
# [ACADEMIC] Coursework: ...
# [EXPERIENCE] Actual internship or employment tasks: ...
# [PROJECT] Actual project and methods used: ...
# [SKILL] Software and demonstrated proficiency: ...
# [SAFETY] Actual safety training or practices: ...
# [LANGUAGE] Verified language level: ...
# [ELIGIBILITY] Confirmed enrolment or work eligibility: ...
# [DOCUMENT] Available documentation: ...
'''
TAGS = {'EDUCATION','ACADEMIC','EXPERIENCE','PROJECT','SKILL','SAFETY','LANGUAGE','ELIGIBILITY','DOCUMENT'}
FACT = re.compile(r'^\[([A-Z]+)\]\s+(.+)$')
DOC = r'immatrikulationsbescheinigung|notenspiegel|zeugnis|transcript|enrol(?:l)?ment certificate|certificate of enrol(?:l)?ment|aufenthaltstitel|arbeitsgenehmigung|work permit|residence permit'
LANG = r'deutschkenntnisse|englischkenntnisse|german (?:language|skills|proficiency)|english (?:language|skills|proficiency)'
SAFETY = r'gefahrstoff|sicherheitsstandard|laboratory safety|lab safety|hazardous (?:materials|substances)|chemical safety'
PRACTICAL = r'praktische[nr]? erfahrung|praxiserfahrung|hands.on experience|practical experience|professional experience|berufserfahrung'
STUDY = r'eingeschrieben|du studierst|sie studieren|currently (?:enrolled|studying|pursuing)|must be enrolled'


def load_evidence():
    lines = []
    for number, line in enumerate(EVIDENCE_PATH.read_text(encoding='utf-8-sig').splitlines(), 1):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        m = FACT.fullmatch(line)
        if not m or m.group(1) not in TAGS or m.group(2).strip() in {'...', '…'} or m.group(2).endswith('...'):
            raise ValueError(f'Check evidence line {number}: use a valid [TAG] and a real fact.')
        # Catch obvious contact details; human review is still required.
        if re.search(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|https?://|(?<!\w)\+\d[\d ()/.-]{7,}\d', line):
            raise ValueError(f'Possible personal contact detail or URL on evidence line {number}.')
        if line not in lines:
            lines.append(line)
    if not lines:
        raise ValueError('No reviewed evidence entered.')
    return lines


def prompt_for(job, desc):
    text = bench.make_prompt(job, desc).replace('generalized test candidate profile','candidate profile reviewed by the user',1)
    return text + '''\n\nEXTRA RULES:
Quote complete requirement clauses verbatim, including desirable/mandatory qualifiers. Extract all explicit candidate requirements, including missing ones, language and documents. Do not invent requirements. Keep required and preferred distinct. When clauses contain distinct conditions, quote separate verbatim segments. Current enrolment and relevant degree field are distinct from having an enrolment certificate. Use education for degree field, eligibility for enrolment/status/work authorization, and eligibility for documentary requests. Use technical for lab safety. For alternatives linked by OR, demonstrated evidence of one alternative may be sufficient. For combined mandatory conditions, use partial if only some are supported. Academic evidence supports knowledge, not hands-on experience. An actual project can demonstrate skills used in that project, not professional experience. Use direct evidence for each match; cite the entire exact tagged evidence line. Never infer proficiency from nationality or residence, or documents from enrolment. No external tools. Return the JSON format specified above only.''' 


def score(raw, desc):
    result = bench.evaluate(raw, desc)
    weights = {'required': 2, 'preferred': 1}
    factors = {'matched': 1, 'partial': 0.5, 'not_evidenced': 0}
    adjustments = []
    for row in result['requirements']:
        q = bench.norm(row['requirement_quote'])
        e = bench.norm(row['candidate_quote'])
        tag_match = FACT.fullmatch(row['candidate_quote'])
        tag = tag_match.group(1) if tag_match else ''
        old = row.copy()
        reason = []
        is_doc = bool(re.search(DOC, q))
        is_study = bool(re.search(STUDY, q))
        if is_doc:
            row['category'] = 'eligibility'
        elif re.search(LANG, q):
            row['category'] = 'language'
        elif re.search(SAFETY, q):
            row['category'] = 'technical'
        elif re.search(PRACTICAL, q):
            row['category'] = 'experience'
        elif is_study and 'eingeschrieben' in q:
            row['category'] = 'eligibility'
        if row['status'] != 'not_evidenced':
            if is_doc and tag not in {'DOCUMENT','ELIGIBILITY'}:
                reason.append('Documents need direct documentary or eligibility evidence.')
            elif row['category'] == 'language' and tag != 'LANGUAGE':
                reason.append('Language proficiency needs explicit language evidence.')
            elif row['category'] == 'eligibility' and tag not in {'DOCUMENT','ELIGIBILITY','EDUCATION'}:
                reason.append('Eligibility needs explicit relevant evidence.')
            elif row['category'] == 'eligibility' and not is_study and tag == 'EDUCATION':
                reason.append('Education alone does not demonstrate other eligibility conditions.')
            elif re.search(SAFETY, q) and not (tag == 'SAFETY' or (tag in {'EXPERIENCE','PROJECT','SKILL'} and re.search(r'safety|hazard|gefahrstoff|sicherheit',e))):
                reason.append('Generic lab work does not establish safety skills.')
            elif re.search(PRACTICAL,q) and tag not in {'EXPERIENCE','PROJECT','SKILL','SAFETY'}:
                reason.append('Academic study alone does not establish hands-on experience.')
            if reason:
                row['status'] = 'not_evidenced'
                row['candidate_quote'] = ''
            elif is_study and row['status'] == 'matched' and not re.search(r'currently enrolled|currently studying|currently pursuing|current enrol|eingeschrieben|immatrikuliert',e):
                row['status'] = 'partial'
                reason.append('Evidence does not explicitly establish current enrolment.')
        if row != old:
            adjustments.append({'requirement':row['requirement_quote'], 'before':old['status'], 'after':row['status'], 'reasons':reason or ['Category corrected.']})
    rows = result['requirements']
    technical = [r for r in rows if r['category'] in {'technical','education','experience'}]
    eligibility = [r for r in rows if r['category'] in {'eligibility','language'} and not re.search(DOC,bench.norm(r['requirement_quote']))]
    documents = [r for r in rows if r['category'] == 'eligibility' and re.search(DOC,bench.norm(r['requirement_quote']))]
    # Permits are included in documentary review, and flagged separately if open.
    open_required = [r for r in rows if r['importance']=='required' and r['status']!='matched']
    den = sum(weights[r['importance']] for r in technical)
    points = sum(weights[r['importance']]*factors[r['status']] for r in technical)
    result.pop('score',None)
    result.update(technical_fit=round(100*points/den,1) if den else None,
                  technical_points=points,technical_weight=den,scored_requirements=len(technical),
                  eligibility_review=eligibility,document_review=documents,
                  other_review=[r for r in rows if r['category'] in {'soft_skill','other'}],
                  open_required=len(open_required),open_required_details=open_required,
                  guardrail_adjustments=adjustments,status='analysed' if den else 'no scorable requirements')
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group()
    g.add_argument('--run',action='store_true',help='Send approved preview to Gemini, with local fallback')
    g.add_argument('--local-only',action='store_true',help='Use local Ollama only')
    args = p.parse_args()
    DATA.mkdir(parents=True,exist_ok=True)
    EVIDENCE_PATH.parent.mkdir(parents=True,exist_ok=True)
    if not EVIDENCE_PATH.exists():
        EVIDENCE_PATH.write_text(TEMPLATE,encoding='utf-8')
        print('Starter evidence saved:',EVIDENCE_PATH)
        print('Review and correct every fact, then run again without flags. No AI requests sent.')
        return
    bench.EVIDENCE = load_evidence()
    cases = [(j,bench.clean_description(j['description'])) for j in bench.load_jobs()]
    cases = [(j,d,prompt_for(j,d)) for j,d in cases]
    preview = '\n\n'.join('JOB ID: '+str(j.get('job_id'))+'\n'+text for j,d,text in cases)
    if not (args.run or args.local_only):
        PREVIEW.write_text(preview,encoding='utf-8')
        print('Reviewed evidence lines:',len(bench.EVIDENCE))
        print('Preview saved:',PREVIEW)
        print('Review exact inputs before --run. No AI requests sent.')
        return
    if args.run and (not PREVIEW.exists() or PREVIEW.read_text(encoding='utf-8')!=preview):
        raise SystemExit('Preview missing or changed. Run without flags and review first.')
    cloud = args.run
    reason = 'local-only mode' if args.local_only else ''
    client = None
    if cloud:
        from dotenv import load_dotenv
        from google import genai
        load_dotenv(BASE/'.env')
        key = os.getenv('GEMINI_API_KEY')
        try:
            if not key:
                raise ValueError('Missing key')
            client = genai.Client(api_key=key,vertexai=False)
        except Exception as exc:
            cloud, reason = False, type(exc).__name__
    results = []
    try:
        for job,desc,prompt in cases:
            print('\nJOB:',job.get('job_title'),flush=True)
            result = None
            attempts = []
            if cloud:
                try:
                    if not pilot.reserve_cloud_attempt():
                        cloud, reason = False, 'shared pilot budget exhausted'
                except (OSError,ValueError):
                    cloud, reason = False, 'invalid or unavailable quota ledger'
            if cloud:
                start=time.monotonic()
                try:
                    result = score(client.models.generate_content(model=bench.MODEL,contents=prompt).text,desc)
                    if result['technical_fit'] is None:
                        raise ValueError('No scorable requirements')
                    result.update(provider='Gemini',model=bench.MODEL,seconds=round(time.monotonic()-start,2))
                    attempts.append({'provider':'Gemini','status':'success'})
                except Exception as exc:
                    result=None
                    cloud,reason=False,f'{type(exc).__name__}; code={getattr(exc,"code",None)}'
                    attempts.append({'provider':'Gemini','status':'failed','reason':reason})
            if result is None:
                print('LOCAL FALLBACK:',reason,flush=True)
                start=time.monotonic()
                try:
                    result=score(bench.run_local(prompt),desc)
                except Exception as exc:
                    result={'technical_fit':None,'status':'failed','error_type':type(exc).__name__}
                result.update(provider='Ollama',model=bench.LOCAL_MODEL,seconds=round(time.monotonic()-start,2))
                attempts.append({'provider':'Ollama','status':result['status']})
            result.update(job_id=job.get('job_id'),job_title=job.get('job_title'),attempts=attempts,
                          score_is_provisional=True,profile_type='user-reviewed evidence')
            results.append(result)
            pilot.atomic_json(RESULTS,results)
            print('Provider:',result['provider'],'| Technical fit:',result['technical_fit'],'| Seconds:',result['seconds'])
            for row in result.get('requirements',[]):
                print(f"  {row['category']} | {row['importance']} | {row['status']} | {row['requirement_quote']}")
                if row['candidate_quote']:
                    print('    Evidence:',row['candidate_quote'])
    finally:
        if client is not None:
            client.close()
    print('\n'+'='*60+'\nVERIFIED PROFILE MATCHING SUMMARY\n'+'='*60)
    for r in results:
        print(r['job_title'],'|',r['provider'],'| fit:',r['technical_fit'],'| points:',r.get('technical_points'),'/',r.get('technical_weight'),'| open mandatory:',r.get('open_required'))
    print('Saved:',RESULTS)
    print('Scores provisional; existing production results and cache unchanged.')


if __name__=='__main__':
    main()
