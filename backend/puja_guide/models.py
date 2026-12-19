"""Database tables for the knowledge base and the app's operational data.

Every content record carries a source, a review status and who reviewed it.
Only records whose status is visible (see ``visible_statuses``) ever reach users.
"""

from __future__ import annotations

from datetime import date as Date
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from sqlalchemy import JSON, Column, UniqueConstraint
from sqlmodel import Field, SQLModel

from .config import Settings


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ReviewStatus(str, Enum):
    draft = "draft"  # written, not yet checked
    priest_reviewed = "priest_reviewed"  # a priest approved it, not yet published
    live = "live"  # published to users


def visible_statuses(settings: Settings) -> set[ReviewStatus]:
    if settings.allow_draft_content:
        return {ReviewStatus.draft, ReviewStatus.priest_reviewed, ReviewStatus.live}
    return {ReviewStatus.live}


class ReviewFields(SQLModel):
    """Fields shared by every content record."""

    status: ReviewStatus = Field(default=ReviewStatus.draft, index=True)
    source_id: Optional[str] = Field(default=None, foreign_key="source.id")
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[datetime] = None


# --- Reference tables -------------------------------------------------------


class Source(SQLModel, table=True):
    id: str = Field(primary_key=True)
    title: str
    author: Optional[str] = None
    licence: str  # e.g. "public domain", "licensed", "own content (priest-written)"
    url: Optional[str] = None
    notes: Optional[str] = None


class Region(SQLModel, table=True):
    """A tradition the selector offers. Only regions with is_live=True serve content."""

    id: str = Field(primary_key=True)  # "telugu", "gujarati", ...
    name: str
    is_live: bool = False
    sub_regions: list[str] = Field(default_factory=list, sa_column=Column(JSON))


# --- Content tables ---------------------------------------------------------


class Puja(ReviewFields, table=True):
    id: str = Field(primary_key=True)  # slug, e.g. "daily-puja"
    name: str
    deity: Optional[str] = None
    occasion: Optional[str] = None
    meaning: str = ""  # the one-minute "why we do this"


class PujaVariant(ReviewFields, table=True):
    """One tradition's version of a puja. None in sub_region/sampradaya = applies to all."""

    id: Optional[int] = Field(default=None, primary_key=True)
    puja_id: str = Field(foreign_key="puja.id", index=True)
    region: str = Field(foreign_key="region.id", index=True)
    sub_region: Optional[str] = None
    sampradaya: Optional[str] = None
    title: str


class Mantra(ReviewFields, table=True):
    id: str = Field(primary_key=True)
    name: str
    original_script: str = ""  # Devanagari or Telugu script
    transliteration: str = ""  # easy-to-read Latin letters
    translation: str = ""
    audio_url: Optional[str] = None


class Step(SQLModel, table=True):
    """A step inside a puja variant. Reviewed together with its variant."""

    id: Optional[int] = Field(default=None, primary_key=True)
    variant_id: int = Field(foreign_key="pujavariant.id", index=True)
    order: int
    title: str
    instruction: str
    mantra_id: Optional[str] = Field(default=None, foreign_key="mantra.id")
    duration_minutes: Optional[int] = None
    tips: Optional[str] = None


class SamagriItem(ReviewFields, table=True):
    id: str = Field(primary_key=True)
    english_name: str
    telugu_name: Optional[str] = None
    us_substitutes: Optional[str] = None
    where_to_buy: Optional[str] = None
    safety_note: Optional[str] = None


class VariantSamagri(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    variant_id: int = Field(foreign_key="pujavariant.id", index=True)
    item_id: str = Field(foreign_key="samagriitem.id")
    quantity: Optional[str] = None
    note: Optional[str] = None


class Festival(ReviewFields, table=True):
    id: str = Field(primary_key=True)
    name: str
    lunar_month: Optional[str] = None  # amanta month name, e.g. "Ashada"
    tithi_rule: Optional[str] = None  # e.g. "Chaitra shukla pratipada"
    description: str = ""
    regions: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    sub_regions: list[str] = Field(default_factory=list, sa_column=Column(JSON))  # empty = all
    linked_puja_ids: list[str] = Field(default_factory=list, sa_column=Column(JSON))


class FestivalDate(ReviewFields, table=True):
    """When a festival falls in a particular year (dates as observed in India unless the note says otherwise)."""

    id: Optional[int] = Field(default=None, primary_key=True)
    festival_id: str = Field(foreign_key="festival.id", index=True)
    starts_on: Date = Field(index=True)
    ends_on: Optional[Date] = None  # for festivals that run several days, e.g. Navaratri
    label: Optional[str] = None  # shown instead of the festival name, e.g. "Bhogi" or "Durgashtami"
    note: Optional[str] = None  # e.g. "US calendars show 30 May."


class ScripturePassage(ReviewFields, table=True):
    id: str = Field(primary_key=True)  # e.g. "gita-2-47"
    work: str
    reference: str
    original_text: str = ""
    transliteration: str = ""
    translation: str = ""
    translator: Optional[str] = None


# --- Operational tables -----------------------------------------------------


class ReviewKind(str, Enum):
    gap = "gap"  # the AI found no verified answer
    report = "report"  # a user flagged an answer


class ReviewItemStatus(str, Enum):
    open = "open"
    resolved = "resolved"


class ReviewItem(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    kind: ReviewKind = Field(index=True)
    status: ReviewItemStatus = Field(default=ReviewItemStatus.open, index=True)
    question: str
    region: Optional[str] = None
    sub_region: Optional[str] = None
    sampradaya: Optional[str] = None
    answer_text: Optional[str] = None
    citations: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    user_note: Optional[str] = None
    created_at: datetime = Field(default_factory=utcnow)
    resolved_by: Optional[str] = None
    resolution_note: Optional[str] = None


class WaitlistSignup(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("email", "region"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(index=True)
    region: str = Field(index=True)
    created_at: datetime = Field(default_factory=utcnow)


# --- Beta tables --------------------------------------------------------------


class AskUsage(SQLModel, table=True):
    """Questions asked per invite code per day (UTC), for the daily limits."""

    __table_args__ = (UniqueConstraint("tester", "day"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    tester: str = Field(index=True)  # the invite code, or "local" when codes are off
    day: str = Field(index=True)  # "YYYY-MM-DD"
    count: int = 0


class Event(SQLModel, table=True):
    """Usage events for the beta metrics (pujas started/finished, questions)."""

    id: Optional[int] = Field(default=None, primary_key=True)
    tester: str = Field(index=True)
    kind: str = Field(index=True)  # "puja_started", "puja_completed", "ask"
    puja_id: Optional[str] = None
    detail: Optional[str] = None  # e.g. the ask status
    created_at: datetime = Field(default_factory=utcnow, index=True)


class Feedback(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    tester: str = Field(index=True)
    rating: Optional[int] = None  # 1-5
    message: str = ""
    created_at: datetime = Field(default_factory=utcnow)
