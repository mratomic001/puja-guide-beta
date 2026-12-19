"""The festival calendar: dates per year, filtered by tradition, and used by Ask."""

import pytest
from openpyxl import load_workbook

from puja_guide.content_sheet import SheetErrors, content_to_sheet, sheet_to_content
from test_content_sheet import SAMPLE

TELANGANA = {"region": "telugu", "sub_region": "telangana"}
ANDHRA = {"region": "telugu", "sub_region": "andhra"}


def calendar(client, profile, **params):
    return client.get("/festivals/calendar", params={**profile, **params}).json()


def test_calendar_lists_days_in_order_with_labels(dev_client):
    days = calendar(dev_client, TELANGANA, start="2027-01-01", end="2027-12-31")
    assert [d["date"] for d in days] == ["2027-04-07", "2027-08-02", "2027-08-13", "2027-09-30"]
    bonalu = days[1]
    assert bonalu["label"] == "Bonalu (Telangana holiday)" and bonalu["note"].startswith("Celebrated")
    assert days[3]["end_date"] == "2027-10-07"
    assert days[0]["name"] == "Ugadi" and days[0]["description"]


def test_calendar_respects_tradition_and_range(dev_client):
    andhra = [d["festival_id"] for d in calendar(dev_client, ANDHRA, start="2027-01-01", end="2027-12-31")]
    assert "bonalu" not in andhra and "bathukamma" not in andhra and "ugadi" in andhra
    august = calendar(dev_client, TELANGANA, start="2027-08-01", end="2027-08-31")
    assert [d["festival_id"] for d in august] == ["bonalu", "varalakshmi-vratam"]
    # a multi-day festival that started before the range still shows
    october = calendar(dev_client, TELANGANA, start="2027-10-05", end="2027-10-31")
    assert [d["festival_id"] for d in october] == ["bathukamma"]


def test_drafts_hidden_in_production(prod_client):
    assert calendar(prod_client, TELANGANA, start="2027-01-01", end="2027-12-31") == []


def test_ask_knows_the_date(dev_client):
    body = {"question": "When is Ugadi?", "profile": TELANGANA}
    result = dev_client.post("/ask", json=body).json()
    assert result["status"] == "answered"
    assert "7 April 2027" in result["answer"]  # the offline model echoes the top source


def test_sheet_round_trip_and_date_checks(tmp_path):
    path = tmp_path / "c.xlsx"
    content_to_sheet(SAMPLE, path)
    assert len(sheet_to_content(path)["festival_dates"]) == 4

    wb = load_workbook(path)
    ws = wb["FestivalDates"]
    ws.append(["no-such-festival", "2027-13-40", None, None, None, "draft", None, None])
    ws.append(["ugadi", "2027-05-01", "2027-04-01", None, None, "draft", None, None])
    wb.save(path)
    with pytest.raises(SheetErrors) as exc:
        sheet_to_content(path)
    text = "\n".join(exc.value.errors)
    assert "isn't on the Festivals tab" in text and "must be a date like 2027-04-07" in text
    assert "end_date is before date" in text


def test_older_sheets_without_the_dates_tab_still_import(tmp_path):
    path = tmp_path / "old.xlsx"
    content_to_sheet(SAMPLE, path)
    wb = load_workbook(path)
    del wb["FestivalDates"]
    wb.save(path)
    assert sheet_to_content(path)["festival_dates"] == []
