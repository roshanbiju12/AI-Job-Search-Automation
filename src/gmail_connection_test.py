
import os
import ssl
import imaplib

from pathlib import Path
from dotenv import load_dotenv


# ==========================================
# LOAD PRIVATE GMAIL CREDENTIALS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

GMAIL_ADDRESS = os.getenv("GMAIL_ADDRESS")

GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")


# ==========================================
# TEST GMAIL CONNECTION
# ==========================================

def main():

    print("=" * 60)
    print("AI JOB SEARCH - GMAIL CONNECTION TEST")
    print("=" * 60)

    if not GMAIL_ADDRESS or not GMAIL_APP_PASSWORD:

        raise SystemExit(
            "Gmail credentials are missing from .env"
        )

    try:

        with imaplib.IMAP4_SSL(
            "imap.gmail.com",
            993,
            ssl_context=ssl.create_default_context(),
            timeout=30
        ) as mail:

            mail.login(
                GMAIL_ADDRESS,
                GMAIL_APP_PASSWORD.replace(" ", "")
            )

            print("Gmail authentication successful!")

            status, data = mail.select(
                "INBOX",
                readonly=True
            )

            if status != "OK":

                raise RuntimeError(
                    "Unable to open Gmail inbox."
                )

            print("Inbox connected successfully!")

            print(
                "Total emails in inbox:",
                int(data[0])
            )

            print("Mailbox access mode: Read-only")

            print("\nGmail connection test passed!")

    except (
        imaplib.IMAP4.error,
        OSError,
        RuntimeError
    ) as error:

        print(f"Gmail connection failed: {error}")

        raise SystemExit(1)

    print("=" * 60)


if __name__ == "__main__":

    main()
