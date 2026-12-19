"""Deities in Learn: the registry matches the library, and the pages and calendar link up."""

import json
from datetime import date
from pathlib import Path

import pytest
from sqlmodel import Session

from puja_guide import content
from puja_guide.config import Settings
from puja_guide.deities import BY_WORK, DEITIES, FESTIVAL_LINKS, festivals_for
from puja_guide.seed import load_content
from puja_guide.traditions import TraditionProfile
from conftest import _client, make_settings

LIBRARY = json.loads((Path(__file__).resolve().parent.parent / "data" / "content.json").read_text(encoding="utf-8"))
TELANGANA = {"region": "telugu", "sub_region": "telangana"}


# --- The registry against the real library ---------------------------------------------------

def test_every_deity_has_entries_and_every_link_exists():
    works = {s["work"] for s in LIBRARY["scripture"]}
    ids = {s["id"] for s in LIBRARY["scripture"]}
    pujas = {p["id"] for p in LIBRARY["pujas"]}
    festivals = {f["id"] for f in LIBRARY["festivals"]}
    for d in DEITIES:
        assert d.work in works, d.work
        assert d.telugu and d.blurb and d.also
        assert set(d.related) <= ids, (d.work, set(d.related) - ids)
        assert set(d.pujas) <= pujas, (d.work, set(d.pujas) - pujas)
        assert not any(i.startswith(d.work.lower()) for i in d.related)  # related means elsewhere
    assert set(FESTIVAL_LINKS) == festivals  # every festival is mapped, even if to nothing
    for fid, (deities, stories) in FESTIVAL_LINKS.items():
        assert set(deities) <= set(BY_WORK), fid
        assert set(stories) <= ids, (fid, set(stories) - ids)


def test_deity_names_do_not_clash_with_text_collections():
    from puja_guide.library import COLLECTIONS

    assert not {d.work for d in DEITIES} & {name for name, _ in COLLECTIONS}


def test_festivals_for_inverts_the_links():
    assert festivals_for("Ganesha") == ["vinayaka-chavithi"]
    assert "sankranti" in festivals_for("Ayyappa")
    assert festivals_for("The Vedic gods") == []


# --- The API with the full library loaded ----------------------------------------------------

@pytest.fixture
def full(tmp_path, empty_engine):
    load_content(LIBRARY, empty_engine)
    return empty_engine


@pytest.fixture
def full_client(tmp_path, full):
    from puja_guide import api

    with _client(tmp_path, full, allow_draft=True) as client:
        yield client
    api.app.dependency_overrides.clear()


def test_library_lists_texts_then_deities(full_client):
    cols = full_client.get("/library").json()
    groups = [c["group"] for c in cols]
    assert groups == sorted(groups, key=lambda g: g != "text")  # all texts before all deities
    deities = [c for c in cols if c["group"] == "deity"]
    assert [c["work"] for c in deities] == [d.work for d in DEITIES]
    ganesha = deities[0]
    assert ganesha["telugu_name"] == "వినాయకుడు" and ganesha["count"] == 15
    assert ganesha["also_known_as"].startswith("Vinayaka")


def test_deity_page_has_entries_stories_pujas_and_festivals(full_client):
    page = full_client.get("/library/collections/Ganesha", params=TELANGANA).json()
    assert page["group"] == "deity" and page["telugu_name"] == "వినాయకుడు"
    assert page["passages"][0]["id"] == "ganesha-1" and page["passages"][-1]["id"] == "ganesha-15"
    assert [r["id"] for r in page["related"]][:3] == ["pur-11", "fest-5", "fest-6"]
    assert page["related"][0]["work"] == "Bhagavatam and Puranas"
    assert {p["id"] for p in page["pujas"]} == {"vinayaka-chavithi", "daily-puja"}
    assert [f["id"] for f in page["festivals"]] == ["vinayaka-chavithi"]

    text = full_client.get("/library/collections/Ramayana", params=TELANGANA).json()
    assert text["group"] == "text" and text["related"] == [] and text["passages"]
    assert full_client.get("/library/collections/Nobody").status_code == 404


def test_next_festival_date_on_a_deity_page(full):
    settings = make_settings(Path("/tmp"), allow_draft=True)
    profile = TraditionProfile(region="telugu", sub_region="telangana")
    with Session(full) as s:
        page = content.collection_detail(s, profile, settings, "Ayyappa", date(2026, 12, 18))
        assert [(f.id, f.next_date) for f in page.festivals] == [("sankranti", "2027-01-14")]
        later = content.collection_detail(s, profile, settings, "Ganesha", date(2027, 9, 10))
        assert later.festivals[0].next_date is None  # this year's has passed; next year isn't in yet


def test_calendar_entries_link_deities_and_stories(full_client):
    days = full_client.get("/festivals/calendar", params={**TELANGANA, "start": "2027-09-01",
                                                           "end": "2027-09-30"}).json()
    chavithi = next(d for d in days if d["festival_id"] == "vinayaka-chavithi")
    assert chavithi["deities"] == ["Ganesha"]
    assert [s["id"] for s in chavithi["stories"]] == ["fest-5", "fest-6", "pur-11", "ganesha-9"]
    assert chavithi["stories"][0]["reference"].startswith("Vinayaka Chavithi")
    listed = full_client.get("/festivals", params=TELANGANA).json()
    assert next(f for f in listed if f["id"] == "dasara")["deities"] == ["Durga", "Saraswati"]


def test_ask_finds_the_deity_entries(full_client):
    result = full_client.post("/ask", json={"question": "Who is Ayyappa and why the irumudi?",
                                            "profile": TELANGANA}).json()
    assert result["status"] == "answered"
    assert any(c["record_id"].startswith("ayyappa-") for c in result["citations"])


def test_deities_hidden_in_production(tmp_path, full):
    from puja_guide import api

    with _client(tmp_path, full, allow_draft=False) as client:
        assert client.get("/library/collections/Ganesha", params=TELANGANA).status_code == 404
        assert all(c["group"] != "deity" for c in client.get("/library").json())
    api.app.dependency_overrides.clear()


def test_ask_accepts_a_profile_with_empty_customs(full_client):
    profile = {**TELANGANA, "family_customs": None, "script": "original"}
    result = full_client.post("/ask", json={"question": "Tell me about Makara Sankranti.", "profile": profile})
    assert result.status_code == 200 and result.json()["status"] == "answered"
