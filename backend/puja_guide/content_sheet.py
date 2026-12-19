"""Convert between the content spreadsheet (what priests fill in) and the app's content JSON.

    python -m puja_guide.content_sheet import content.xlsx data/content.json
    python -m puja_guide.content_sheet export data/content.json content.xlsx

`import` checks the sheet first and lists every problem with its tab and row,
so nothing broken reaches the app. Open the .xlsx in Excel or Google Sheets
(File > Download > .xlsx when you're done).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

STATUSES = ("draft", "priest_reviewed", "live")
SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

# (tab name, columns, column notes) — the order here is the order of the tabs.
REVIEW_COLS = ["status", "source_id", "reviewed_by"]
# Tabs added after the first template went out; older spreadsheets without them still import.
OPTIONAL_TABS = {"FestivalDates"}
TABS: list[tuple[str, list[str]]] = [
    ("Pujas", ["puja_id", "name", "deity", "occasion", "meaning", *REVIEW_COLS]),
    ("Versions", ["version_id", "puja_id", "title", "region", "sub_region", "sampradaya", *REVIEW_COLS]),
    ("Steps", ["version_id", "order", "title", "instruction", "mantra_id", "duration_minutes", "tips"]),
    ("Samagri", ["item_id", "english_name", "telugu_name", "us_substitutes", "where_to_buy", "safety_note", *REVIEW_COLS]),
    ("VersionSamagri", ["version_id", "item_id", "quantity", "note"]),
    ("Mantras", ["mantra_id", "name", "original_script", "transliteration", "translation", "audio_url", *REVIEW_COLS]),
    ("Festivals", ["festival_id", "name", "lunar_month", "tithi_rule", "description", "regions", "sub_regions",
                   "linked_puja_ids", *REVIEW_COLS]),
    ("FestivalDates", ["festival_id", "date", "end_date", "label", "note", *REVIEW_COLS]),
    ("Scripture", ["passage_id", "work", "reference", "original_text", "transliteration", "translation",
                   "translator", *REVIEW_COLS]),
    ("Sources", ["source_id", "title", "author", "licence", "url", "notes"]),
    ("Regions", ["region_id", "name", "is_live", "sub_regions"]),
]

INSTRUCTIONS = [
    ("Puja Guide content template", True),
    ("Each tab is one kind of content. Fill one row per item. Keep the header row as it is.", False),
    ("", False),
    ("Who writes what", True),
    ("Priest: meanings, steps, mantras (script, transliteration, meaning), samagri and substitutes, festival notes.", False),
    ("App team: the id columns, sources, and the status column.", False),
    ("", False),
    ("Tabs", True),
    ("Pujas: one row per puja (e.g. Satyanarayana vratam). 'meaning' is the short 'why we do this'.", False),
    ("Versions: one row per tradition's version of a puja. Leave sub_region or sampradaya blank if it applies to all.", False),
    ("Steps: one row per step, numbered 1, 2, 3 in the 'order' column, for each version_id.", False),
    ("Samagri: every item once, with its Telugu name, US substitutes, where to buy it and any safety note.", False),
    ("VersionSamagri: which items (and how much) each version needs.", False),
    ("Mantras: each mantra once; steps refer to it by mantra_id.", False),
    ("Festivals: regions and sub_regions are comma-separated (e.g. telugu / telangana). Blank sub_regions = all.", False),
    ("FestivalDates: one row per festival day in a year: festival_id, date as YYYY-MM-DD (e.g. 2027-04-07), "
     "end_date for festivals that run several days, label to show instead of the name (e.g. Bhogi), and a note "
     "(e.g. 'US calendars show 30 May'). Dates are for India unless the note says otherwise.", False),
    ("Scripture, Sources, Regions: reference material, filled by the app team.", False),
    ("", False),
    ("Rules", True),
    ("ids: lowercase letters, numbers and dashes only (e.g. varalakshmi-vratam). Steps don't need their own id.", False),
    ("status: draft (written), priest_reviewed (a priest approved it), live (shown to users). Only live rows "
     "appear in the app unless draft content is switched on for testing.", False),
    ("reviewed_by: the priest who approved the row.", False),
    ("Write instructions the way you'd explain them to someone doing the puja for the first time.", False),
    ("", False),
    ("When you're done: download as .xlsx and run", True),
    ("python -m puja_guide.content_sheet import puja_content.xlsx data/content.json", False),
]


def _clean(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


def _list(value: Any) -> list[str]:
    value = _clean(value)
    if not value:
        return []
    return [part.strip() for part in str(value).split(",") if part.strip()]


class SheetErrors(Exception):
    def __init__(self, errors: list[str]):
        super().__init__("\n".join(errors))
        self.errors = errors


# --- Import: spreadsheet -> content JSON --------------------------------------------


def _read_tabs(path: Path) -> dict[str, list[tuple[int, dict]]]:
    wb = load_workbook(path, data_only=True)
    tabs: dict[str, list[tuple[int, dict]]] = {}
    for name, columns in TABS:
        if name not in wb.sheetnames:
            if name in OPTIONAL_TABS:
                tabs[name] = []
                continue
            raise SheetErrors([f"The '{name}' tab is missing."])
        ws = wb[name]
        header = [_clean(c.value) for c in next(ws.iter_rows(min_row=1, max_row=1))]
        missing = [c for c in columns if c not in header]
        if missing:
            raise SheetErrors([f"{name}: missing column(s) {', '.join(missing)} in the header row."])
        rows = []
        for row_number, cells in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            record = {col: _clean(cells[header.index(col)]) if header.index(col) < len(cells) else None
                      for col in columns}
            if any(v is not None for v in record.values()):
                rows.append((row_number, record))
        tabs[name] = rows
    return tabs


def sheet_to_content(path: str | Path) -> dict:
    """Read a filled-in template and return content JSON. Raises SheetErrors listing every problem."""
    tabs = _read_tabs(Path(path))
    errors: list[str] = []

    def err(tab: str, row: int, message: str) -> None:
        errors.append(f"{tab} row {row}: {message}")

    def ids(tab: str, key: str) -> dict[str, int]:
        seen: dict[str, int] = {}
        for row, rec in tabs[tab]:
            value = rec[key]
            if not value:
                err(tab, row, f"'{key}' is empty")
            elif not SLUG.match(str(value)):
                err(tab, row, f"'{key}' must be lowercase letters, numbers and dashes (got '{value}')")
            elif value in seen:
                err(tab, row, f"'{key}' '{value}' is already used on row {seen[value]}")
            else:
                seen[value] = row
        return seen

    def required(tab: str, row: int, rec: dict, *keys: str) -> None:
        for key in keys:
            if rec.get(key) in (None, ""):
                err(tab, row, f"'{key}' is empty")

    def review(tab: str, row: int, rec: dict) -> dict:
        status = str(rec.get("status") or "draft").lower().replace(" ", "_")
        if status not in STATUSES:
            err(tab, row, f"status must be one of {', '.join(STATUSES)} (got '{rec.get('status')}')")
        if rec.get("source_id") and rec["source_id"] not in source_ids:
            err(tab, row, f"source_id '{rec['source_id']}' isn't on the Sources tab")
        out = {"status": status, "source_id": rec.get("source_id")}
        if rec.get("reviewed_by"):
            out["reviewed_by"] = rec["reviewed_by"]
        return out

    source_ids = ids("Sources", "source_id")
    region_ids = ids("Regions", "region_id")
    puja_ids = ids("Pujas", "puja_id")
    version_ids = ids("Versions", "version_id")
    item_ids = ids("Samagri", "item_id")
    mantra_ids = ids("Mantras", "mantra_id")
    festival_ids = ids("Festivals", "festival_id")
    ids("Scripture", "passage_id")

    content: dict[str, Any] = {"sources": [], "regions": [], "mantras": [], "samagri": [],
                               "pujas": [], "festivals": [], "festival_dates": [], "scripture": []}

    for row, r in tabs["Sources"]:
        required("Sources", row, r, "title", "licence")
        content["sources"].append({"id": r["source_id"], "title": r["title"], "author": r["author"],
                                   "licence": r["licence"], "url": r["url"], "notes": r["notes"]})

    for row, r in tabs["Regions"]:
        required("Regions", row, r, "name")
        live = str(r["is_live"] or "").strip().lower() in {"yes", "true", "1", "y"}
        content["regions"].append({"id": r["region_id"], "name": r["name"], "is_live": live,
                                   "sub_regions": _list(r["sub_regions"])})

    for row, r in tabs["Mantras"]:
        required("Mantras", row, r, "name")
        content["mantras"].append({"id": r["mantra_id"], "name": r["name"],
                                   "original_script": r["original_script"] or "",
                                   "transliteration": r["transliteration"] or "",
                                   "translation": r["translation"] or "", "audio_url": r["audio_url"],
                                   **review("Mantras", row, r)})

    for row, r in tabs["Samagri"]:
        required("Samagri", row, r, "english_name")
        content["samagri"].append({"id": r["item_id"], "english_name": r["english_name"],
                                   "telugu_name": r["telugu_name"], "us_substitutes": r["us_substitutes"],
                                   "where_to_buy": r["where_to_buy"], "safety_note": r["safety_note"],
                                   **review("Samagri", row, r)})

    steps_by_version: dict[str, list[dict]] = {}
    for row, r in tabs["Steps"]:
        required("Steps", row, r, "version_id", "order", "title", "instruction")
        if r["version_id"] and r["version_id"] not in version_ids:
            err("Steps", row, f"version_id '{r['version_id']}' isn't on the Versions tab")
        if r["mantra_id"] and r["mantra_id"] not in mantra_ids:
            err("Steps", row, f"mantra_id '{r['mantra_id']}' isn't on the Mantras tab")
        for key in ("order", "duration_minutes"):
            if r[key] is not None and not isinstance(r[key], int):
                err("Steps", row, f"'{key}' must be a whole number (got '{r[key]}')")
        step = {"order": r["order"], "title": r["title"], "instruction": r["instruction"]}
        for key in ("mantra_id", "duration_minutes", "tips"):
            if r[key] is not None:
                step[key] = r[key]
        steps_by_version.setdefault(r["version_id"], []).append(step)

    samagri_by_version: dict[str, list[dict]] = {}
    for row, r in tabs["VersionSamagri"]:
        required("VersionSamagri", row, r, "version_id", "item_id")
        if r["version_id"] and r["version_id"] not in version_ids:
            err("VersionSamagri", row, f"version_id '{r['version_id']}' isn't on the Versions tab")
        if r["item_id"] and r["item_id"] not in item_ids:
            err("VersionSamagri", row, f"item_id '{r['item_id']}' isn't on the Samagri tab")
        link = {"item_id": r["item_id"], "quantity": r["quantity"]}
        if r["note"]:
            link["note"] = r["note"]
        samagri_by_version.setdefault(r["version_id"], []).append(link)

    versions_by_puja: dict[str, list[dict]] = {}
    for row, r in tabs["Versions"]:
        required("Versions", row, r, "puja_id", "title", "region")
        if r["puja_id"] and r["puja_id"] not in puja_ids:
            err("Versions", row, f"puja_id '{r['puja_id']}' isn't on the Pujas tab")
        if r["region"] and r["region"] not in region_ids:
            err("Versions", row, f"region '{r['region']}' isn't on the Regions tab")
        steps = sorted(steps_by_version.get(r["version_id"], []),
                       key=lambda s: s["order"] if isinstance(s["order"], int) else 0)
        orders = [s["order"] for s in steps]
        if orders and orders != list(range(1, len(orders) + 1)):
            err("Versions", row, f"steps for '{r['version_id']}' should be numbered 1 to {len(orders)} (got {orders})")
        if not steps:
            err("Versions", row, f"'{r['version_id']}' has no steps on the Steps tab")
        versions_by_puja.setdefault(r["puja_id"], []).append({
            "region": r["region"], "sub_region": r["sub_region"], "sampradaya": r["sampradaya"],
            "title": r["title"], **review("Versions", row, r),
            "samagri": samagri_by_version.get(r["version_id"], []), "steps": steps,
        })

    for row, r in tabs["Pujas"]:
        required("Pujas", row, r, "name", "meaning")
        if r["puja_id"] and r["puja_id"] not in versions_by_puja:
            err("Pujas", row, f"'{r['puja_id']}' has no rows on the Versions tab")
        content["pujas"].append({"id": r["puja_id"], "name": r["name"], "deity": r["deity"],
                                 "occasion": r["occasion"], "meaning": r["meaning"],
                                 **review("Pujas", row, r), "variants": versions_by_puja.get(r["puja_id"], [])})

    for row, r in tabs["Festivals"]:
        required("Festivals", row, r, "name", "regions")
        for region in _list(r["regions"]):
            if region not in region_ids:
                err("Festivals", row, f"region '{region}' isn't on the Regions tab")
        for pid in _list(r["linked_puja_ids"]):
            if pid not in puja_ids:
                err("Festivals", row, f"linked puja '{pid}' isn't on the Pujas tab")
        content["festivals"].append({"id": r["festival_id"], "name": r["name"], "lunar_month": r["lunar_month"],
                                     "tithi_rule": r["tithi_rule"], "description": r["description"] or "",
                                     "regions": _list(r["regions"]), "sub_regions": _list(r["sub_regions"]),
                                     "linked_puja_ids": _list(r["linked_puja_ids"]), **review("Festivals", row, r)})

    def iso_date(tab: str, row: int, key: str, value: Any) -> str | None:
        if value in (None, ""):
            return None
        if isinstance(value, datetime):
            return value.date().isoformat()
        if isinstance(value, date):
            return value.isoformat()
        try:
            return date.fromisoformat(str(value)).isoformat()
        except ValueError:
            err(tab, row, f"'{key}' must be a date like 2027-04-07 (got '{value}')")
            return None

    for row, r in tabs["FestivalDates"]:
        required("FestivalDates", row, r, "festival_id", "date")
        if r["festival_id"] and r["festival_id"] not in festival_ids:
            err("FestivalDates", row, f"festival '{r['festival_id']}' isn't on the Festivals tab")
        starts = iso_date("FestivalDates", row, "date", r["date"])
        ends = iso_date("FestivalDates", row, "end_date", r["end_date"])
        if starts and ends and ends < starts:
            err("FestivalDates", row, "end_date is before date")
        entry = {"festival_id": r["festival_id"], "date": starts, "end_date": ends, "label": r["label"],
                 "note": r["note"], **review("FestivalDates", row, r)}
        content["festival_dates"].append(entry)

    for row, r in tabs["Scripture"]:
        required("Scripture", row, r, "work", "reference", "translation")
        content["scripture"].append({"id": r["passage_id"], "work": r["work"], "reference": str(r["reference"]),
                                     "original_text": r["original_text"] or "",
                                     "transliteration": r["transliteration"] or "",
                                     "translation": r["translation"], "translator": r["translator"],
                                     **review("Scripture", row, r)})

    if errors:
        raise SheetErrors(errors)
    return content


# --- Export: content JSON -> spreadsheet ---------------------------------------------


def content_to_sheet(content: dict, path: str | Path) -> None:
    """Write content JSON as a template workbook (used to make the starter template)."""
    rows: dict[str, list[dict]] = {name: [] for name, _ in TABS}

    def rv(rec: dict) -> dict:
        return {"status": rec.get("status", "draft"), "source_id": rec.get("source_id"),
                "reviewed_by": rec.get("reviewed_by")}

    for s in content.get("sources", []):
        rows["Sources"].append({"source_id": s["id"], **s})
    for r in content.get("regions", []):
        rows["Regions"].append({"region_id": r["id"], "name": r["name"], "is_live": "yes" if r["is_live"] else "no",
                                "sub_regions": ", ".join(r.get("sub_regions", []))})
    for m in content.get("mantras", []):
        rows["Mantras"].append({"mantra_id": m["id"], **m, **rv(m)})
    for i in content.get("samagri", []):
        rows["Samagri"].append({"item_id": i["id"], **i, **rv(i)})
    for p in content.get("pujas", []):
        rows["Pujas"].append({"puja_id": p["id"], **p, **rv(p)})
        for n, v in enumerate(p.get("variants", []), start=1):
            vid = "-".join(x for x in [p["id"], v.get("sub_region") or v["region"], v.get("sampradaya")] if x)
            if len(p.get("variants", [])) > 1 and any(r["version_id"] == vid for r in rows["Versions"]):
                vid = f"{vid}-{n}"
            rows["Versions"].append({"version_id": vid, "puja_id": p["id"], **v, **rv(v)})
            for s in v.get("steps", []):
                rows["Steps"].append({"version_id": vid, **s})
            for link in v.get("samagri", []):
                rows["VersionSamagri"].append({"version_id": vid, **link})
    for f in content.get("festivals", []):
        rows["Festivals"].append({"festival_id": f["id"], **f, **rv(f),
                                  "regions": ", ".join(f.get("regions", [])),
                                  "sub_regions": ", ".join(f.get("sub_regions", [])),
                                  "linked_puja_ids": ", ".join(f.get("linked_puja_ids", []))})
    for d in content.get("festival_dates", []):
        rows["FestivalDates"].append({**d, **rv(d)})
    for s in content.get("scripture", []):
        rows["Scripture"].append({"passage_id": s["id"], **s, **rv(s)})

    wb = Workbook()
    ws = wb.active
    ws.title = "Instructions"
    ws.column_dimensions["A"].width = 120
    for line, bold in INSTRUCTIONS:
        ws.append([line])
        cell = ws.cell(row=ws.max_row, column=1)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        if bold:
            cell.font = Font(bold=True, size=13 if ws.max_row == 1 else 11)

    header_fill = PatternFill("solid", fgColor="FDEBD7")
    wide = {"meaning", "instruction", "description", "translation", "original_script", "transliteration",
            "us_substitutes", "where_to_buy", "safety_note", "tips", "notes", "title", "name"}
    for name, columns in TABS:
        sheet = wb.create_sheet(name)
        sheet.append(columns)
        for idx, col in enumerate(columns, start=1):
            cell = sheet.cell(row=1, column=idx)
            cell.font = Font(bold=True)
            cell.fill = header_fill
            letter = cell.column_letter
            sheet.column_dimensions[letter].width = 48 if col in wide else 18
        for rec in rows[name]:
            sheet.append([rec.get(col) for col in columns])
        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
        sheet.freeze_panes = "A2"
        if "status" in columns:
            dv = DataValidation(type="list", formula1='"draft,priest_reviewed,live"', allow_blank=True)
            sheet.add_data_validation(dv)
            letter = sheet.cell(row=1, column=columns.index("status") + 1).column_letter
            dv.add(f"{letter}2:{letter}1000")
    wb.save(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    imp = sub.add_parser("import", help="spreadsheet -> content JSON")
    imp.add_argument("xlsx")
    imp.add_argument("json_out")
    exp = sub.add_parser("export", help="content JSON -> spreadsheet")
    exp.add_argument("json_in")
    exp.add_argument("xlsx_out")
    args = parser.parse_args()

    if args.command == "export":
        content_to_sheet(json.loads(Path(args.json_in).read_text(encoding="utf-8")), args.xlsx_out)
        print(f"Wrote {args.xlsx_out}")
        return

    try:
        content = sheet_to_content(args.xlsx)
    except SheetErrors as exc:
        print(f"Found {len(exc.errors)} problem(s) to fix in the sheet:", file=sys.stderr)
        for line in exc.errors:
            print(f"  - {line}", file=sys.stderr)
        sys.exit(1)
    Path(args.json_out).write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")
    live = sum(1 for p in content["pujas"] if p["status"] == "live")
    steps = sum(len(v["steps"]) for p in content["pujas"] for v in p["variants"])
    print(f"Wrote {args.json_out}: {len(content['pujas'])} pujas ({live} live), {steps} steps, "
          f"{len(content['samagri'])} samagri items, {len(content['mantras'])} mantras, "
          f"{len(content['festivals'])} festivals.")


if __name__ == "__main__":
    main()
