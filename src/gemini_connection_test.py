
import os
import time
import argparse

from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import errors


# ==========================================
# LOAD CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("GEMINI_API_KEY")


# ==========================================
# MAIN PROGRAM
# ==========================================

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--model",
        default=None,
        help="Optional model for generation test"
    )

    args = parser.parse_args()

    print("=" * 60)
    print("AI JOB SEARCH - GEMINI CONNECTION TEST")
    print("=" * 60)

    if not API_KEY:

        raise SystemExit(
            "GEMINI_API_KEY missing from .env"
        )

    print("API key loaded successfully!")

    client = genai.Client(
        api_key=API_KEY,
        vertexai=False
    )

    try:

        # ==================================
        # LIST AVAILABLE MODELS
        # ==================================

        print("\nConnecting to Gemini API...")

        models = []

        start_time = time.perf_counter()

        for model in client.models.list():

            actions = model.supported_actions or []

            if "generateContent" in actions:

                name = model.name or ""

                models.append(
                    name.removeprefix("models/")
                )

        elapsed = time.perf_counter() - start_time

        print("Gemini connection successful!")

        print(
            f"Connection time: {elapsed:.2f} seconds"
        )

        print("\nAVAILABLE TEXT GENERATION MODELS")

        print("-" * 60)

        for number, name in enumerate(
            sorted(set(models)),
            start=1
        ):

            print(f"{number}. {name}")

        print(
            "\nTotal models:",
            len(set(models))
        )

        # ==================================
        # OPTIONAL GENERATION TEST
        # ==================================

        if args.model:

            print("\nGENERATION TEST")

            print("Selected model:", args.model)

            start_time = time.perf_counter()

            response = client.models.generate_content(
                model=args.model,
                contents=(
                    "What is the difference between "
                    "battery State of Health and "
                    "State of Charge? "
                    "Explain in two short sentences."
                )
            )

            duration = time.perf_counter() - start_time

            print("\nAI RESPONSE:")

            print(response.text)

            print(
                f"\nResponse time: "
                f"{duration:.2f} seconds"
            )

            print("Generation test completed!")

        else:

            print(
                "\nModel listing completed."
            )

            print(
                "No text generation request was sent."
            )

        print("\nGemini connection test passed!")

    except errors.APIError as error:

        status = getattr(error, "code", "Unknown")

        print("\nGemini API request failed.")

        print("Error code:", status)

        if status == 400:

            print("Check API configuration.")

        elif status == 401:

            print("Authentication failed.")

        elif status == 403:

            print("Access denied. Check project eligibility.")

        elif status == 404:

            print("Model unavailable or not found.")

        elif status == 429:

            print("Free quota or rate limit exceeded.")

        elif status == 503:

            print("Gemini service temporarily unavailable.")

        raise SystemExit(1)

    finally:

        client.close()

    print("=" * 60)


if __name__ == "__main__":

    main()
