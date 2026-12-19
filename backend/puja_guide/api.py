"""HTTP API for the mobile app and the priest review dashboard.

Run locally:  uvicorn puja_guide.api:app --reload
Docs:         http://127.0.0.1:8000/docs
"""

from __future__ import annotations

import logging
import re
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from . import beta, content, library
from .answer import AskRequest, AskResponse, ask
from .config import Settings, get_settings
from .db import get_engine, get_session, init_db
from .llm import LLMClient, make_client
from .models import (
    Feedback,
    Festival,
    Mantra,
    Puja,
    PujaVariant,
    Region,
    ReviewItem,
    ReviewItemStatus,
    ReviewKind,
    ReviewStatus,
    SamagriItem,
    ScripturePassage,
    WaitlistSignup,
)
from .my_sources import merge_folder
from .seed import load_file, replace_content
from .traditions import Script, TraditionProfile

logger = logging.getLogger("puja_guide")
BACKEND_DIR = Path(__file__).resolve().parent.parent


def _load_content_on_start(settings: Settings) -> None:
    if not settings.content_file:
        return
    path = Path(settings.content_file)
    if not path.is_absolute() and not path.exists():
        path = BACKEND_DIR / path
    data = load_file(path)
    folder = Path(settings.my_sources_dir)
    if not folder.is_absolute():
        folder = BACKEND_DIR / folder
    data, problems = merge_folder(data, folder)
    for problem in problems:
        logger.warning("my_sources: %s", problem)
    replace_content(data, get_engine())
    logger.warning("Loaded content from %s (plus %s)", path, folder)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    _load_content_on_start(get_settings())
    yield


app = FastAPI(title="Puja Guide API", version="0.2.0", lifespan=lifespan)

# Lets the web version of the app (a different origin) call this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-Review-Key", "X-Invite-Code"],
)

SessionDep = Annotated[Session, Depends(get_session)]


def settings_dep() -> Settings:
    return get_settings()


@lru_cache
def _cached_client(provider: str, model: str) -> LLMClient:
    return make_client(get_settings())


def llm_dep(settings: Annotated[Settings, Depends(settings_dep)]) -> LLMClient:
    return _cached_client(settings.llm_provider, settings.llm_model)


SettingsDep = Annotated[Settings, Depends(settings_dep)]
ClientDep = Annotated[LLMClient, Depends(llm_dep)]


def tester_dep(settings: SettingsDep, x_invite_code: Annotated[Optional[str], Header()] = None) -> str:
    """Who is using the app: their invite code. 401 if invite codes are on and it's wrong."""
    return beta.resolve_tester(settings, x_invite_code)


TesterDep = Annotated[str, Depends(tester_dep)]


def profile_dep(
    region: str = "telugu",
    sub_region: Optional[str] = None,
    sampradaya: Optional[str] = None,
    script: Script = Script.transliteration,
) -> TraditionProfile:
    return TraditionProfile(region=region, sub_region=sub_region, sampradaya=sampradaya, script=script)


ProfileDep = Annotated[TraditionProfile, Depends(profile_dep)]


def require_reviewer(
    settings: SettingsDep, x_review_key: Annotated[Optional[str], Header()] = None
) -> None:
    if settings.review_api_key and x_review_key != settings.review_api_key:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing or wrong X-Review-Key.")


# --- Open endpoints -----------------------------------------------------------


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/config")
def config(settings: SettingsDep) -> dict:
    """What the app needs to know before anything else."""
    return {"invite_required": bool(settings.invite_codes), "ask_daily_limit": settings.ask_daily_limit}


@app.get("/invite/check")
def invite_check(tester: TesterDep) -> dict:
    return {"ok": True, "tester": tester}


# --- App endpoints (need an invite code when codes are on) ---------------------


@app.get("/regions", response_model=list[Region])
def regions(session: SessionDep, _: TesterDep):
    """Traditions for the selector. is_live=False ones show as 'coming soon'."""
    return session.exec(select(Region).order_by(Region.is_live.desc(), Region.name)).all()


@app.get("/pujas", response_model=list[content.PujaSummary])
def pujas(session: SessionDep, settings: SettingsDep, profile: ProfileDep, _: TesterDep):
    return content.list_pujas(session, profile, settings)


