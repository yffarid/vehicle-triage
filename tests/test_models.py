import pytest
from pydantic import ValidationError

from vehicle_triage import FixPath, TriageResult, UrgencyTag


def test_three_tags_four_paths():
    assert len(UrgencyTag) == 3
    assert len(FixPath) == 4


def test_valid_pairs():
    TriageResult(urgency_tag="safety_urgent", fix_path="car_inspection_at_home")
    TriageResult(urgency_tag="soon", fix_path="checkup_arranged")
    TriageResult(urgency_tag="routine", fix_path="self_handbook_utilised")
    TriageResult(urgency_tag="routine", fix_path="service_if_issue_persisting")


def test_unknown_values_rejected():
    with pytest.raises(ValidationError):
        TriageResult(urgency_tag="whenever", fix_path="checkup_arranged")
    with pytest.raises(ValidationError):
        TriageResult(urgency_tag="soon", fix_path="ignore_it")


@pytest.mark.parametrize(
    "tag,path",
    [
        ("safety_urgent", "checkup_arranged"),
        ("soon", "self_handbook_utilised"),
        ("routine", "checkup_arranged"),
        ("routine", "car_inspection_at_home"),
    ],
)
def test_mismatched_pair_rejected(tag, path):
    with pytest.raises(ValidationError):
        TriageResult(urgency_tag=tag, fix_path=path)


@pytest.mark.parametrize("tag", ["soon", "routine"])
def test_safety_code_overrides_any_tag(tag):
    r = TriageResult.triage(code="BRK_a001", urgency_tag=tag)
    assert r.urgency_tag is UrgencyTag.SAFETY_URGENT
    assert r.fix_path is FixPath.CAR_INSPECTION_AT_HOME


def test_keyword_overrides_tag_and_path():
    r = TriageResult.triage(
        text="grinds when I brake", urgency_tag="routine", fix_path="self_handbook_utilised"
    )
    assert r.urgency_tag is UrgencyTag.SAFETY_URGENT


def test_no_safety_signal_keeps_tag():
    r = TriageResult.triage(code="XYZ_w001", text="wipers streaky", urgency_tag="soon")
    assert r.urgency_tag is UrgencyTag.SOON
    assert r.fix_path is FixPath.CHECKUP_ARRANGED
