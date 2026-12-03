from __future__ import annotations

from pydantic import BaseModel, ConfigDict, model_validator

from .enums import ALLOWED_FIX_PATHS, DEFAULT_FIX_PATH, FixPath, UrgencyTag
from .rules import is_safety_urgent


class TriageResult(BaseModel):
    """An urgency tag (3 possible values) and its fix path (4 possible values).

    The fix path must belong to the tag:
      safety_urgent -> car_inspection_at_home
      soon          -> checkup_arranged
      routine       -> self_handbook_utilised | service_if_issue_persisting
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    urgency_tag: UrgencyTag
    fix_path: FixPath

    @model_validator(mode="after")
    def _fix_path_matches_tag(self) -> "TriageResult":
        if self.fix_path not in ALLOWED_FIX_PATHS[self.urgency_tag]:
            allowed = sorted(p.value for p in ALLOWED_FIX_PATHS[self.urgency_tag])
            raise ValueError(
                f"fix_path '{self.fix_path.value}' is not valid for urgency_tag "
                f"'{self.urgency_tag.value}'; allowed: {allowed}"
            )
        return self

    @classmethod
    def triage(
        cls,
        *,
        code: str | None = None,
        text: str | None = None,
        urgency_tag: UrgencyTag | str = UrgencyTag.ROUTINE,
        fix_path: FixPath | str | None = None,
    ) -> "TriageResult":
        """Build a result, applying the hidden safety rule first.

        If `code` is a safety code OR `text` contains a safety keyword, the
        result is safety_urgent no matter what tag/fix_path was passed in.
        """
        if is_safety_urgent(code, text):
            tag = UrgencyTag.SAFETY_URGENT
            return cls(urgency_tag=tag, fix_path=DEFAULT_FIX_PATH[tag])

        tag = UrgencyTag(urgency_tag)
        path = FixPath(fix_path) if fix_path is not None else DEFAULT_FIX_PATH[tag]
        return cls(urgency_tag=tag, fix_path=path)
