# AI Job Search Automation

A Python portfolio project for collecting student engineering vacancies, prioritizing them against a candidate profile, and generating evidence-based AI analyses, application drafts and local reports. The intended domain is clean energy and mechanical engineering; the public edition removes the original candidate's personal facts but retains the engineering-oriented search defaults.

## Features

- Four company recruitment sources: Greenhouse, Lever, Ashby and SmartRecruiters public job-board endpoints.
- Read-only Gmail alert extraction for LinkedIn and Agentur für Arbeit; limited StepStone support for recognizable direct or embedded vacancy URLs.
- Duplicate detection, conservative multilingual requisition matching, country filtering and relevance ranking.
- Gemini matching with Ollama (`qwen3:4b`) as a local fallback; private evidence, source-quote validation, persistent cache and a manual-review queue.
- Excel reporting with application tracking, local HTML dashboards, and editable Word CV and cover letter drafts.
- Windows Task Scheduler-compatible runner with optional explicitly approved unattended matching.

## Architecture

```mermaid
flowchart TD
  A[Company job boards] --> B[Isolated refresh and validation]
  B --> C[Database backup and update]
  C --> D[Deduplication and country filtering]
  D --> E[Engineering relevance and candidate ranking]
  P[Private CV] --> Q[Local profile builder]
  Q --> E
  E --> F[Preview and cache lookup]
  V[Reviewed tagged evidence] --> F
  F --> G{Approved new analysis?}
  G -->|Yes, budget available| H[Gemini]
  H -->|Service error, bounded fallback| I[Ollama]
  H --> J[Quote validation and provisional scoring]
  I --> J
  J --> K[Cache or manual review]
  G -->|No| K
  K --> L[Excel and local dashboard]
  K --> M[On-demand CV and cover letter drafts]
  N[Gmail job alerts] --> O[Separate email opportunities dashboard]
```

## Try it offline

