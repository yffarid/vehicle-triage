import pytest

from vehicle_triage.rules import find_safety_keywords, is_safety_code, is_safety_urgent

ALL_CODES = ["ABS_w002", "BRK_w003", "BRK_a001", "ESP_w003", "EPAS_w202", "EPAS_a191"]


@pytest.mark.parametrize("code", ALL_CODES)
def test_every_safety_code_is_flagged(code):
    assert is_safety_code(code)
    assert is_safety_code(code.upper())  # case-insensitive


@pytest.mark.parametrize("code", ["XYZ_w001", "", None])
def test_other_codes_not_flagged(code):
    assert not is_safety_code(code)


@pytest.mark.parametrize(
    "text",
    [
        "my brakes feel soft",
        "Warning light is on",
        "pedals feel spongy",
        "ABS keeps cutting in",
        "steering wheel locking up",
        "it grinds when I stop",
        "the car skids on wet roads",
        "was skidding yesterday",
    ],
)
def test_safety_keywords_flagged(text):
    assert is_safety_urgent(text=text)


@pytest.mark.parametrize(
    "text", ["service reminder", "wipers are streaky", "absolutely fine, just a oil change"]
)
def test_innocent_text_not_flagged(text):
    assert not find_safety_keywords(text)
