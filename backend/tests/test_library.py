
from sqlmodel import Session

from puja_guide.library import natural_key
from puja_guide.models import ReviewStatus, ScripturePassage


def test_natural_order_puts_overview_first_and_10_after_9():
    ids = ["gita-2-10", "gita-10-1", "gita-2", "gita-2-9", "gita-2-1", "gita-0"]
    assert sorted(ids, key=natural_key) == ["gita-0", "gita-2", "gita-2-1", "gita-2-9", "gita-2-10", "gita-10-1"]


def add_passages(engine):
    with Session(engine) as s:
        for pid, ref, text in [("gita-2", "Chapter 2: Sankhya Yoga", "Krishna begins his teaching."),
                               ("gita-2-10", "2.10", "Krishna, as if smiling, spoke."),
                               ("gita-2-9", "2.9", "Arjuna said he would not fight.")]:
            s.add(ScripturePassage(id=pid, work="Bhagavad Gita", reference=ref, translation=text,
                                   original_text="తెలుగు", transliteration="telugu",
                                   status=ReviewStatus.draft, source_id=None))
        s.commit()


def test_collections_passages_and_reading_order(dev_client, engine):
    add_passages(engine)
    works = dev_client.get("/library").json()
    assert works[0]["work"] == "Bhagavad Gita" and works[0]["count"] == 4  # 3 added + gita-2-47 from the sample
    assert works[0]["description"]

    listed = dev_client.get("/library/passages", params={"work": "Bhagavad Gita"}).json()
    assert [p["id"] for p in listed] == ["gita-2", "gita-2-9", "gita-2-10", "gita-2-47"]

    found = dev_client.get("/library/passages", params={"work": "Bhagavad Gita", "q": "smiling"}).json()
    assert [p["id"] for p in found] == ["gita-2-10"]

    one = dev_client.get("/library/passages/gita-2-10").json()
    assert one["previous_id"] == "gita-2-9" and one["next_id"] == "gita-2-47"
    assert one["original_text"] == "తెలుగు" and one["is_draft"] is True


def test_drafts_hidden_in_production(prod_client):
    assert prod_client.get("/library").json() == []
    assert prod_client.get("/library/passages/gita-2-47").status_code == 404


def test_invite_code_required(beta_client):
    client = beta_client(invite_codes=["FAMILY1"])
    assert client.get("/library").status_code == 401
    assert client.get("/library", headers={"X-Invite-Code": "family1"}).status_code == 200