From the extracted project directory, create a Python virtual environment and install dependencies (installation itself requires network access). PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
python examples/run_offline_demo.py
```

The demonstration uses fictional engineering data and a fabricated model response, not an actual AI call. It creates a new isolated directory under `reports/offline_demo_*` and exercises profile generation, filtering, ranking, quote validation, cache reuse, a review hold, Excel, both dashboards and Word drafts. It does not read or modify your actual profile, call external services or require secrets. The email report is empty unless supplied real alert snapshots outside the demo. Open the generated files in that demo directory's `reports/` and `applications/` folders.

The pinned dependencies are from the original Windows environment (Python 3.14); a clean install of those exact versions on other systems has not been verified. Python 3.13 was used for the offline validation with the available installed packages. Ollama is a separate installation, not a pip dependency.

## Use with your own profile

1. Copy `.env.example` to `.env` and set your own optional Gemini API key and dedicated Gmail address/app password. Keep billing disabled if relying on a free tier; model availability and quotas can change. Do not put credentials in the repository. For local-only matching no Gemini key is needed.
2. Create `profile/` and place your text-based CV at `profile/CV.pdf`. Run `python src/cv_parser.py` and `python src/profile_builder.py`. Review the extracted text and generated `candidate_profile.json`. The parser expects headings such as EDUCATION, WORK EXPERIENCE, PROJECTS and SKILLS on separate lines. Scanned PDFs require separate text extraction.
3. Run `python src/verified_profile_matcher.py` once to create a commented starter file if it does not exist. Alternatively create `profile/verified_ai_evidence.txt` yourself using the format in `examples/verified_ai_evidence.example.txt`. Replace every fictional example with your own substantiated facts. Do not include names, contact details, account identifiers, passwords, or document scans. The optional two-job validation mode requires jobs already in the priority queue.
4. First collection only, on a fresh directory without an established database:

```powershell
python src/job_collector.py
python src/lever_collector.py
python src/ashby_collector.py
python src/smartrecruiters_collector.py
```

   The first collector overwrites `collected_jobs.json`; **do not use it to refresh an existing combined database**. Verify successful collection before proceeding. Subsequent refreshes use `refresh_job_sources.py --run` and `apply_job_refresh.py --apply` after reviewing the comparison; the daily runner applies its additional disappearance threshold.
5. Prepare the preview and review `data/hybrid_batch_preview.txt` before using Gemini:

```powershell
python src/run_job_pipeline.py --rebuild --limit 3
# Review the preview before the next command.
python src/run_job_pipeline.py --run --limit 3
```

   For entirely local inference, install Ollama, pull `qwen3:4b`, then use `python src/run_job_pipeline.py --local-only --limit 3`. For reports with no inference: `python src/run_job_pipeline.py --report-only`. Save and close edited Excel reports before regenerating them. Run one pipeline at a time.
6. Optional Gmail collection: create alerts on supported services, configure a dedicated inbox, and run `python src/email_job_report.py --refresh`. Email references without full descriptions remain separate from the scored queue. The report does not follow opaque tracking redirects.
7. On-demand editable application drafts:

```powershell
python src/tailored_cv_generator.py
python src/tailored_cv_generator.py --rank 1
python src/cover_letter_generator.py --rank 1
```

   Complete placeholders and review every statement against your original CV and the actual posting. No application is submitted automatically.

## Daily automation (Windows)

The integrated runner expects an initialized profile and combined job database; the full fresh-run path also expects Gmail credentials. `--saved` tests local rebuild and reporting without collecting new jobs or calling AI. The default scheduled workflow can be run with `python src/daily_job_prepare_v3.py --run --limit 10`. Automatic matching is opt-in and sends reviewed evidence plus job text to Gemini. For the optional unattended mode, first confirm your billing settings, review the private evidence file and explicitly approve its content. Run the following in PowerShell from the project directory (choose your preferred schedule; this example is 08:00 local time):

```powershell
$project = (Get-Location).Path
$python = Join-Path $project '.venv\Scripts\python.exe'
$script = Join-Path $project 'src\daily_job_prepare_v3.py'
$hash = (Get-FileHash (Join-Path $project 'profile\verified_ai_evidence.txt') -Algorithm SHA256).Hash
$action = New-ScheduledTaskAction -Execute $python -Argument "`"$script`" --run --limit 10 --auto-match --approved-evidence-sha256 $hash" -WorkingDirectory $project
$trigger = New-ScheduledTaskTrigger -Daily -At 8am
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 4)
$principal = New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName 'AI Job Search Public Edition' -Action $action -Trigger $trigger -Settings $settings -Principal $principal
```

For report-only daily collection omit the `--auto-match --approved-evidence-sha256 $hash` arguments. Do not run this alongside another automation using the same data directory. Interactive tasks need the user logged in; Windows power conditions and network availability affect execution. Reapprove the evidence hash when it changes. The daily runner skips auto matching if an email stage is incomplete or relevant guards fail.

## Matching methodology and safeguards

The AI extracts explicit employer requirements, tags each as required/preferred and evaluates it against exact candidate evidence. Source and candidate quotes are validated against the original input; additional rules downgrade certain unsupported claims. Required technical/education/experience requirements have weight 2, preferred ones weight 1; matched, partial and not-evidenced receive factors 1, 0.5 and 0. The technical score is 100 × earned weighted points / available weighted points. Language, eligibility, documentation and soft skills are tracked separately. A job with no scorable requirements is held for review rather than given an invented score.

The production hybrid path reserves up to 14 cloud attempts per rolling 24-hour window locally, with 15-second request spacing, and limits automatic local fallback to one attempt on a service error. This ledger is not Google's account-wide quota; optional benchmark/connection-test tools and other applications can consume additional requests. The public cache keys hash the current scoring source, prompt, evidence and vacancy ID; old private cache files are intentionally incompatible. Provider/model updates and code changes can require a new analysis. No score is a hiring probability or a guarantee of employer eligibility.

## Project layout

