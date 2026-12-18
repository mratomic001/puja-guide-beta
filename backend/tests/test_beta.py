"""Beta features: invite codes, question limits, events, stats, feedback, content reloads."""

import json
from datetime import timedelta
from pathlib import Path

from conftest import REVIEW_KEY
from sqlmodel import Session, select

from puja_guide import api
from puja_guide.db import normalize_url
from puja_guide.models import Event, Feedback, Puja, ReviewItem, utcnow
from puja_guide.seed import DEFAULT_FILE, replace_content

REVIEW = {"X-Review-Key": REVIEW_KEY}
CODE = {"X-Invite-Code": "rao-family"}  # codes are case-insensitive


def ask(client, question, headers=None):
    return client.post("/ask", json={"question": question}, headers=headers or {})


def test_invite_code_required_when_configured(beta_client):
    client = beta_client(invite_codes=["RAO-FAMILY", "PRIYA-2027"])
    assert client.get("/config").json()["invite_required"] is True
    assert client.get("/health").status_code == 200

    assert client.get("/regions").status_code == 401
    assert client.get("/regions", headers={"X-Invite-Code": "WRONG"}).status_code == 401
    assert client.get("/invite/check", headers=CODE).json() == {"ok": True, "tester": "RAO-FAMILY"}
    assert client.get("/regions", headers=CODE).status_code == 200
    assert ask(client, "Where can I buy camphor?").status_code == 401
    assert ask(client, "Where can I buy camphor?", CODE).json()["status"] == "answered"


def test_no_invite_needed_locally(dev_client):
    assert dev_client.get("/config").json()["invite_required"] is False
    assert dev_client.get("/regions").status_code == 200


def test_daily_question_limit_per_tester(beta_client):
    client = beta_client(invite_codes=["RAO-FAMILY", "PRIYA-2027"], ask_daily_limit=2)
    assert ask(client, "Where can I buy camphor?", CODE).status_code == 200
    assert ask(client, "Where can I buy turmeric?", CODE).status_code == 200
    third = ask(client, "Where can I buy flowers?", CODE)
    assert third.status_code == 429
    assert "daily limit" in third.json()["detail"]
    # another tester still has their own allowance
    assert ask(client, "Where can I buy camphor?", {"X-Invite-Code": "PRIYA-2027"}).status_code == 200


def test_overall_daily_limit_caps_cost(beta_client):
    client = beta_client(invite_codes=["A", "B"], ask_global_daily_limit=1)
    assert ask(client, "Where can I buy camphor?", {"X-Invite-Code": "A"}).status_code == 200
    blocked = ask(client, "Where can I buy camphor?", {"X-Invite-Code": "B"})
    assert blocked.status_code == 429 and "beta" in blocked.json()["detail"]


def test_events_feedback_and_stats(beta_client, engine):
    client = beta_client(invite_codes=["RAO-FAMILY", "PRIYA-2027"])
    priya = {"X-Invite-Code": "PRIYA-2027"}
    client.post("/events", json={"kind": "puja_started", "puja_id": "daily-puja"}, headers=CODE)
    client.post("/events", json={"kind": "puja_completed", "puja_id": "daily-puja"}, headers=CODE)
    client.post("/events", json={"kind": "puja_started", "puja_id": "daily-puja"}, headers=priya)
    ask(client, "Where can I buy camphor?", CODE)
    ask(client, "What is the capital of France?", priya)
    assert client.post("/events", json={"kind": "hacked"}, headers=CODE).status_code == 422

    assert client.post("/feedback", json={"rating": 5, "message": "Loved step mode"}, headers=CODE).status_code == 201
    assert client.post("/feedback", json={"rating": 3}, headers=priya).status_code == 201
    assert client.post("/feedback", json={}, headers=priya).status_code == 422
    assert client.post("/feedback", json={"rating": 9}, headers=priya).status_code == 422

    # Rao family also used the app yesterday, so they count as returning.
    with Session(engine) as session:
        session.add(Event(tester="RAO-FAMILY", kind="puja_started", puja_id="daily-puja",
                          created_at=utcnow() - timedelta(days=1)))
        session.commit()

    stats = client.get("/review/stats", headers=REVIEW).json()
    assert stats["testers_active"] == 2
    assert stats["testers_returning"] == 1
    assert stats["pujas_started"] == 3 and stats["pujas_completed"] == 1
    assert stats["completion_rate"] == 0.33
    assert stats["questions_asked"] == 2
    assert stats["questions_by_result"] == {"answered": 1, "not_verified": 1}
    assert stats["feedback_count"] == 2 and stats["average_rating"] == 4.0

    feedback = client.get("/review/feedback", headers=REVIEW).json()
    assert {f["tester"] for f in feedback} == {"RAO-FAMILY", "PRIYA-2027"}
    assert client.get("/review/stats").status_code == 401


def test_replace_content_keeps_feedback_and_review_queue(dev_client, engine):
    dev_client.post("/feedback", json={"message": "keep me"})
    ask(dev_client, "What is the capital of France?")  # creates a review-queue gap

    data = json.loads(Path(DEFAULT_FILE).read_text(encoding="utf-8"))
    data["pujas"][0]["name"] = "Daily puja (updated)"
    replace_content(data, engine)

    with Session(engine) as session:
        assert session.get(Puja, "daily-puja").name == "Daily puja (updated)"
        assert session.exec(select(Feedback)).first().message == "keep me"
        assert session.exec(select(ReviewItem)).first() is not None
    assert [p["name"] for p in dev_client.get("/pujas").json()][1] == "Daily puja (updated)"


def test_content_file_loads_on_startup(tmp_path, empty_engine, monkeypatch):
    monkeypatch.setenv("CONTENT_FILE", str(DEFAULT_FILE))
    from fastapi.testclient import TestClient

    from conftest import make_settings

    settings = make_settings(tmp_path, allow_draft=True)
    api.app.dependency_overrides[api.settings_dep] = lambda: settings
    try:
        with TestClient(api.app) as client:  # startup runs here
            names = [p["id"] for p in client.get("/pujas").json()]
    finally:
        api.app.dependency_overrides.clear()
    assert "daily-puja" in names


def test_postgres_urls_get_the_driver():
    assert normalize_url("postgres://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_url("postgresql://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_url("sqlite:///x.db") == "sqlite:///x.db"