@app.get("/pujas/{puja_id}/session", response_model=content.PujaSession)
def puja_session(puja_id: str, session: SessionDep, settings: SettingsDep, profile: ProfileDep, _: TesterDep):
    result = content.get_puja_session(session, puja_id, profile, settings)
    if result is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No reviewed version of this puja for your tradition yet.")
    return result


@app.get("/festivals/calendar", response_model=list[content.CalendarEntry])
def festival_calendar(
    session: SessionDep, settings: SettingsDep, profile: ProfileDep, _: TesterDep,
    start: Optional[date] = None, end: Optional[date] = None,
):
    start = start or date.today().replace(day=1)
    end = end or start + timedelta(days=400)
    return content.festival_calendar(session, profile, settings, start, end)


@app.get("/festivals", response_model=list[content.FestivalOut])
def festivals(session: SessionDep, settings: SettingsDep, profile: ProfileDep, _: TesterDep):
    return content.list_festivals(session, profile, settings)


@app.get("/library", response_model=list[library.CollectionOut])
def library_collections(session: SessionDep, settings: SettingsDep, _: TesterDep):
    return library.list_collections(session, settings)


@app.get("/library/collections/{work}", response_model=content.CollectionDetail)
def library_collection(work: str, session: SessionDep, settings: SettingsDep, profile: ProfileDep, _: TesterDep):
    """One collection's page: its entries, and for a deity, stories elsewhere, pujas and festivals."""
    detail = content.collection_detail(session, profile, settings, work, date.today())
    if detail is None:
        raise HTTPException(404, "Collection not found")
    return detail


@app.get("/library/passages", response_model=list[library.PassageSummary])
def library_passages(session: SessionDep, settings: SettingsDep, _: TesterDep, work: str, q: Optional[str] = None):
    return library.list_passages(session, settings, work, q)


@app.get("/library/passages/{passage_id}", response_model=library.PassageOut)
def library_passage(passage_id: str, session: SessionDep, settings: SettingsDep, _: TesterDep):
    passage = library.get_passage(session, settings, passage_id)
    if passage is None:
        raise HTTPException(404, "Passage not found")
    return passage


@app.post("/ask", response_model=AskResponse)
def ask_endpoint(
    request: AskRequest, session: SessionDep, settings: SettingsDep, client: ClientDep, tester: TesterDep
):
    beta.count_ask(session, tester, settings)  # 429 when over the daily limits
    result = ask(session, request, settings, client)
    beta.record_event(session, tester, "ask", puja_id=request.puja_id, detail=result.status.value)
    return result


class ReportIn(BaseModel):
    question: str = Field(max_length=1000)
    answer_text: str = Field(max_length=5000)
    citations: list[str] = []
    note: Optional[str] = Field(default=None, max_length=1000)
    profile: TraditionProfile = Field(default_factory=TraditionProfile)


@app.post("/report", status_code=status.HTTP_201_CREATED)
def report(body: ReportIn, session: SessionDep, tester: TesterDep) -> dict:
    """The 'Report a problem' button under every answer."""
    item = ReviewItem(
        kind=ReviewKind.report, question=body.question, answer_text=body.answer_text,
        citations=body.citations, user_note=f"[{tester}] {body.note or ''}".strip(),
        region=body.profile.region, sub_region=body.profile.sub_region, sampradaya=body.profile.sampradaya,
    )
    session.add(item)
    session.commit()
    session.refresh(item)
    return {"review_item_id": item.id}


class EventIn(BaseModel):
    kind: str
    puja_id: Optional[str] = Field(default=None, max_length=100)


@app.post("/events", status_code=status.HTTP_201_CREATED)
def event(body: EventIn, session: SessionDep, tester: TesterDep) -> dict:
    if body.kind not in beta.EVENT_KINDS:
        raise HTTPException(422, f"kind must be one of {sorted(beta.EVENT_KINDS)}")
    beta.record_event(session, tester, body.kind, puja_id=body.puja_id)
    return {"ok": True}


class FeedbackIn(BaseModel):
    rating: Optional[int] = Field(default=None, ge=1, le=5)
    message: str = Field(default="", max_length=2000)


