"""The content spreadsheet: round trip, loading, and the checks that catch mistakes."""

import json
from pathlib import Path

import pytest
from openpyxl import load_workbook

from puja_guide.content_sheet import SheetErrors, content_to_sheet, sheet_to_content
from puja_guide.seed import DEFAULT_FILE, replace_content

SAMPLE = json.loads(Path(DEFAULT_FILE).read_text(encoding="utf-8"))


def strip_empty(value):
    """Compare content without caring about keys whose value is empty."""
    if isinstance(value, dict):
        return {k: strip_empty(v) for k, v in value.items() if v not in (None, "", []) and not k.startswith("_")}
    if isinstance(value, list):
        return [strip_empty(v) for v in value]
    return value


@pytest.fixture
def sheet(tmp_path):
    path = tmp_path / "content.xlsx"
    content_to_sheet(SAMPLE, path)
    return path


def test_round_trip_keeps_all_content(sheet):
    assert strip_empty(sheet_to_content(sheet)) == strip_empty(SAMPLE)


def test_imported_content_loads_and_serves(sheet, empty_engine, tmp_path):
    from fastapi.testclient import TestClient

    from conftest import _client
    from puja_guide import api

    replace_content(sheet_to_content(sheet), empty_engine)
    with _client(tmp_path, empty_engine, allow_draft=True) as client:
        session = client.get("/pujas/daily-puja/session").json()
    api.app.dependency_overrides.clear()
    assert len(session["steps"]) == 9
    assert session["steps"][2]["mantra"]["name"].startswith("Shuklambaradharam")


def edit(path, tab, row, column, value):
    wb = load_workbook(path)
    ws = wb[tab]
    header = [c.value for c in ws[1]]
    ws.cell(row=row, column=header.index(column) + 1, value=value)
    wb.save(path)


def test_mistakes_are_listed_with_tab_and_row(sheet):
    edit(sheet, "Pujas", 2, "status", "Approved")
    edit(sheet, "Steps", 4, "mantra_id", "missing-mantra")
    edit(sheet, "Steps", 5, "order", "five")
    edit(sheet, "Samagri", 3, "item_id", "Kum Kum")
    edit(sheet, "Versions", 3, "puja_id", "daily-puja")  # duplicate version's puja is fine...
    edit(sheet, "Versions", 3, "version_id", "daily-puja-telugu")  # ...but a duplicate version_id isn't

    with pytest.raises(SheetErrors) as exc:
        sheet_to_content(sheet)
    messages = "\n".join(exc.value.errors)
    assert "Pujas row 2: status must be one of draft, priest_reviewed, live (got 'Approved')" in messages
    assert "Steps row 4: mantra_id 'missing-mantra' isn't on the Mantras tab" in messages
    assert "Steps row 5: 'order' must be a whole number (got 'five')" in messages
    assert "Samagri row 3: 'item_id' must be lowercase letters, numbers and dashes (got 'Kum Kum')" in messages
    assert "Versions row 3: 'version_id' 'daily-puja-telugu' is already used on row 2" in messages


def test_steps_must_be_numbered_in_order(sheet):
    edit(sheet, "Steps", 3, "order", 7)  # step 2 renumbered to 7
    with pytest.raises(SheetErrors) as exc:
        sheet_to_content(sheet)
    assert any("should be numbered 1 to 9" in e for e in exc.value.errors)


def test_missing_tab_is_reported(sheet):
    wb = load_workbook(sheet)
    del wb["Mantras"]
    wb.save(sheet)
    with pytest.raises(SheetErrors, match="'Mantras' tab is missing"):
        sheet_to_content(sheet)
