
from pathlib import Path
from pypdf import PdfReader


# Define project paths
BASE_DIR = Path(__file__).resolve().parent.parent

CV_PATH = BASE_DIR / "profile" / "CV.pdf"
OUTPUT_PATH = BASE_DIR / "profile" / "cv_text.txt"


def extract_cv_text(pdf_path):
    """Extract text from the CV PDF."""

    if not pdf_path.is_file():
        raise FileNotFoundError(
            f"CV not found: {pdf_path}"
        )

    reader = PdfReader(pdf_path)

    text = "\n".join(
        page.extract_text() or ""
        for page in reader.pages
    )

    return text.strip()


def save_cv_text(text):
    """Save extracted CV text locally."""

    OUTPUT_PATH.write_text(text, encoding="utf-8")


def main():
    print("=" * 50)
    print("AI JOB SEARCH - CV PARSER")
    print("=" * 50)

    cv_text = extract_cv_text(CV_PATH)

    if not cv_text:
        print("Error: No text could be extracted.")
        return

    save_cv_text(cv_text)

    print("\nCV extracted successfully!")
    print(f"Total characters: {len(cv_text)}")
    print(f"Total words: {len(cv_text.split())}")

    print("\nExtracted CV content:")
    print("-" * 50)
    print(cv_text)
    print("-" * 50)

    print(f"\nText saved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