@app.post("/feedback", status_code=status.HTTP_201_CREATED)
def feedback(body: FeedbackIn, session: SessionDep, tester: TesterDep) -> dict:
    if body.rating is None and not body.message.strip():
        raise HTTPException(422, "Add a rating or a message.")
    session.add(Feedback(tester=tester, rating=body.rating, message=body.message.strip()))
    session.commit()
    return {"ok": True}


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class WaitlistIn(BaseModel):
    email: str = Field(max_length=254)
    region: str = Field(max_length=50)

    @field_validator("email")
    @classmethod
    def _valid_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not EMAIL_RE.match(value):
            raise ValueError("Enter a valid email address.")
        return value


@app.post("/waitlist", status_code=status.HTTP_201_CREATED)
def join_waitlist(body: WaitlistIn, session: SessionDep, _: TesterDep) -> dict:
    if session.get(Region, body.region) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown tradition.")
    session.add(WaitlistSignup(email=body.email, region=body.region))
    try:
        session.commit()
    except IntegrityError:
        session.rollback()  # already signed up; treat as success
    return {"ok": True}


# --- Review endpoints (you and your priests; need X-Review-Key) ----------------

ReviewerDep = Annotated[None, Depends(require_reviewer)]


@app.get("/review/stats")
def review_stats(session: SessionDep, _: ReviewerDep) -> dict:
    """Beta metrics: active and returning testers, pujas finished, questions, ratings."""
    return beta.compute_stats(session)


@app.get("/review/feedback", response_model=list[Feedback])
def review_feedback(session: SessionDep, _: ReviewerDep):
    return session.exec(select(Feedback).order_by(Feedback.created_at.desc())).all()


@app.get("/waitlist/demand")
def waitlist_demand(session: SessionDep, _: ReviewerDep) -> list[dict]:
    """Signups per tradition: decides which tradition gets built next."""
    rows = session.exec(
        select(WaitlistSignup.region, func.count(WaitlistSignup.id))
        .group_by(WaitlistSignup.region)
        .order_by(func.count(WaitlistSignup.id).desc())
    ).all()
    return [{"region": region, "signups": count} for region, count in rows]


@app.get("/review/queue", response_model=list[ReviewItem])
def review_queue(
    session: SessionDep,
    _: ReviewerDep,
    item_status: Annotated[ReviewItemStatus, Query(alias="status")] = ReviewItemStatus.open,
    kind: Optional[ReviewKind] = None,
):
    query = select(ReviewItem).where(ReviewItem.status == item_status)
    if kind is not None:
        query = query.where(ReviewItem.kind == kind)
    return session.exec(query.order_by(ReviewItem.created_at.desc())).all()


class ResolveIn(BaseModel):
    reviewer: str = Field(min_length=1, max_length=100)
    note: Optional[str] = Field(default=None, max_length=2000)


@app.post("/review/items/{item_id}/resolve", response_model=ReviewItem)
def resolve_item(item_id: int, body: ResolveIn, session: SessionDep, _: ReviewerDep):
    item = session.get(ReviewItem, item_id)
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Review item not found.")
    item.status = ReviewItemStatus.resolved
    item.resolved_by = body.reviewer
    item.resolution_note = body.note
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


RECORD_TYPES = {
    "puja": Puja,
    "variant": PujaVariant,
    "mantra": Mantra,
    "samagri": SamagriItem,
    "festival": Festival,
    "scripture": ScripturePassage,
}


class StatusIn(BaseModel):
    status: ReviewStatus
    reviewer: str = Field(min_length=1, max_length=100)


@app.post("/review/records/{record_type}/{record_id}/status")
def set_record_status(record_type: str, record_id: str, body: StatusIn, session: SessionDep, _: ReviewerDep) -> dict:
    """Move a record through draft -> priest_reviewed -> live.

    When CONTENT_FILE is set (production), the content file is reloaded on every
    restart, so set statuses in the content sheet instead; changes here are temporary.
    """
    model = RECORD_TYPES.get(record_type)
    if model is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Unknown record type. Use one of: {', '.join(RECORD_TYPES)}.")
    key = int(record_id) if record_type == "variant" and record_id.isdigit() else record_id
    record = session.get(model, key)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Record not found.")
    record.status = body.status
    record.reviewed_by = body.reviewer
    record.reviewed_at = datetime.now(timezone.utc)
    session.add(record)
    session.commit()
    return {"record_type": record_type, "record_id": record_id, "status": body.status.value}
