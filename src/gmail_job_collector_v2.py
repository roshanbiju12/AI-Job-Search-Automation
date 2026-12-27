"""Structured LinkedIn alert collector; uses the existing Gmail collector for IMAP."""
import re
from datetime import datetime, timezone

from bs4 import BeautifulSoup
import gmail_job_collector as base

VERSION = '2.0'


def clean(value):
    return ' '.join(str(value or '').split())


def job_type(title):
    t = title.casefold()
    if re.search(r"\b(masterarbeit|abschlussarbeit|bachelorarbeit|thesis|masterand\w*)\b", t):
        return 'Thesis'
    if re.search(r"\b(werkstudent\w*|werkstudierend\w*|working student|student assistant|studentische hilfskraft)\b", t):
        return 'Working Student'
    if re.search(r"\b(pflichtpraktikum|praktikum|praktikant\w*|internship|intern|stagiair\w*|stage)\b", t):
        return 'Internship'
    if re.search(r"\b(research assistant|student researcher)\b", t):
        return 'Research Position'
    return 'Unknown'


def valid_title(value):
    v = clean(value)
    if not 3 <= len(v) <= 200 or ' · ' in v or v.startswith(('http://', 'https://')):
        return ''
    if v.casefold() in {'view job', 'view jobs', 'apply', 'apply now', 'see job', 'see all jobs', 'view details', 'learn more', 'linkedin', 'job ansehen', 'stelle ansehen', 'jetzt bewerben', 'mehr erfahren', 'actively recruiting', 'easy apply'}:
        return ''
    if re.fullmatch(r'\d+\s+(school alumni|alumni)', v, re.I):
        return ''
    return v


def parse_card(link):
    segments = [clean(s) for s in link.stripped_strings if clean(s)]
    title = company = location = country = recruitment = ''
    work_mode = 'Unknown'
    for index, segment in enumerate(segments):
        if ' · ' not in segment:
            continue
        left, right = segment.split(' · ', 1)
        candidates = [valid_title(s) for s in segments[:index]]
        candidates = [s for s in candidates if s]
        if not (left.strip() and right.strip() and candidates):
            continue
        title, company, location = candidates[0], left.strip(), right.strip()
        break
    if not title and len(segments) == 1:
        title = valid_title(segments[0])
    # Strip only a recognized workplace suffix from the location.
    modes = {'hybrid': 'Hybrid', 'remote': 'Remote', 'on-site': 'On-site', 'onsite': 'On-site', 'vor ort': 'On-site', 'homeoffice': 'Remote'}
    match = re.search(r'\((hybrid|remote|on-site|onsite|vor ort|homeoffice)\)\s*$', location, re.I)
    if match:
        work_mode = modes[match.group(1).casefold()]
        location = location[:match.start()].strip()
    countries = {'Germany': r'\b(germany|deutschland)\b', 'Netherlands': r'\b(netherlands|nederland|niederlande)\b', 'Switzerland': r'\b(switzerland|schweiz|suisse|svizzera)\b'}
    found = [name for name, pattern in countries.items() if re.search(pattern, location, re.I)]
    if len(found) == 1:
        country = found[0]
    for segment in segments:
        if re.search(r'\b(actively recruiting|actively hiring|stellt aktiv ein)\b', segment, re.I):
            recruitment = segment
            break
    return {'job_title': title, 'company': company, 'location': location, 'country': country, 'workplace_type': work_mode, 'recruitment_status': recruitment}


def add_job(jobs, url, details=None):
    job_id = base.extract_linkedin_job_id(url)
    if not job_id:
        return
    key = f'linkedin_{job_id}'
    job = jobs.setdefault(key, {
        'job_id': key, 'company': '', 'job_title': '', 'location': '', 'country': '',
        'job_type': 'Unknown', 'workplace_type': 'Unknown', 'recruitment_status': '',
        'description': '', 'apply_link': f'https://www.linkedin.com/jobs/view/{job_id}/',
        'updated_at': '', 'source': 'LinkedIn Email', 'target_role': None,
        'description_status': 'Missing', 'title_status': 'Needs verification',
        'analysis_status': 'Manual verification required',
        'extraction_status': 'Partial metadata extracted',
        'collected_at': datetime.now(timezone.utc).isoformat(),
    })
    if details:
        complete = all(details.get(k) for k in ('job_title', 'company', 'location'))
        old_complete = all(job.get(k) for k in ('job_title', 'company', 'location'))
        if complete and not old_complete:
            for k in ('job_title', 'company', 'location', 'country', 'workplace_type'):
                job[k] = details[k]
        else:
            for k, value in details.items():
                if value and value != 'Unknown' and job.get(k) in (None, '', 'Unknown'):
                    job[k] = value
        if details.get('recruitment_status') and not job['recruitment_status']:
            job['recruitment_status'] = details['recruitment_status']
    job['job_type'] = job_type(job['job_title'])
    if job['job_title']:
        job['title_status'] = 'Extracted from email - verify'
    if all(job.get(k) for k in ('job_title', 'company', 'location')):
        job['extraction_status'] = 'Structured metadata extracted'


def extract_html_jobs(html, jobs):
    soup = BeautifulSoup(html, 'html.parser')
    for link in soup.find_all('a', href=True):
        url = link['href']
        if base.extract_linkedin_job_id(url):
            add_job(jobs, url, parse_card(link))


def extract_text_jobs(text, jobs):
    for url in re.findall(r'https?://[^\s<>"\']+', text):
        add_job(jobs, url.rstrip('.,);]'))


def main():
    print('=' * 60)
    print('AI JOB SEARCH - GMAIL COLLECTOR V2.0')
    print('=' * 60)
    # Replace the parsing functions in memory only. The original file is untouched.
    base.extract_html_jobs = extract_html_jobs
    base.extract_text_jobs = extract_text_jobs
    jobs, processed, failed = base.collect_gmail_jobs()
    print('\nGMAIL JOB COLLECTION SUMMARY V2.0')
    print('=' * 60)
    print('Emails processed:', processed)
    print('Emails failed:', failed)
    print('Unique LinkedIn jobs found:', len(jobs))
    for key, label in [('job_title', 'Job titles extracted'), ('company', 'Company names extracted'), ('location', 'Locations extracted')]:
        print(f'{label}:', sum(bool(j.get(key)) for j in jobs))
    print('Job types identified:', sum(j['job_type'] != 'Unknown' for j in jobs))
    structured = sum(all(j.get(k) for k in ('job_title', 'company', 'location')) for j in jobs)
    print('Structured job records:', structured)
    print('Jobs with incomplete metadata:', len(jobs) - structured)
    print('Jobs requiring full descriptions:', len(jobs))
    for i, job in enumerate(jobs[:20], 1):
        print(f"\n{i}. {job['job_title'] or 'Title unavailable'}")
        for field, label in [('company', 'Company'), ('location', 'Location'), ('country', 'Country'), ('job_type', 'Job type'), ('workplace_type', 'Work mode'), ('recruitment_status', 'Recruitment status'), ('source', 'Source'), ('apply_link', 'Apply')]:
            print(f'{label}: {job.get(field) or "Not specified"}')
    if failed or not jobs or not structured:
        print('\nNo usable complete collection, or some emails failed. Previous data preserved.')
        raise SystemExit(1)
    # Separate output for this test so the V1 snapshot remains intact.
    base.OUTPUT_PATH = base.DATA_DIR / 'email_jobs_v2.json'
    base.save_jobs(jobs)
    print('\nJobs saved to:', base.OUTPUT_PATH)
    print('Gmail collection completed!')
    print('=' * 60)


if __name__ == '__main__':
    main()
