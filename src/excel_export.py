
import json

from pathlib import Path
from datetime import datetime
from urllib.parse import urlsplit

from openpyxl import Workbook
from openpyxl.styles import (
    Font,
    PatternFill,
    Alignment
)
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE


# ==========================================
# PROJECT PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_PATH = BASE_DIR / "data" / "matched_jobs.json"

REPORT_DIR = BASE_DIR / "reports"


# ==========================================
# REPORT COLOURS
# ==========================================

DARK_BLUE = "17365D"
LIGHT_BLUE = "EAF1F8"
WHITE = "FFFFFF"
GREEN = "008000"
GREY = "64748B"


# ==========================================
# LOAD MATCHED JOBS
# ==========================================

def load_jobs():

    if not INPUT_PATH.exists():

        raise FileNotFoundError(
            "matched_jobs.json not found. "
            "Run job_matcher.py first."
        )

    with open(INPUT_PATH, "r", encoding="utf-8") as file:

        return json.load(file)


# ==========================================
# CLEAN EXCEL TEXT
# ==========================================

def clean_text(value):

    if value is None:

        return ""

    if isinstance(value, list):

        value = "\n".join(str(item) for item in value)

    value = ILLEGAL_CHARACTERS_RE.sub(
        "", str(value)
    )

    # Prevent external job text from becoming
    # an Excel formula.

    if value.startswith(("=", "+", "-", "@")):

        value = "'" + value

    return value[:32767]


# ==========================================
# CALCULATE SUMMARY STATISTICS
# ==========================================

def calculate_summary(jobs):

    scores = [

        job["match_score"]

        for job in jobs

        if job.get("match_score") is not None

    ]

    return {

        "total": len(jobs),

        "excellent": sum(
            score >= 85 for score in scores
        ),

        "strong": sum(
            70 <= score < 85 for score in scores
        ),

        "moderate": sum(
            50 <= score < 70 for score in scores
        ),

        "low": sum(
            score < 50 for score in scores
        ),

        "unscored": len(jobs) - len(scores),

        "average": (
            sum(scores) / len(scores)
            if scores else None
        ),

        "highest": max(scores) if scores else None

    }


# ==========================================
# FORMAT TABLE HEADERS
# ==========================================

def format_headers(sheet):

    for cell in sheet[1]:

        cell.fill = PatternFill(
            "solid",
            fgColor=DARK_BLUE
        )

        cell.font = Font(
            name="Calibri",
            bold=True,
            color=WHITE,
            size=11
        )

        cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True
        )

    sheet.row_dimensions[1].height = 32


# ==========================================
# FORMAT TABLE BODY
# ==========================================

def format_table(sheet, widths, row_height=60):

    format_headers(sheet)

    for index, width in enumerate(
        widths,
        start=1
    ):

        sheet.column_dimensions[
            get_column_letter(index)
        ].width = width

    for row_number, row in enumerate(
        sheet.iter_rows(min_row=2),
        start=2
    ):

        sheet.row_dimensions[
            row_number
        ].height = row_height

        for cell in row:

            cell.font = Font(
                name="Calibri",
                size=11
            )

            cell.alignment = Alignment(
                vertical="top",
                wrap_text=True
            )

            if row_number % 2 == 0:

                cell.fill = PatternFill(
                    "solid",
                    fgColor=LIGHT_BLUE
                )

    sheet.freeze_panes = "B2"

    sheet.auto_filter.ref = sheet.dimensions

    sheet.sheet_view.showGridLines = False


# ==========================================
# CREATE SUMMARY DASHBOARD
# ==========================================