| Path | Responsibility |
|---|---|
| `src/job_collector.py`, `lever_collector.py`, `ashby_collector.py`, `smartrecruiters_collector.py` | Company sources |
| `src/refresh_job_sources.py`, `apply_job_refresh.py` | Safe refresh and backups |
| `src/cv_parser.py`, `profile_builder.py`, `verified_profile_matcher.py` | Private profile and evidence |
| `src/deduplicate_jobs.py`, `multilingual_deduplicator.py`, `filter_jobs.py`, `prioritize_jobs.py`, `rank_priority_jobs.py` | Deduplication, filtering and ordering |
| `src/hybrid_batch_matcher.py`, `benchmark_gemini.py`, `hybrid_matcher_pilot.py` | Hybrid matching, quote validation and quota ledger |
| `src/hybrid_excel_export.py`, `job_dashboard.py`, `email_job_report.py` | Local reports |
| `src/tailored_cv_generator.py`, `cover_letter_generator.py` | Evidence-based application drafts |
| `src/run_job_pipeline.py`, `daily_job_prepare_v3.py` | Orchestration |
| `examples/` | Fictional evidence and offline demo |
| `profile/`, `data/`, `reports/`, `applications/`, `logs/`, `.env` | Private, ignored runtime files |

## Limitations and validation

- Default country scope: Germany, the Netherlands and Switzerland; preferred fields, role keywords, and company board lists are configured in the collectors and filtering/ranking modules. This is not a universal job aggregator. Some country codes, multilingual job pairs and broad job titles require human review.
- Live testing in the original personal installation demonstrated successful company refresh, cache reuse, Excel/HTML generation, Gmail extraction, document drafts and scheduled report preparation. In one historical collection snapshot 1,236 company records were collected and 130 were shortlisted; a separate email snapshot contained 29 LinkedIn and 3 Agentur für Arbeit references. These are historical examples, not current job availability or accuracy metrics.
- In a historical three-job cloud batch, recorded inference times were 7.8, 5.01 and 2.59 seconds (mean 5.13 seconds). Local fallback was substantially slower on the original hardware. Different vacancy sets and model outputs prevent a controlled speed or accuracy comparison.
- Public copy validation: Python syntax checks, successful installation of pinned dependencies on Windows with Python 3.14, dependency compatibility checks, synthetic-data pipeline validation, cache reuse, Excel and HTML report generation, and Word application draft generation. Live Gemini, Gmail, job-board access and scheduled execution of this revised copy have not yet been retested.
- Indeed and Glassdoor are not implemented. StepStone's opaque tracking links are unresolved. Cross-provider duplicates and expired email vacancies require manual review.
- AI extraction and semantic matching can be incomplete or wrong even when quotes validate. The draft cover letter deliberately uses selected facts and a motivation placeholder; it requires editing. Source/job descriptions are treated as data, and there is no automatic application submission.
- `.gitignore` and targeted source inspection reduce accidental disclosure but cannot guarantee the absence of all private content. Review staged files before publishing. Do not publish scraped datasets, email bodies, private reports or candidate evidence. Use sources in accordance with their terms and applicable requirements.

This repository is a portfolio prototype. No open-source license is selected in this package; the repository owner should choose one before distributing it under open-source terms.


---

## Project Demonstration

The following screenshots showcase the offline demonstration
using fictional candidate information, synthetic vacancies,
and simulated AI analysis. No live AI requests were made.

### 1. Interactive Job Search Dashboard

A centralized interface for reviewing ranked opportunities,
technical fit scores, analysis progress, qualification evidence,
and application status.

![Job Search Dashboard](docs/screenshots/job-search-dashboard-demo.png)

### 2. Automated Excel Reporting

Automatically generated reports summarizing shortlisted
vacancies, analysis progress, provisional technical fit,
and processing status.

![Excel Dashboard](docs/screenshots/excel-dashboard-demo.png)

### 3. Evidence-Based Requirement Matching

Individual employer requirements are compared against reviewed
candidate evidence, distinguishing matched and unsupported
qualifications.

![Job Requirements](docs/screenshots/job-requirements-demo.png)

### 4. Application Tracking

A structured application tracker with vacancy links,
application status, submission dates, follow-up dates,
and personal notes.

![Application Tracker](docs/screenshots/application-tracker-demo.png)

> All displayed results are synthetic demonstration data.
> Technical fit scores are provisional and do not represent
> hiring probability or confirmed eligibility.
