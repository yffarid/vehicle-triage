import json
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import ValidationError

try:  # works when imported as part of the package (Streamlit) ...
    from .models import TriageResult
    from .rules import is_safety_urgent
except ImportError:  # ... and when this file is run directly
    from vehicle_triage.models import TriageResult
    from vehicle_triage.rules import is_safety_urgent

# classify.py is at <project root>/src/vehicle_triage/classify.py
PROJECT_ROOT = Path(__file__).resolve().parents[2]
# Preferred location is <project root>/.env; the folder above it and a ".env.txt"
# (Notepad adds .txt by mistake) are accepted as fallbacks.
ENV_CANDIDATES = [
    Path(PROJECT_ROOT) / ".env",
    Path(PROJECT_ROOT) / ".env.txt",
    Path(PROJECT_ROOT).parent / ".env",
    Path(PROJECT_ROOT).parent / ".env.txt",
]
ENV_PATH = next((c for c in ENV_CANDIDATES if c.exists()), ENV_CANDIDATES[0])
load_dotenv(ENV_PATH, override=True)


def _read_env_file() -> dict:
    """Read .env ourselves so Windows encodings (UTF-8 with BOM, UTF-16) still work.

    Returns {name: value}. A BOM or UTF-16 file makes load_dotenv miss the first key.
    """
    found = {}
    if not ENV_PATH.exists():
        return found
    for encoding in ("utf-8-sig", "utf-16"):
        try:
            text = ENV_PATH.read_text(encoding=encoding)
        except (UnicodeError, OSError):
            continue
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            if line.startswith("export "):
                line = line[len("export "):]
            name, value = line.split("=", 1)
            found[name.strip()] = value.strip().strip('"').strip("'")
        if found:
            break
    return found


_ENV_VALUES = _read_env_file()
for _name, _value in _ENV_VALUES.items():
    if _value:
        os.environ[_name] = _value

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

# Paths used by main() only (the Streamlit page does not use them).
INPUT_FILE = (
    "data/Overnight_Fault_Message_Batch__16_November_2026_.csv"
)

OUTPUT_FILE = (
    "categorized overnight messages.xlsx"
)

_client = None


def get_client() -> OpenAI:
    """Build the OpenRouter client on first use, so a missing key gives a clear error."""
    global _client
    if _client is None:
        if not OPENROUTER_API_KEY:
            raise ValueError(
                f"OPENROUTER_API_KEY not found. Looked for a .env file in: "
                f"{[str(c) for c in ENV_CANDIDATES]} "
                f"(using {ENV_PATH}, exists: {ENV_PATH.exists()}; "
                f"variable names found in it: {sorted(_ENV_VALUES) or 'none'}). "
                f"The file must be named exactly .env and contain a line "
                f"OPENROUTER_API_KEY=your_key"
            )
        _client = OpenAI(api_key=OPENROUTER_API_KEY, base_url=OPENROUTER_BASE_URL)
    return _client


OPENROUTER_MODEL = os.getenv(
    "OPENROUTER_MODEL",
    "openrouter/free",
)


def is_cut_off_message(text: str) -> bool:
    text = str(text).strip().lower()

    if len(text) < 40:
        return True

    cut_off_markers = [
        "call dropped",
        "cut off",
        "owner is",
        "owner would like",
        "asked whether",
        "and the",
        "on the",
        "because the",
    ]

    return any(
        text.endswith(marker)
        for marker in cut_off_markers
    )


def classify_with_openrouter(
    message_text: str,
) -> TriageResult:

    prompt = f"""
You are classifying vehicle fault messages.

Return ONLY valid JSON.

Example:

{{
  "urgency_tag": "soon",
  "fix_path": "checkup_arranged"
}}

Allowed urgency_tag values:

- safety_urgent
- soon
- routine

Allowed fix_path values:

- car_inspection_at_home
- checkup_arranged
- self_handbook_utilised
- service_if_issue_persisting

Rules:

safety_urgent
- braking concerns
- ABS issues
- steering issues
- stability control concerns
- anything unsafe to drive

Fix path:
car_inspection_at_home

soon
- charging issues
- HVAC issues
- heating issues
- visibility issues
- wiper issues
- range concerns
- issues affecting daily usability

Fix path:
checkup_arranged

routine
- login problems
- settings issues
- app issues
- account issues
- cosmetic concerns
- minor noises
- minor rattles

Routine fix path guidance:

self_handbook_utilised
- account help
- app help
- login help
- settings guidance
- information requests

service_if_issue_persisting
- rattles
- noises
- cabin concerns
- minor physical issues
- monitor-first type issues

Message:

{message_text}
"""

    response = get_client().chat.completions.create(
        model=OPENROUTER_MODEL,
        messages=[
            {
                "role": "user",
                "content": prompt,
            }
        ],
        temperature=0,
    )

    content = (
        response
        .choices[0]
        .message
        .content
        .strip()
    )

    parsed = json.loads(content)

    return TriageResult.triage(
        text=message_text,
        urgency_tag=parsed["urgency_tag"],
        fix_path=parsed["fix_path"],
    )


def classify_with_retry(
    message_text: str,
) -> TriageResult:

    try:
        return classify_with_openrouter(
            message_text
        )

    except Exception as first_error:

        print(
            f"Retrying classification: "
            f"{first_error}"
        )

        return classify_with_openrouter(
            message_text
        )


def main():

    if not OPENROUTER_API_KEY:
        raise ValueError(
            "OPENROUTER_API_KEY missing from .env"
        )

    df = pd.read_csv(INPUT_FILE)

    results = []

    for _, row in df.iterrows():

        message_id = row["message_id"]

        alert_code = str(
            row.get(
                "vehicle_alert_code",
                "",
            )
        )

        message_text = str(
            row.get(
                "message_text",
                "",
            )
        )

        needs_review = is_cut_off_message(
            message_text
        )

        try:

            if is_safety_urgent(
                alert_code,
                message_text,
            ):

                classification = (
                    TriageResult.triage(
                        code=alert_code,
                        text=message_text,
                    )
                )

            else:

                classification = (
                    classify_with_retry(
                        message_text
                    )
                )

            results.append(
                {
                    "message_id": message_id,
                    "urgency_tag":
                        classification
                        .urgency_tag
                        .value,
                    "fix_path":
                        classification
                        .fix_path
                        .value,
                    "needs_review":
                        needs_review,
                }
            )

        except (
            ValidationError,
            json.JSONDecodeError,
            Exception,
        ) as error:

            print(
                f"Classification failed for "
                f"{message_id}: {error}"
            )

            if is_safety_urgent(
                alert_code,
                message_text,
            ):

                fallback_urgency = (
                    "safety_urgent"
                )

                fallback_fix_path = (
                    "car_inspection_at_home"
                )

            else:

                fallback_urgency = (
                    "soon"
                )

                fallback_fix_path = (
                    "checkup_arranged"
                )

            results.append(
                {
                    "message_id": message_id,
                    "urgency_tag":
                        fallback_urgency,
                    "fix_path":
                        fallback_fix_path,
                    "needs_review": True,
                }
            )

    output_df = pd.DataFrame(
        results
    )

    output_df.to_excel(
        OUTPUT_FILE,
        index=False,
    )

    print(
        f"Created {OUTPUT_FILE}"
    )


if __name__ == "__main__":
    main()