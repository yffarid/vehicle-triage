"""The two closed sets of values: 3 urgency tags and 4 fix paths."""
from enum import Enum


class UrgencyTag(str, Enum):
    SAFETY_URGENT = "safety_urgent"
    SOON = "soon"
    ROUTINE = "routine"


class FixPath(str, Enum):
    CAR_INSPECTION_AT_HOME = "car_inspection_at_home"
    CHECKUP_ARRANGED = "checkup_arranged"
    # The last two fix paths belong to ROUTINE.
    SELF_HANDBOOK_UTILISED = "self_handbook_utilised"
    SERVICE_IF_ISSUE_PERSISTING = "service_if_issue_persisting"


# Which fix paths are allowed for each tag.
ALLOWED_FIX_PATHS: dict[UrgencyTag, frozenset[FixPath]] = {
    UrgencyTag.SAFETY_URGENT: frozenset({FixPath.CAR_INSPECTION_AT_HOME}),
    UrgencyTag.SOON: frozenset({FixPath.CHECKUP_ARRANGED}),
    UrgencyTag.ROUTINE: frozenset(
        {FixPath.SELF_HANDBOOK_UTILISED, FixPath.SERVICE_IF_ISSUE_PERSISTING}
    ),
}

# Default fix path when only a tag is known.
DEFAULT_FIX_PATH: dict[UrgencyTag, FixPath] = {
    UrgencyTag.SAFETY_URGENT: FixPath.CAR_INSPECTION_AT_HOME,
    UrgencyTag.SOON: FixPath.CHECKUP_ARRANGED,
    UrgencyTag.ROUTINE: FixPath.SELF_HANDBOOK_UTILISED,
}
