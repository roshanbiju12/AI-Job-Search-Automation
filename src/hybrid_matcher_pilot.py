"""Hybrid matcher pilot. Preview first; --run permits cloud calls.
Uses the existing benchmark_gemini.py and its generalized candidate evidence.
Does not read the CV, update the main matching database, or write its cache.
"""
import argparse
import json
import os
import re
import time
from pathlib import Path

import benchmark_gemini as bench

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / 'data'
PREVIEW = DATA / 'hybrid_pilot_preview.txt'
RESULTS = DATA / 'hybrid_pilot_results.json'
LEDGER = DATA / 'hybrid_pilot_usage.json'
MODEL = bench.MODEL
LOCAL_MODEL = bench.LOCAL_MODEL
PILOT_BUDGET = 14  # Local pilot attempts in a rolling 24 hours, not Google account usage.
SPACING = 15.0


def atomic_json(path, value):
    temp = path.with_suffix('.json.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(temp, path)


def make_prompt(job, desc):
    return bench.make_prompt(job, desc) + (
        '\n\nADDITIONAL SCORING RULES (instructions, not vacancy text):\n'
        'Quote the complete requirement clause, including qualifiers such as ideally, '
        'preferred, or mandatory. Do not remove qualifiers. Extract all explicit requirements, '
        'including missing ones, documents and language requirements. Do not invent requirements.\n'
        'Academic coursework is not evidence of hands-on or professional experience. '
        'A completed bachelor degree does not establish current university enrollment. '
        'Related study may support partial relevance but not a specific practical skill. '
        'A generic laboratory internship does not establish named analytical methods, '
        'hazardous-substance handling, or safety certifications.\n'
        'Use technical for laboratory safety, analytical methods, software and technical skills; '
        'experience for practical experience; eligibility for documentary enrollment proof, '
        'work permits and residence documents; language for proficiency; soft_skill for behavior. '
        'Separate a compound requirement when its clauses have distinct evidence. '
        'For alternatives joined by OR, matching a demonstrated alternative can be sufficient; '
        'do not assume that unrelated experience satisfies a specified alternative. '
        'Prefer partial or not_evidenced rather than overstating an inference. '
        'Return the same JSON format only.'
    )


def adjust_and_score(raw, desc):
    # Existing validator confirms quotes against the vacancy and candidate evidence.
    checked = bench.evaluate(raw, desc)
    rows = checked['requirements']
    adjustments = []
    for r in rows:
        q = bench.norm(r['requirement_quote'])
        e = bench.norm(r['candidate_quote'])
        old_category = r['category']
        old_status = r['status']
        reasons = []
        if re.search(r'immatrikulationsbescheinigung|notenspiegel|aufenthaltstitel|arbeitsgenehmigung|work permit|residence permit|enrol(?:l)?ment certificate|transcript', q):
            r['category'] = 'eligibility'
        elif re.search(r'deutschkenntnisse|englischkenntnisse|german (?:language|skills|proficiency)|english (?:language|skills|proficiency)', q):
            r['category'] = 'language'
        elif re.search(r'gefahrstoff|sicherheitsstandard|laboratory safety|lab safety|hazardous (?:materials|substances)|chemical safety', q):
            r['category'] = 'technical'
            if r['status'] != 'not_evidenced' and not re.search(r'safety|hazard|gefahrstoff|sicherheit', e):
                r['status'] = 'not_evidenced'
                reasons.append('General evidence does not establish the specified laboratory safety skill.')
        practical = bool(re.search(r'praktische erfahrung|praktischer erfahrung|praxiserfahrung|hands.on experience|practical experience|professional experience|berufserfahrung', q))
        if practical:
            r['category'] = 'experience'
            if r['status'] != 'not_evidenced' and re.search(r'coursework|degree|master studies', e) and not re.search(r'internship|hands.on|practical experience|professional experience|project using', e):
                r['status'] = 'not_evidenced'
                reasons.append('Coursework or a degree does not demonstrate practical experience.')
        studying = bool(re.search(r'eingeschrieben|du studierst|sie studieren|currently (?:enrolled|studying|pursuing)|must be enrolled', q))
        if studying and r['status'] == 'matched' and 'bachelor degree' in e:
            r['status'] = 'partial'
            reasons.append('Completed degree alone does not establish current enrollment or current field of study.')
        if r['category'] in {'language', 'eligibility'} and r['status'] != 'not_evidenced':
            # The generalized pilot profile contains no verified proficiency or documents.
            r['status'] = 'not_evidenced'
            reasons.append('Language or eligibility evidence is not verified in the pilot profile.')
        if r['status'] == 'not_evidenced':
            r['candidate_quote'] = ''
        if old_category != r['category']:
            reasons.append(f"Category corrected: {old_category} -> {r['category']}.")
        if reasons:
            adjustments.append({'requirement': r['requirement_quote'], 'before': old_status,
                                'after': r['status'], 'reasons': reasons})
    scored = [r for r in rows if r['category'] in {'technical', 'education', 'experience'}]
    weights = {'required': 2, 'preferred': 1}
    factors = {'matched': 1, 'partial': 0.5, 'not_evidenced': 0}
    den = sum(weights[r['importance']] for r in scored)
    points = sum(weights[r['importance']] * factors[r['status']] for r in scored)
    open_required = [r for r in rows if r['importance'] == 'required' and r['status'] != 'matched']
    manual = [r for r in rows if r['category'] not in {'technical', 'education', 'experience'}]
    checked.update(technical_fit=round(100*points/den,1) if den else None,
                   technical_points=points, technical_weight=den,
                   scored_requirements=len(scored), open_required=len(open_required),
                   open_required_details=open_required, manual_review_details=manual,
                   guardrail_adjustments=adjustments,
                   status='analysed' if den else 'no scorable requirements')
    checked.pop('score', None)  # Avoid confusing the old score with our new technical fit.
    return checked


def usage():
    if not LEDGER.exists():
        return []
    rows = json.loads(LEDGER.read_text(encoding='utf-8'))
    if not isinstance(rows, list) or not all(isinstance(t, (int, float)) for t in rows):
        raise ValueError('Invalid pilot usage ledger; no cloud requests allowed.')
    return sorted(t for t in rows if t > time.time() - 86400)


def reserve_cloud_attempt():
    rows = usage()
    if len(rows) >= PILOT_BUDGET:
        return False
    if rows:
        delay = SPACING - (time.time() - rows[-1])
        if delay > 0:
            time.sleep(delay)
    rows.append(time.time())
    atomic_json(LEDGER, rows)  # Record attempts, including failed requests.
    return True


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run', action='store_true', help='Approve previewed inputs for cloud inference')
    p.add_argument('--local-only', action='store_true', help='Test fallback without cloud requests')
    a = p.parse_args()
    if a.run and a.local_only:
        p.error('Choose --run or --local-only, not both.')
    DATA.mkdir(parents=True, exist_ok=True)
    cases = [(j, bench.clean_description(j['description'])) for j in bench.load_jobs()]
    cases = [(j, d, make_prompt(j, d)) for j,d in cases]
    preview_text = '\n\n'.join('JOB ID: '+str(j.get('job_id'))+'\n'+prompt for j,d,prompt in cases)
    print('HYBRID AI MATCHER PILOT')
    if not (a.run or a.local_only):
        PREVIEW.write_text(preview_text, encoding='utf-8')
        print('Preview saved:', PREVIEW)
        print('No API requests sent. Review the exact inputs before --run.')
        return
    if a.run and (not PREVIEW.exists() or PREVIEW.read_text(encoding='utf-8') != preview_text):
        raise SystemExit('Preview missing or inputs changed. Run without flags and review first.')
    client = None
    cloud_available = a.run
    cloud_reason = 'local-only mode' if a.local_only else ''
    if a.run:
        from dotenv import load_dotenv
        from google import genai
        load_dotenv(BASE / '.env')
        key = os.getenv('GEMINI_API_KEY')
        if not key:
            cloud_available, cloud_reason = False, 'API key missing'
        else:
            try:
                client = genai.Client(api_key=key, vertexai=False)
            except Exception as exc:
                cloud_available, cloud_reason = False, type(exc).__name__
    results = []
    try:
        for job, desc, prompt in cases:
            title = job.get('job_title', '')
            print('\nJOB:', title, flush=True)
            result = None
            attempts = []
            if cloud_available:
                try:
                    if not reserve_cloud_attempt():
                        cloud_available, cloud_reason = False, 'local pilot budget exhausted'
                except (OSError, ValueError) as exc:
                    cloud_available, cloud_reason = False, 'usage ledger unavailable or invalid'
            if cloud_available:
                start = time.monotonic()
                try:
                    response = client.models.generate_content(model=MODEL, contents=prompt)
                    candidate = adjust_and_score(response.text, desc)
                    if candidate['technical_fit'] is None:
                        raise ValueError('No scorable requirements')
                    result = candidate
                    result['provider'] = 'Gemini'
                    result['model'] = MODEL
                    result['seconds'] = round(time.monotonic()-start,2)
                    attempts.append({'provider': 'Gemini', 'status': 'success', 'seconds': result['seconds']})
                except Exception as exc:
                    code = getattr(exc, 'code', None)
                    cloud_reason = f'{type(exc).__name__}; code={code}' if isinstance(code, (int,str)) else type(exc).__name__
                    attempts.append({'provider': 'Gemini', 'status': 'failed', 'reason': cloud_reason,
                                     'seconds': round(time.monotonic()-start,2)})
                    cloud_available = False  # No additional cloud calls after an error in this run.
            if result is None:
                print('LOCAL FALLBACK:', cloud_reason, flush=True)
                start = time.monotonic()
                try:
                    result = adjust_and_score(bench.run_local(prompt), desc)
                    result.update(provider='Ollama', model=LOCAL_MODEL, seconds=round(time.monotonic()-start,2))
                    attempts.append({'provider':'Ollama','status':result['status'],'seconds':result['seconds']})
                except Exception as exc:
                    result = {'provider':'Ollama','model':LOCAL_MODEL,'technical_fit':None,
                              'status':'failed','error_type':type(exc).__name__, 'seconds':round(time.monotonic()-start,2)}
                    attempts.append({'provider':'Ollama','status':'failed','reason':type(exc).__name__})
            result.update(job_id=job.get('job_id'), job_title=title, attempts=attempts,
                          score_is_provisional=True, profile_type='generalized benchmark evidence')
            results.append(result)
            atomic_json(RESULTS, results)
            print('Provider:', result['provider'], '| Seconds:', result['seconds'], '| Technical fit:', result['technical_fit'])
            print('Technical weight:', result.get('technical_weight'), '| Open required:', result.get('open_required'), '| Adjustments:', len(result.get('guardrail_adjustments',[])))
            for adj in result.get('guardrail_adjustments',[]):
                print('  GUARD:', adj['before'], '->', adj['after'], '|', adj['requirement'])
    finally:
        if client is not None:
            client.close()
    print('\n'+'='*60+'\nHYBRID PILOT SUMMARY\n'+'='*60)
    for r in results:
        print(r['job_title'], '|', r['provider'], '|', r['status'], '|', r['seconds'], 'sec',
              '| fit:', r['technical_fit'], '| open mandatory:', r.get('open_required'))
    print('Results:', RESULTS)
    print('Scores are provisional technical fit, not eligibility or hiring probability.')
    print('Pilot ledger tracks only this script; external Gemini usage is not included.')
    print('Main database and AI cache unchanged.')


if __name__ == '__main__':
    main()
