"""Read-side helpers that shape library records for the app's screens."""

from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel
from sqlmodel import Session, select

from .config import Settings
from .deities import BY_WORK, FESTIVAL_LINKS, festivals_for
from .library import COLLECTIONS, PassageSummary, StoryLink, list_passages, story_links, visible_works
from .models import (
    Festival,
    FestivalDate,
    Mantra,
    Puja,
    Region,
    SamagriItem,
    Source,
    Step,
    VariantSamagri,
    visible_statuses,
)
from .retrieval import best_variant
from .traditions import Script, TraditionProfile, festival_applies


class PujaSummary(BaseModel):
    id: str
    name: str
    deity: Optional[str]
    occasion: Optional[str]
    version: str


class MantraOut(BaseModel):
    name: str
    verse: Optional[str]  # in the user's chosen script; None for "english"
    meaning: str
    audio_url: Optional[str]


class StepOut(BaseModel):
    order: int
    title: str
    instruction: str
    duration_minutes: Optional[int]
    tips: Optional[str]
    mantra: Optional[MantraOut]


class SamagriOut(BaseModel):
    id: str
    name: str
    telugu_name: Optional[str]
    quantity: Optional[str]
    substitutes: Optional[str]
    where_to_buy: Optional[str]
    safety_note: Optional[str]


class PujaSession(BaseModel):
    puja_id: str
    name: str
    version: str
    meaning: str
    source: str
    review_status: str
    samagri: list[SamagriOut]
    steps: list[StepOut]


class FestivalOut(BaseModel):
    id: str
    name: str
    lunar_month: Optional[str]
    when: Optional[str]
    description: str
    linked_puja_ids: list[str]
    deities: list[str] = []  # deity collections in Learn
    stories: list[StoryLink] = []  # the stories behind the festival


def _festival_links(session: Session, settings: Settings, festival_id: str, works: set[str]):
    deities, ids = FESTIVAL_LINKS.get(festival_id, ((), ()))
    return [d for d in deities if d in works], story_links(session, settings, ids)


def _region_live(session: Session, region_id: str) -> bool:
    region = session.get(Region, region_id)
    return bool(region and region.is_live)


def list_pujas(session: Session, profile: TraditionProfile, settings: Settings) -> list[PujaSummary]:
    if not _region_live(session, profile.region):
        return []
    statuses = visible_statuses(settings)
    out = []
    for puja in session.exec(select(Puja).order_by(Puja.name)).all():
        if puja.status not in statuses:
            continue
        variant = best_variant(session, puja.id, profile, settings)
        if variant is not None:
            out.append(PujaSummary(
                id=puja.id, name=puja.name, deity=puja.deity, occasion=puja.occasion,
                version=variant.title,
            ))
    return out


def _mantra_out(mantra: Mantra, script: Script) -> MantraOut:
    if script == Script.original:
        verse = mantra.original_script or mantra.transliteration
    elif script == Script.english:
        verse = None
    else:
        verse = mantra.transliteration
    return MantraOut(name=mantra.name, verse=verse, meaning=mantra.translation, audio_url=mantra.audio_url)


def get_puja_session(
    session: Session, puja_id: str, profile: TraditionProfile, settings: Settings
) -> Optional[PujaSession]:
    statuses = visible_statuses(settings)
    puja = session.get(Puja, puja_id)
    if puja is None or puja.status not in statuses or not _region_live(session, profile.region):
        return None
    variant = best_variant(session, puja_id, profile, settings)
    if variant is None:
        return None

    steps_out = []
    for step in session.exec(select(Step).where(Step.variant_id == variant.id).order_by(Step.order)).all():
        mantra_out = None
        if step.mantra_id:
            mantra = session.get(Mantra, step.mantra_id)
            if mantra is not None and mantra.status in statuses:
                mantra_out = _mantra_out(mantra, profile.script)
        steps_out.append(StepOut(
            order=step.order, title=step.title, instruction=step.instruction,
            duration_minutes=step.duration_minutes, tips=step.tips, mantra=mantra_out,
        ))

    samagri_out = []
    for link in session.exec(select(VariantSamagri).where(VariantSamagri.variant_id == variant.id)).all():
        item = session.get(SamagriItem, link.item_id)
        if item is None or item.status not in statuses:
            continue
        samagri_out.append(SamagriOut(
            id=item.id, name=item.english_name, telugu_name=item.telugu_name,
            quantity=link.quantity, substitutes=item.us_substitutes,
            where_to_buy=item.where_to_buy, safety_note=item.safety_note,
        ))

    source = session.get(Source, variant.source_id or puja.source_id or "")
    return PujaSession(
        puja_id=puja.id, name=puja.name, version=variant.title, meaning=puja.meaning,
        source=source.title if source else "Unknown source",
        review_status=variant.status.value, samagri=samagri_out, steps=steps_out,
    )


