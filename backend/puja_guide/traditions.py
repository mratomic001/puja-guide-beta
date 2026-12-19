"""The user's tradition profile and the rules for which content applies to it."""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class Script(str, Enum):
    transliteration = "transliteration"  # English + Latin-letter mantras (default)
    english = "english"  # meanings only
    original = "original"  # Telugu / Devanagari script


class TraditionProfile(BaseModel):
    """What the user picks in onboarding. None means "both" / "not sure"."""

    region: str = "telugu"
    sub_region: Optional[str] = None  # "telangana", "andhra", or None for both
    sampradaya: Optional[str] = None  # "smarta", "vaishnava", "shaiva", or None
    family_customs: str = Field(default="", max_length=1000)
    script: Script = Script.transliteration

    @field_validator("family_customs", mode="before")
    @classmethod
    def _none_is_empty(cls, value):
        return "" if value is None else value


def match_score(
    profile: TraditionProfile,
    region: str,
    sub_region: Optional[str],
    sampradaya: Optional[str],
) -> Optional[int]:
    """How well a piece of content fits the profile.

    Returns None if it does not apply at all, otherwise a specificity score:
    +1 for an exact sub-region match, +1 for an exact sampradaya match.
    Content with sub_region/sampradaya = None applies to everyone in the region.
    """
    if region != profile.region:
        return None
    score = 0
    if sub_region is not None and profile.sub_region is not None:
        if sub_region != profile.sub_region:
            return None
        score += 1
    if sampradaya is not None and profile.sampradaya is not None:
        if sampradaya != profile.sampradaya:
            return None
        score += 1
    return score


def festival_applies(profile: TraditionProfile, regions: list[str], sub_regions: list[str]) -> bool:
    if profile.region not in regions:
        return False
    if not sub_regions or profile.sub_region is None:
        return True
    return profile.sub_region in sub_regions