def create_summary_sheet(workbook, jobs):

    sheet = workbook.active

    sheet.title = "Summary"

    summary = calculate_summary(jobs)

    sheet.merge_cells("A1:D1")

    sheet["A1"] = "AI JOB SEARCH - DAILY REPORT"

    sheet["A1"].font = Font(
        name="Calibri",
        bold=True,
        color=WHITE,
        size=18
    )

    sheet["A1"].fill = PatternFill(
        "solid",
        fgColor=DARK_BLUE
    )

    sheet["A1"].alignment = Alignment(
        vertical="center"
    )

    sheet.row_dimensions[1].height = 38

    sheet["A3"] = "Report generated"

    sheet["B3"] = datetime.now().strftime(
        "%d-%m-%Y %H:%M"
    )

    sheet["A5"] = "Total job opportunities"
    sheet["B5"] = summary["total"]

    sheet["A6"] = "Excellent matches"
    sheet["B6"] = summary["excellent"]

    sheet["A7"] = "Strong matches"
    sheet["B7"] = summary["strong"]

    sheet["A8"] = "Moderate matches"
    sheet["B8"] = summary["moderate"]

    sheet["A9"] = "Low matches"
    sheet["B9"] = summary["low"]

    sheet["A10"] = "Jobs without scores"
    sheet["B10"] = summary["unscored"]

    sheet["A11"] = "Average match score"

    sheet["B11"] = (
        summary["average"] / 100
        if summary["average"] is not None
        else None
    )

    sheet["A12"] = "Highest match score"

    sheet["B12"] = (
        summary["highest"] / 100
        if summary["highest"] is not None
        else None
    )

    sheet["B11"].number_format = "0.0%"
    sheet["B12"].number_format = "0.0%"

    scored_jobs = [

        job for job in jobs

        if job.get("match_score") is not None

    ]

    if scored_jobs:

        best_job = max(
            scored_jobs,
            key=lambda job: job["match_score"]
        )

        sheet["A14"] = "Highest scoring job"

        sheet["B14"] = clean_text(
            best_job["job_title"]
        )

        sheet["A15"] = "Company"

        sheet["B15"] = clean_text(
            best_job["company"]
        )

        sheet.row_dimensions[14].height = 55

        sheet["B14"].alignment = Alignment(
            wrap_text=True,
            vertical="center"
        )

    for row in range(5, 13):

        sheet[f"A{row}"].font = Font(
            bold=True,
            color=DARK_BLUE
        )

        sheet[f"B{row}"].font = Font(
            bold=True,
            size=14,
            color=GREEN
        )

        sheet[f"A{row}"].fill = PatternFill(
            "solid",
            fgColor=LIGHT_BLUE
        )

        sheet.row_dimensions[row].height = 25

    sheet.merge_cells("A18:D19")

    sheet["A18"] = (
        "Note: Match percentages represent recognized "
        "skill alignment. They do not confirm eligibility "
        "or probability of employment."
    )

    sheet["A18"].alignment = Alignment(
        wrap_text=True,
        vertical="center"
    )

    sheet["A18"].font = Font(
        italic=True,
        color=GREY
    )

    sheet.column_dimensions["A"].width = 34
    sheet.column_dimensions["B"].width = 48
    sheet.column_dimensions["C"].width = 18
    sheet.column_dimensions["D"].width = 18

    sheet.sheet_view.showGridLines = False


# ==========================================
# CREATE RANKED JOBS SHEET
# ==========================================

def create_jobs_sheet(workbook, jobs):

    sheet = workbook.create_sheet(
        "Ranked Jobs"
    )

    headers = [

        "Rank",
        "Company",
        "Job Title",
        "Location",
        "Job Type",
        "Match Percentage",
        "Match Category",
        "Matching Skills",
        "Missing or Unverified Skills",
        "Professional Matches",
        "Project Matches",
        "Academic Matches",
        "Application Link",
        "Application Status",
        "Score Confidence",
        "Review Flags",
        "Source",
        "Last Updated"

    ]

    sheet.append(headers)

    for rank, job in enumerate(
        jobs,
        start=1
    ):

        score = job.get("match_score")

        sheet.append([

            rank,

            clean_text(job.get("company")),

            clean_text(job.get("job_title")),

            clean_text(job.get("location")),

            clean_text(job.get("job_type")),

            score / 100 if score is not None else None,

            clean_text(job.get("match_category")),

            clean_text(job.get("matched_skills", [])),

            clean_text(job.get("missing_skills", [])),

            clean_text(job.get("professional_matches", [])),

            clean_text(job.get("project_matches", [])),

            clean_text(job.get("academic_matches", [])),

            clean_text(job.get("apply_link")),

            "Not Applied",

            (
                "Provisional"
                if job.get("score_is_provisional")
                else "Rule-based"
            ),

            clean_text(job.get("review_flags", [])),

            clean_text(job.get("source")),

            clean_text(job.get("updated_at"))

        ])

    widths = [

        8, 24, 46, 22, 23, 18,
        25, 34, 34, 30, 30, 30,
        30, 22, 20, 42, 18, 24

    ]

    format_table(
        sheet,
        widths,
        row_height=95
    )

    sheet.freeze_panes = "D2"

    for row in range(2, sheet.max_row + 1):

        score_cell = sheet[f"F{row}"]

        score_cell.number_format = "0.0%"

        score_cell.font = Font(
            bold=True,
            size=13
        )

        link_cell = sheet[f"M{row}"]

        link = link_cell.value or ""

        try:

            valid_link = (
                urlsplit(link).scheme in {"http", "https"}
                and bool(urlsplit(link).netloc)
            )

        except ValueError:

            valid_link = False

        if valid_link:

            link_cell.hyperlink = link

            link_cell.value = "Apply Now"

            link_cell.font = Font(
                color="0563C1",
                underline="single",
                bold=True
            )

    if sheet.max_row >= 2:

        # Automatically colour the match percentages.

        sheet.conditional_formatting.add(

            f"F2:F{sheet.max_row}",

            ColorScaleRule(

                start_type="num",
                start_value=0,
                start_color="F8696B",

                mid_type="num",
                mid_value=0.5,
                mid_color="FFEB84",

                end_type="num",
                end_value=1,
                end_color="63BE7B"

            )

        )

        # Create application status dropdown.

        status_dropdown = DataValidation(

            type="list",

            formula1=(
                '"Not Applied,Interested,Applied,'
                'Interview,Rejected,Offer Received"'
            ),

            allow_blank=False

        )

        status_dropdown.showErrorMessage = True

        status_dropdown.error = (
            "Select a valid application status."
        )

        sheet.add_data_validation(
            status_dropdown
        )

        status_dropdown.add(
            f"N2:N{sheet.max_row}"
        )