def list_festivals(session: Session, profile: TraditionProfile, settings: Settings) -> list[FestivalOut]:
    if not _region_live(session, profile.region):
        return []
    statuses = visible_statuses(settings)
    works = visible_works(session, settings)
    out = []
    for fest in session.exec(select(Festival).order_by(Festival.name)).all():
        if fest.status in statuses and festival_applies(profile, fest.regions, fest.sub_regions):
            deities, stories = _festival_links(session, settings, fest.id, works)
            out.append(FestivalOut(
                id=fest.id, name=fest.name, lunar_month=fest.lunar_month, when=fest.tithi_rule,
                description=fest.description, linked_puja_ids=fest.linked_puja_ids,
                deities=deities, stories=stories,
            ))
    return out


class CalendarEntry(BaseModel):
    date: str  # YYYY-MM-DD
    end_date: Optional[str]
    festival_id: str
    name: str
    label: Optional[str]
    note: Optional[str]
    lunar_month: Optional[str]
    when: Optional[str]
    description: str
    linked_puja_ids: list[str]
    deities: list[str] = []
    stories: list[StoryLink] = []


def festival_calendar(
    session: Session, profile: TraditionProfile, settings: Settings, start: date, end: date
) -> list[CalendarEntry]:
    """Festival days between start and end (inclusive) for this tradition, in date order."""
    if not _region_live(session, profile.region):
        return []
    statuses = visible_statuses(settings)
    festivals = {
        f.id: f for f in session.exec(select(Festival)).all()
        if f.status in statuses and festival_applies(profile, f.regions, f.sub_regions)
    }
    works = visible_works(session, settings)
    links: dict[str, tuple[list[str], list[StoryLink]]] = {}
    out = []
    for d in session.exec(select(FestivalDate).order_by(FestivalDate.starts_on)).all():
        fest = festivals.get(d.festival_id)
        last = d.ends_on or d.starts_on
        if fest is None or d.status not in statuses or last < start or d.starts_on > end:
            continue
        if fest.id not in links:
            links[fest.id] = _festival_links(session, settings, fest.id, works)
        deities, stories = links[fest.id]
        out.append(CalendarEntry(
            date=d.starts_on.isoformat(), end_date=d.ends_on.isoformat() if d.ends_on else None,
            festival_id=fest.id, name=fest.name, label=d.label, note=d.note, lunar_month=fest.lunar_month,
            when=fest.tithi_rule, description=fest.description, linked_puja_ids=fest.linked_puja_ids,
            deities=deities, stories=stories,
        ))
    return out


# --- A collection's page in Learn (deities get links to stories, pujas and festivals) ---


class PujaLink(BaseModel):
    id: str
    name: str


class FestivalLink(BaseModel):
    id: str
    name: str
    next_date: Optional[str]  # YYYY-MM-DD of the next time it falls, if the calendar has it


class CollectionDetail(BaseModel):
    work: str
    group: str
    description: str
    telugu_name: Optional[str]
    also_known_as: Optional[str]
    passages: list[PassageSummary]
    related: list[StoryLink]
    pujas: list[PujaLink]
    festivals: list[FestivalLink]


def collection_detail(
    session: Session, profile: TraditionProfile, settings: Settings, work: str, today: date
) -> Optional[CollectionDetail]:
    passages = list_passages(session, settings, work)
    if not passages:
        return None
    deity = BY_WORK.get(work)
    if deity is None:
        return CollectionDetail(work=work, group="text", description=dict(COLLECTIONS).get(work, ""),
                                telugu_name=None, also_known_as=None, passages=passages, related=[], pujas=[],
                                festivals=[])

    available = {p.id: p.name for p in list_pujas(session, profile, settings)}
    pujas = [PujaLink(id=pid, name=available[pid]) for pid in deity.pujas if pid in available]

    statuses = visible_statuses(settings)
    festival_ids = festivals_for(work)
    upcoming: dict[str, str] = {}
    for entry in festival_calendar(session, profile, settings, today, date(today.year + 2, today.month, 1)):
        upcoming.setdefault(entry.festival_id, entry.date)
    festivals = []
    for fid in festival_ids:
        fest = session.get(Festival, fid)
        if fest and fest.status in statuses and festival_applies(profile, fest.regions, fest.sub_regions):
            festivals.append(FestivalLink(id=fid, name=fest.name, next_date=upcoming.get(fid)))
    festivals.sort(key=lambda f: (f.next_date is None, f.next_date or ""))

    return CollectionDetail(
        work=work, group="deity", description=deity.blurb, telugu_name=deity.telugu,
        also_known_as=deity.also, passages=passages,
        related=story_links(session, settings, deity.related), pujas=pujas, festivals=festivals,
    )
