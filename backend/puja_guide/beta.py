"""Beta-test helpers: invite codes, daily question limits, usage events and stats."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlmodel import Session, select

from .config import Settings
from .models import AskUsage, Event, Feedback, WaitlistSignup

LOCAL_TESTER = "LOCAL"
EVENT_KINDS = {"puja_started", "puja_completed"}


def today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def resolve_tester(settings: Settings, invite_code: Optional[str]) -> str:
    """Return the tester's ID (their invite code), or raise 401 if codes are on and it's wrong."""
    code = (invite_code or "").strip().upper()
    if not settings.invite_codes:
        return code or LOCAL_TESTER
    if code not in settings.invite_codes:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "That invite code isn't valid. Check it and try again.")
    return code


def count_ask(session: Session, tester: str, settings: Settings) -> None:
    """Enforce the per-tester and overall daily question limits, then count this question."""
    day = today()
    used_by_everyone = session.exec(
        select(func.coalesce(func.sum(AskUsage.count), 0)).where(AskUsage.day == day)
    ).one()
    if used_by_everyone >= settings.ask_global_daily_limit:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "The app has reached today's question limit for the beta. Please try again tomorrow.",
        )
    usage = session.exec(select(AskUsage).where(AskUsage.tester == tester, AskUsage.day == day)).first()
    if usage is None:
        usage = AskUsage(tester=tester, day=day, count=0)
    if usage.count >= settings.ask_daily_limit:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"You've asked {settings.ask_daily_limit} questions today, the daily limit for the beta. "
            "It resets tomorrow.",
        )
    usage.count += 1
    session.add(usage)
    session.commit()


def record_event(
    session: Session, tester: str, kind: str, puja_id: Optional[str] = None, detail: Optional[str] = None
) -> None:
    session.add(Event(tester=tester, kind=kind, puja_id=puja_id, detail=detail))
    session.commit()


def compute_stats(session: Session) -> dict:
    """Numbers that tell you whether the beta is working."""
    events = session.exec(select(Event)).all()
    days_by_tester: dict[str, set[str]] = defaultdict(set)
    kinds: Counter = Counter()
    ask_status: Counter = Counter()
    completed_by_puja: Counter = Counter()
    for e in events:
        days_by_tester[e.tester].add(e.created_at.strftime("%Y-%m-%d"))
        kinds[e.kind] += 1
        if e.kind == "ask" and e.detail:
            ask_status[e.detail] += 1
        if e.kind == "puja_completed" and e.puja_id:
            completed_by_puja[e.puja_id] += 1

    feedback = session.exec(select(Feedback)).all()
    ratings = [f.rating for f in feedback if f.rating]
    waitlist = session.exec(
        select(WaitlistSignup.region, func.count(WaitlistSignup.id)).group_by(WaitlistSignup.region)
    ).all()

    started, completed = kinds["puja_started"], kinds["puja_completed"]
    return {
        "testers_active": len(days_by_tester),
        "testers_returning": sum(1 for days in days_by_tester.values() if len(days) >= 2),
        "pujas_started": started,
        "pujas_completed": completed,
        "completion_rate": round(completed / started, 2) if started else None,
        "pujas_completed_by_puja": dict(completed_by_puja),
        "questions_asked": kinds["ask"],
        "questions_by_result": dict(ask_status),
        "feedback_count": len(feedback),
        "average_rating": round(sum(ratings) / len(ratings), 2) if ratings else None,
        "waitlist_by_tradition": {region: n for region, n in waitlist},
    }