# ==========================================
# CREATE DETAILED QUALIFICATIONS SHEET
# ==========================================

def create_requirements_sheet(workbook, jobs):

    sheet = workbook.create_sheet(
        "Job Requirements"
    )

    headers = [

        "Rank",
        "Company",
        "Job Title",
        "Match Percentage",
        "Extracted Qualifications",
        "Education Requirements",
        "Language Requirements",
        "Experience Requirements",
        "Work Authorization Requirements",
        "Review Flags",
        "Full Job Description",
        "Application Link"

    ]

    sheet.append(headers)

    for rank, job in enumerate(
        jobs,
        start=1
    ):

        score = job.get("match_score")

        sheet.append([

            rank,

            clean_text(job.get("company")),

            clean_text(job.get("job_title")),

            score / 100 if score is not None else None,

            clean_text(job.get("qualifications_text")),

            clean_text(job.get("education_requirements", [])),

            clean_text(job.get("language_requirements", [])),

            clean_text(job.get("experience_requirements", [])),

            clean_text(
                job.get("work_authorization_requirements", [])
            ),

            clean_text(job.get("review_flags", [])),

            clean_text(job.get("description")),

            clean_text(job.get("apply_link"))

        ])

    widths = [

        8, 24, 45, 18, 60, 42,
        35, 42, 42, 42, 70, 40

    ]

    format_table(
        sheet,
        widths,
        row_height=150
    )

    for row in range(2, sheet.max_row + 1):

        sheet[f"D{row}"].number_format = "0.0%"


# ==========================================
# MAIN PROGRAM
# ==========================================

def main():

    print("=" * 60)

    print("AI JOB SEARCH - EXCEL REPORT GENERATOR")

    print("=" * 60)

    jobs = load_jobs()

    jobs.sort(

        key=lambda job: (

            job.get("match_score") is not None,

            job.get("match_score")
            if job.get("match_score") is not None
            else -1

        ),

        reverse=True

    )

    print(f"\nMatched jobs loaded: {len(jobs)}")

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now().strftime(
        "%Y-%m-%d_%H-%M-%S"
    )

    output_path = REPORT_DIR / (
        f"Daily_Job_Matches_{timestamp}.xlsx"
    )

    workbook = Workbook()

    create_summary_sheet(workbook, jobs)

    create_jobs_sheet(workbook, jobs)

    create_requirements_sheet(workbook, jobs)

    workbook.save(output_path)

    print("\nExcel report created successfully!")

    print("\nSheets generated:")

    for sheet_name in workbook.sheetnames:

        print(f" - {sheet_name}")

    print(f"\nTotal jobs exported: {len(jobs)}")

    print(f"\nReport saved to:\n{output_path}")

    print("\nExcel export completed successfully!")

    print("=" * 60)


if __name__ == "__main__":

    main()
