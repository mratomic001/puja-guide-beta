"""The Learn section: browse scripture, epics and tradition notes by collection."""

from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel
from sqlmodel import Session, select

from .config import Settings
from .deities import BY_WORK, DEITIES
from .models import ScripturePassage, Source, visible_statuses

# Display order and one-line descriptions. Collections not listed here appear after these.
COLLECTIONS: list[tuple[str, str]] = [
    ("Bhagavad Gita", "All 700 verses with Telugu script and plain meanings, plus an overview of each chapter."),
    ("Mahabharata", "The eighteen books in brief and the stories everyone should know."),
    ("Ramayana", "The seven kandas in brief and the best-loved episodes."),
    ("Vedas and Upanishads", "What the Vedas are, the principal Upanishads, and famous verses."),
    ("Bhagavatam and Puranas", "The avatars, Krishna's childhood, Prahlada, Gajendra and more."),
    ("Festival stories", "The stories behind Ugadi, Bonalu, Vinayaka Chavithi, Dasara and other festivals."),
    ("Hindu basics", "Dharma and karma, the deities, the panchangam, daily practice and temple etiquette."),
    ("Life events (samskaras)", "Naming, annaprasana, aksharabhyasam, weddings, housewarmings and more."),
    ("Telugu heritage", "Annamacharya, Tyagaraja, Ramadasu, Pothana, and the great temples."),
]


def natural_key(text: str) -> tuple:
    """Sort 'gita-2-10' after 'gita-2-9' and 'gita-2' before 'gita-2-1'."""
    return tuple((0, int(p)) if p.isdigit() else (1, p) for p in re.findall(r"\d+|\D+", text))


class CollectionOut(BaseModel):
    work: str
    description: str
    count: int
    group: str = "text"  # "deity" for a deity's collection, "text" for scripture and notes
    telugu_name: Optional[str] = None
    also_known_as: Optional[str] = None


class StoryLink(BaseModel):
    """A library entry shown as a link from somewhere else (a deity page or a festival)."""

    id: str
    work: str
    reference: str


class PassageSummary(BaseModel):
    id: str
    reference: str
    preview: str


class PassageOut(BaseModel):
    id: str
    work: str
    reference: str
    original_text: str
    transliteration: str
    meaning: str
    translator: Optional[str]
    source_title: Optional[str]
    source_licence: Optional[str]
    is_draft: bool
    previous_id: Optional[str]
    next_id: Optional[str]


def _visible(session: Session, settings: Settings) -> list[ScripturePassage]:
    statuses = visible_statuses(settings)
    return [p for p in session.exec(select(ScripturePassage)).all() if p.status in statuses]


def _counts(session: Session, settings: Settings) -> dict[str, int]:
    counts: dict[str, int] = {}
    for p in _visible(session, settings):
        counts[p.work] = counts.get(p.work, 0) + 1
    return counts


def _collection(work: str, count: int) -> CollectionOut:
    deity = BY_WORK.get(work)
    if deity:
        return CollectionOut(work=work, description=deity.blurb, count=count, group="deity",
                             telugu_name=deity.telugu, also_known_as=deity.also)
    return CollectionOut(work=work, description=dict(COLLECTIONS).get(work, ""), count=count)


def list_collections(session: Session, settings: Settings) -> list[CollectionOut]:
    """Scripture and notes first (in COLLECTIONS order), then the deities (in DEITIES order)."""
    counts = _counts(session, settings)
    order = {name: i for i, (name, _) in enumerate(COLLECTIONS)}
    order.update({d.work: len(COLLECTIONS) + 1 + i for i, d in enumerate(DEITIES)})
    works = sorted(counts, key=lambda w: (order.get(w, len(COLLECTIONS)), w))
    return [_collection(w, counts[w]) for w in works]


def visible_works(session: Session, settings: Settings) -> set[str]:
    return set(_counts(session, settings))


def story_links(session: Session, settings: Settings, ids: list[str] | tuple[str, ...]) -> list[StoryLink]:
    """Links to the given library entries, in the given order, skipping any not visible."""
    statuses = visible_statuses(settings)
    out = []
    for pid in ids:
        p = session.get(ScripturePassage, pid)
        if p is not None and p.status in statuses:
            out.append(StoryLink(id=p.id, work=p.work, reference=p.reference))
    return out


def _sorted_in(session: Session, settings: Settings, work: str) -> list[ScripturePassage]:
    return sorted((p for p in _visible(session, settings) if p.work == work), key=lambda p: natural_key(p.id))


def list_passages(session: Session, settings: Settings, work: str, q: Optional[str] = None) -> list[PassageSummary]:
    items = _sorted_in(session, settings, work)
    if q:
        needle = q.strip().lower()
        items = [p for p in items if needle in p.reference.lower() or needle in p.translation.lower()]
    return [PassageSummary(id=p.id, reference=p.reference, preview=_preview(p.translation)) for p in items]


def _preview(text: str, limit: int = 110) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rsplit(" ", 1)[0] + "…"


def get_passage(session: Session, settings: Settings, passage_id: str) -> Optional[PassageOut]:
    passage = session.get(ScripturePassage, passage_id)
    if passage is None or passage.status not in visible_statuses(settings):
        return None
    siblings = _sorted_in(session, settings, passage.work)
    ids = [p.id for p in siblings]
    i = ids.index(passage.id)
    source = session.get(Source, passage.source_id) if passage.source_id else None
    return PassageOut(
        id=passage.id, work=passage.work, reference=passage.reference,
        original_text=passage.original_text, transliteration=passage.transliteration,
        meaning=passage.translation, translator=passage.translator,
        source_title=source.title if source else None, source_licence=source.licence if source else None,
        is_draft=passage.status.value != "live",
        previous_id=ids[i - 1] if i > 0 else None,
        next_id=ids[i + 1] if i + 1 < len(ids) else None,
    )
