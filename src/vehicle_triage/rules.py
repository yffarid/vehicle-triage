"""The hidden safety rule. Standard library only.

If the fault code is a safety code OR the free text mentions a safety
keyword, the result is ALWAYS safety_urgent, overriding any other tag.
"""
import re

SAFETY_CODES: dict[str, tuple[str, ...]] = {
    "ABS": ("ABS_w002",),
    "Brakes": ("BRK_w003", "BRK_a001"),
    # ESP = stability control, stops the car sliding sideways
    "Stability control": ("ESP_w003",),
    # EPAS = electric power steering
    "Steering": ("EPAS_w202", "EPAS_a191"),
}

_SAFETY_CODE_SET = frozenset(
    c.casefold() for codes in SAFETY_CODES.values() for c in codes
)

# Stems/variants so "brakes", "braking", "skidded", "grinding" etc. also hit.
# Extend this list as new phrases turn up ("etc.").
SAFETY_KEYWORD_PATTERNS: tuple[str, ...] = (
    r"brak(?:e|es|ing)",
    r"brake\s+warning",
    r"brake\s+fluid",
    r"pedals?",
    r"soft\s+pedal",
    r"spongy\s+pedal",
    r"abs",
    r"steering\s+assist",
    r"steering\s+wheel\s+lock(?:s|ed|ing)?",
    r"steering\s+(?:lock(?:s|ed|ing)?|wheel\s+(?:stuck|jam(?:s|med)?))",
    r"stability\s+warning",
    r"traction\s+warning",
    r"brakes?\s+grind(?:s|ing)?",
    r"skid(?:s|ding|ded)?",
)

_KEYWORD_RE = re.compile(
    r"\b(?:" + "|".join(SAFETY_KEYWORD_PATTERNS) + r")\b", re.IGNORECASE
)


def is_safety_code(code: str | None) -> bool:
    return bool(code) and code.strip().casefold() in _SAFETY_CODE_SET


def find_safety_keywords(text: str | None) -> list[str]:
    if not text:
        return []
    return [m.group(0).lower() for m in _KEYWORD_RE.finditer(text)]


def is_safety_urgent(code: str | None = None, text: str | None = None) -> bool:
    return is_safety_code(code) or bool(find_safety_keywords(text))
