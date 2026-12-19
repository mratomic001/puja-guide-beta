"""The Ask pipeline: guard the question, retrieve verified records, answer with citations,
check the answer, and send anything unverified to the priest review queue."""

from __future__ import annotations

import base64
import binascii
import logging
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field
from sqlmodel import Session

from .config import Settings
from .guardrails import check_answer, check_question, cited_attachments, cited_numbers
from .llm import NOT_VERIFIED, LLMClient, LLMError, PreparedAttachment

logger = logging.getLogger(__name__)
from .models import Region, ReviewItem, ReviewKind
from .retrieval import Chunk, Retriever
from .traditions import TraditionProfile

NOT_VERIFIED_MESSAGE = (
    "I don't have a verified answer for that yet. Please check with your family priest. "
    "I've flagged your question so our priests can add a reviewed answer."
)


# What people can attach in Ask, with a size limit for each kind (bytes, after decoding).
ATTACHMENT_LIMITS = {
    "image/jpeg": 5_000_000, "image/png": 5_000_000, "image/webp": 5_000_000, "image/gif": 5_000_000,
    "application/pdf": 10_000_000, "text/plain": 300_000, "text/markdown": 300_000,
}
MAX_ATTACHMENTS = 4


class Attachment(BaseModel):
    name: str = Field(default="upload", max_length=200)
    media_type: str = Field(max_length=100)
    data: str = Field(max_length=14_000_000)  # base64


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    attachments: list[Attachment] = Field(default_factory=list, max_length=MAX_ATTACHMENTS)
    profile: TraditionProfile = Field(default_factory=TraditionProfile)
    puja_id: Optional[str] = None  # set when asking mid-puja ("Stuck?" button)
    step_order: Optional[int] = None


class AskStatus(str, Enum):
    answered = "answered"
    not_verified = "not_verified"
    declined = "declined"


class Citation(BaseModel):
    number: int
    title: str
    source_title: str
    licence: str
    record_kind: str
    record_id: str


class AskResponse(BaseModel):
    status: AskStatus
    answer: str
    citations: list[Citation] = []
    review_item_id: Optional[int] = None
    declined_reason: Optional[str] = None


def _log_gap(
    session: Session, request: AskRequest, answer_text: Optional[str] = None, note: Optional[str] = None
) -> ReviewItem:
    item = ReviewItem(
        kind=ReviewKind.gap,
        question=request.question,
        region=request.profile.region,
        sub_region=request.profile.sub_region,
        sampradaya=request.profile.sampradaya,
        answer_text=answer_text,
        user_note=note,
    )
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


def _size(limit: int) -> str:
    return f"{limit // 1_000_000} MB" if limit >= 1_000_000 else f"{limit // 1000} KB"


def prepare_attachments(attachments: list[Attachment]) -> tuple[list[PreparedAttachment], Optional[str]]:
    """Check each upload. Returns (prepared uploads, a friendly problem message or None)."""
    prepared: list[PreparedAttachment] = []
    for i, a in enumerate(attachments, start=1):
        media_type = a.media_type.lower().split(";")[0].strip()
        if media_type == "image/jpg":
            media_type = "image/jpeg"
        limit = ATTACHMENT_LIMITS.get(media_type)
        if limit is None:
            return [], (f"I can read photos (JPEG, PNG, WebP or GIF), PDFs and text files. "
                        f"\"{a.name}\" is a different kind of file, so please send it as one of those.")
        try:
            raw = base64.b64decode(a.data, validate=True)
        except (binascii.Error, ValueError):
            return [], f"\"{a.name}\" didn't upload properly. Please attach it again."
        if len(raw) > limit:
            return [], f"\"{a.name}\" is too large. Files of this kind can be up to {_size(limit)}."
        text = None
        if media_type.startswith("text/"):
            text = raw.decode("utf-8", errors="replace")[:50_000]
        prepared.append(PreparedAttachment(label=f"A{i}", name=a.name, media_type=media_type, data=a.data, text=text))
    return prepared, None


