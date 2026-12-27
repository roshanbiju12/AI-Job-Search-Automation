"""Conservative multilingual duplicate review for the job search pipeline."""
import argparse
import json
import os
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / 'data'
INPUT = DATA / 'unique_jobs.json'
OUTPUT = DATA / 'multilingual_unique_jobs.json'
REPORT = DATA / 'multilingual_duplicate_review.json'


def norm(value):
    value = unicodedata.normalize('NFKD', str(value or '').casefold())
    value = ''.join(c for c in value if not unicodedata.combining(c))
    return ' '.join(re.findall(r'[a-z0-9]+', value))


def reference(job):
    # Only explicit requisition references, not arbitrary job URL IDs.
    fields = [job.get('job_title', ''), job.get('reference_number', ''),
              job.get('referenceNumber', ''), job.get('ref_number', '')]
    for value in fields:
        match = re.search(r'\bREF[\s-]*(\d{3,}[A-Z]?)\b', str(value or ''), re.I)
        if match:
            return 'REF' + match.group(1).upper()
    return ''


def location_key(job):
    # Require the entire normalized location to agree for automatic merging.
    value = norm(job.get('location'))
    return re.sub(r'\bhanover\b', 'hannover', value)


# Small, deliberately conservative bilingual vocabulary for REVIEW only.
PHRASES = {
    'state of health': ' batteryhealth ', 'soh': ' batteryhealth ',
    'bidirectional charging': ' bidirectionalcharge ',
    'bidirektionalen ladealgorithmus': ' bidirectionalcharge ',
    'bidirektionales laden': ' bidirectionalcharge ',
    'heat pump systems': ' heatpump ', 'warmepumpensystemen': ' heatpump ',
    'warmepumpensysteme': ' heatpump ', 'heat pump': ' heatpump ',
    'warmepumpen': ' heatpump ', 'warmepumpe': ' heatpump ',
    'modeling': ' modelling ', 'modellierung': ' modelling ',
    'hydrogen': ' hydrogen ', 'wasserstoff': ' hydrogen ',
    'battery': ' battery ', 'batterie': ' battery ',
    'testing': ' testing ', 'prufung': ' testing ',
    'development': ' development ', 'entwicklung': ' development ',
    'digital twin': ' digitaltwin ', 'digitaler zwilling': ' digitaltwin ',
    'manufacturing': ' manufacturing ', 'fertigung': ' manufacturing ',
    'mems': ' mems ', 'sensor characterization': ' sensorcharacterization ',
    'sensorcharakterisierung': ' sensorcharacterization ',
    'simulation': ' simulation ',
}
SIGNALS = set(v.strip() for v in PHRASES.values())


def signature(job):
    title = ' ' + norm(job.get('job_title')) + ' '
    for phrase in sorted(PHRASES, key=len, reverse=True):
        title = re.sub(r'(?<!\w)' + re.escape(phrase) + r'(?!\w)', PHRASES[phrase], title)
    return set(title.split()) & SIGNALS


def quality(job):
    return (len(str(job.get('description') or '')), bool(job.get('apply_link')),
            bool(job.get('job_title')))


def analyse(jobs):
    groups = defaultdict(list)
    for i, job in enumerate(jobs):
        company = norm(job.get('company'))
        location = location_key(job)
        ref = reference(job)
        if company and location and ref:
            groups[(company, location, ref)].append(i)
    removed = set()
    confirmed = []
    for (_, _, ref), indices in groups.items():
        if len(indices) < 2:
            continue
        keep = max(indices, key=lambda i: quality(jobs[i]))
        for i in indices:
            if i == keep:
                continue
            removed.add(i)
            confirmed.append({'reason': 'Same employer, location and explicit requisition reference',
                              'reference': ref, 'retained': jobs[keep], 'duplicate': jobs[i]})
    retained = [job for i, job in enumerate(jobs) if i not in removed]
    buckets = defaultdict(list)
    for job in retained:
        company, loc = norm(job.get('company')), location_key(job)
        if company and loc:
            buckets[(company, loc)].append((job, signature(job)))
    review = []
    for group in buckets.values():
        for i, (a, sa) in enumerate(group):
            for b, sb in group[i + 1:]:
                if reference(a) and reference(b) and reference(a) != reference(b):
                    continue
                if len(sa & sb) >= 2 and sa == sb and norm(a.get('job_type')) == norm(b.get('job_type')):
                    review.append({'reason': 'Similar bilingual technical title; not automatically merged',
                                   'shared_signals': sorted(sa & sb), 'first': a, 'second': b})
    return retained, confirmed, review


def save(path, value):
    tmp = path.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(tmp, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='Update unique_jobs.json after review; save backup first')
    args = parser.parse_args()
    jobs = json.loads(INPUT.read_text(encoding='utf-8'))
    if not isinstance(jobs, list) or not jobs or not all(isinstance(j, dict) for j in jobs):
        raise SystemExit('Expected a non-empty list of job records; no files changed.')
    retained, duplicates, review = analyse(jobs)
    save(OUTPUT, retained)
    save(REPORT, {'input_count': len(jobs), 'output_count': len(retained),
                  'reference_matched_duplicates': duplicates, 'possible_duplicates': review})
    print('=' * 60)
    print('MULTILINGUAL DUPLICATE SUMMARY')
    print('=' * 60)
    print('Input vacancies:', len(jobs))
    print('Reference-matched duplicates:', len(duplicates))
    print('Possible duplicates for manual review:', len(review))
    print('Vacancies retained:', len(retained))
    for item in duplicates[:10]:
        print('\nReference:', item['reference'])
        print('Keep:', item['retained'].get('job_title'))
        print('Duplicate:', item['duplicate'].get('job_title'))
    for item in review[:10]:
        print('\nREVIEW:', item['first'].get('job_title'))
        print('Possible duplicate:', item['second'].get('job_title'))
    print('\nPreview saved:', OUTPUT)
    print('Review report:', REPORT)
    if args.apply:
        from datetime import datetime
        backup = DATA / ('unique_jobs_backup_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.json')
        save(backup, jobs)
        save(INPUT, retained)
        print('Backup saved:', backup)
        print('Updated:', INPUT)
    else:
        print('Original unique_jobs.json unchanged. Preview only.')
    print('=' * 60)


if __name__ == '__main__':
    main()
