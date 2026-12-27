"""Exercise the local pipeline in a separate, uniquely named demo directory.
All candidate data, employers, vacancies and model responses here are fictional.
No network calls or API keys. No real candidate files are read or changed.
"""
import json
from datetime import datetime
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

def main():
    demo = ROOT / 'reports' / ('offline_demo_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
    demo.mkdir(parents=True, exist_ok=False)
    shutil.copytree(ROOT / 'src', demo / 'src', ignore=shutil.ignore_patterns('__pycache__', '*.bak'))
    for sub in ('profile','data'):
        (demo / sub).mkdir()
    evidence = (ROOT / 'examples' / 'verified_ai_evidence.example.txt').read_text(encoding='utf-8')
    (demo / 'profile' / 'verified_ai_evidence.txt').write_text(evidence, encoding='utf-8')
    (demo / 'profile' / 'cv_text.txt').write_text('EDUCATION\nMaster studies in electrical engineering and photovoltaic energy systems.\nPROJECTS\nModelled a solar power system in Python for a university project.\nSKILLS\nPython programming for engineering data analysis.\nLANGUAGES\nEnglish B2.\n', encoding='utf-8')
    base = dict(company='Fictional Energy Lab (DEMO)', location='Berlin, Germany', country_code='DE', job_type='Internship', source='Synthetic Demo', target_role=True, collected_at='2026-01-01T00:00:00+00:00', updated_at=None)
    jobs = [dict(base, job_id='demo-1', job_title='Internship Solar Energy Data Analysis (DEMO)', apply_link='https://example.invalid/demo-1', description='Qualifications\nPython programming for engineering data analysis.\nExperience with field commissioning is preferred.'),
            dict(base, job_id='demo-2', job_title='Internship Battery Testing (DEMO)', apply_link='https://example.invalid/demo-2', description='Qualifications\nPractical laboratory testing experience.'),
            dict(base, job_id='demo-3', job_title='Internship Polymer Recycling (DEMO)', apply_link='https://example.invalid/demo-3', description='Qualifications\nInterest in experimental work.')]
    def save(name, value):
        (demo / 'data' / name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    save('collected_jobs.json',jobs)
    def run(name,*args):
        subprocess.run([sys.executable,str(demo/'src'/name),*args],cwd=demo,check=True)
    run('profile_builder.py')
    run('run_job_pipeline.py','--rebuild','--limit','3')
    # Use a fixed, fabricated model response and the real validation/cache code.
    # Synthetic results are kept in the demo folder, never in the working cache.
    sys.path.insert(0,str(demo/'src'))
    import hybrid_batch_matcher as matcher
    matcher.bench.EVIDENCE=matcher.verified.load_evidence()
    job=next(j for j in matcher.read_queue() if j['job_id']=='demo-1')
    desc=matcher.bench.clean_description(job['description'])
    raw=json.dumps({'requirements':[
        {'requirement_quote':'Python programming for engineering data analysis.','importance':'required','category':'technical','status':'matched','candidate_quote':'[SKILL] Python programming for engineering data analysis.'},
        {'requirement_quote':'Experience with field commissioning is preferred.','importance':'preferred','category':'experience','status':'not_evidenced','candidate_quote':''}]})
    result=matcher.score(raw,desc)
    assert result['technical_fit']==66.7 and result['status']=='analysed',result
    result.update(provider='Synthetic Demo',model=matcher.bench.MODEL,seconds=0.0,job_id=job['job_id'],score_is_provisional=True)
    prompt=matcher.verified.prompt_for(job,desc)+matcher.RULES
    key=matcher.digest(matcher.digest(matcher.engine_hash()+'\n'+job['job_id']+'\n'+prompt)+'\n'+matcher.bench.MODEL)
    save('hybrid_batch_cache.json',{key:result})
    run('hybrid_batch_matcher.py','--hold-ref','demo-3')
    run('run_job_pipeline.py','--report-only','--limit','3')
    run('email_job_report.py')
    run('tailored_cv_generator.py','--rank','1')
    run('cover_letter_generator.py','--rank','1')
    rows=json.loads((demo/'data'/'hybrid_batch_results.json').read_text(encoding='utf-8'))
    assert sorted(r['status'] for r in rows)==['analysed','needs review','pending'],rows
    assert (demo/'reports'/'Job_Search_Dashboard.html').exists()
    assert (demo/'reports'/'Email_Job_Opportunities.html').exists()
    assert list((demo/'reports').glob('Hybrid_Job_Report_*.xlsx'))
    assert list((demo/'applications').glob('*/Tailored_CV_DRAFT.docx'))
    assert list((demo/'applications').glob('*/Cover_Letter_DRAFT.docx'))
    print('\nOFFLINE DEMO PASSED — fictional data and fabricated AI response only.')
    print('Demo reports and drafts:',demo)
    print('No API requests sent; personal project files unchanged.')

if __name__=='__main__': main()