def _not_verified(session: Session, request: AskRequest, **kwargs) -> AskResponse:
    item = _log_gap(session, request, **kwargs)
    return AskResponse(status=AskStatus.not_verified, answer=NOT_VERIFIED_MESSAGE, review_item_id=item.id)


def ask(session: Session, request: AskRequest, settings: Settings, client: LLMClient) -> AskResponse:
    # 1. Guard the question before any retrieval or model call.
    guard = check_question(request.question)
    if not guard.allowed:
        return AskResponse(status=AskStatus.declined, answer=guard.message or "", declined_reason=guard.category)

    # 2. Only launched traditions get answers; the rest point to the waitlist.
    region = session.get(Region, request.profile.region)
    if region is None or not region.is_live:
        name = region.name if region else request.profile.region
        return AskResponse(
            status=AskStatus.declined,
            answer=f"{name} guidance is coming soon. Join the waitlist and we'll let you know when it's ready.",
            declined_reason="tradition_not_live",
        )

    # 3. Check any photos or files the user attached.
    uploads, problem = prepare_attachments(request.attachments)
    if problem:
        return AskResponse(status=AskStatus.declined, answer=problem, declined_reason="attachment_invalid")

    # 4. Retrieve verified records for this tradition. A small model first adds search
    #    keywords (synonyms, Sanskrit terms, verse numbers) so questions in everyday words
    #    still find the right passages. If that fails, search with the question alone.
    extra = ""
    search_terms = getattr(client, "search_terms", None)
    if search_terms is not None:
        try:
            extra = (search_terms(request.question, uploads) if uploads else search_terms(request.question)) or ""
        except Exception as exc:  # never let the helper step block an answer
            logger.warning("Search-term step skipped: %s", exc)
    ranked, current = Retriever(session, settings).search(
        request.question, request.profile, puja_id=request.puja_id, step_order=request.step_order,
        extra_terms=extra,
    )
    has_match = bool(ranked) and ranked[0].score >= settings.min_match_score
    if not has_match and current is None and not uploads:
        return _not_verified(session, request)

    sources: list[Chunk] = ([current] if current else []) + ([r.chunk for r in ranked] if has_match else [])

    # 5. Answer from those sources and the uploads. A failed model call becomes a clear
    #    message instead of a server crash. (In production, consider hiding the
    #    technical detail from users and keeping it in the logs only.)
    try:
        if uploads:
            answer = client.generate(request.question, sources, request.profile, current_step=current,
                                     attachments=uploads)
        else:
            answer = client.generate(request.question, sources, request.profile, current_step=current)
    except LLMError as exc:
        logger.warning("Model call failed: %s", exc)
        return AskResponse(
            status=AskStatus.declined,
            answer=f"Answers aren't available right now. {exc}",
            declined_reason="ai_unavailable",
        )
    except Exception as exc:  # unexpected failure: log it, don't crash the request
        logger.exception("Unexpected error while generating an answer")
        return AskResponse(
            status=AskStatus.declined,
            answer=f"Answers aren't available right now ({type(exc).__name__}). Check the server window for details.",
            declined_reason="ai_unavailable",
        )
    if answer.strip() == NOT_VERIFIED or NOT_VERIFIED in answer:
        return _not_verified(session, request)

    # 6. Check the answer before it reaches the user.
    check = check_answer(answer, len(sources), len(uploads))
    if not check.allowed:
        return _not_verified(session, request, answer_text=answer, note=f"blocked: {check.category}")

    citations = [
        Citation(
            number=n,
            title=sources[n - 1].title,
            source_title=sources[n - 1].source_title,
            licence=sources[n - 1].licence,
            record_kind=sources[n - 1].record_kind,
            record_id=sources[n - 1].record_id,
        )
        for n in sorted(cited_numbers(answer))
    ] + [
        Citation(number=n, title=uploads[n - 1].name, source_title=f"Your {uploads[n - 1].kind}", licence="",
                 record_kind="attachment", record_id=uploads[n - 1].label)
        for n in sorted(cited_attachments(answer))
    ]
    return AskResponse(status=AskStatus.answered, answer=answer, citations=citations)
