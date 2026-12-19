"""Add your own texts to the library by dropping files into backend/my_sources/.

Every .txt file (saved as UTF-8) becomes one mantra or scripture record each time the
server starts. Text can be Telugu script, Devanagari (turned into Telugu script) or English.
.itx files downloaded from sanskritdocuments.org (ITRANS) are converted too.

Optional header lines at the top of a file, ended by a line of three dashes:

    title: Ganesha ashtottaram (108 names)
    kind: mantra               mantra (default for Telugu/Devanagari) or scripture (default for English)
    source: sanskritdocuments.org
    url: https://sanskritdocuments.org/...
    link: vinayaka-chavithi 9  show it on that puja step (puja id, step number); comma-separate several
    meaning: A short English meaning (optional)
    work: Bhagavad Gita        scripture only
    reference: 9.26            scripture only
    translator: Who wrote the English (optional)
    status: draft              draft, priest_reviewed or live (default draft)
    ---
    (the text)

Check your files before pushing:  python -m puja_guide.my_sources
"""

from __future__ import annotations

import copy
import re
import sys
from pathlib import Path

try:  # Installed on Render (requirements-prod.txt). Optional locally, where Windows may block it.
    from indic_transliteration import sanscript
except ImportError:  # pragma: no cover - depends on the machine
    sanscript = None

NEEDS_PACKAGE = ("Devanagari and .itx files need the indic-transliteration package. It's installed on Render; "
                 "locally, paste Telugu script or English instead, or run: pip install indic-transliteration")

HEADER_KEYS = {"title", "kind", "source", "url", "link", "meaning", "work", "reference",
               "translator", "status", "script"}
KINDS = {"mantra", "scripture"}
STATUSES = {"draft", "priest_reviewed", "live"}
DEFAULT_SOURCE = {
    "id": "my-sources",
    "title": "Texts you added (my_sources folder)",
    "author": None,
    "licence": "Added for private use. Check permission before sharing outside your beta.",
    "url": None,
    "notes": "Loaded from backend/my_sources when the server starts.",
}

_TELUGU = re.compile(r"[\u0C00-\u0C7F]")
_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_LATIN = re.compile(r"[A-Za-z]")


class SourceFileError(ValueError):
    pass


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "text"


def easy_letters(iast: str) -> str:
    """IAST -> easy-to-read Latin letters (shuklaambaradharam style)."""
    table = [("ṛ", "ru"), ("ṝ", "roo"), ("ā", "aa"), ("ī", "ee"), ("ū", "oo"), ("ṃ", "m"), ("ṁ", "m"),
             ("ḥ", "h"), ("ś", "sh"), ("ṣ", "sh"), ("ṇ", "n"), ("ṭ", "t"), ("ḍ", "d"), ("ñ", "n"),
             ("ṅ", "n"), ("ḷ", "l"), ("ē", "e"), ("ō", "o"), ("ṟ", "r"), ("ḻ", "l")]
    out = iast
    for a, b in table:
        out = out.replace(a, b)
    out = re.sub(r"\bc(?!h)", "ch", out)
    out = re.sub(r"(?<=[^c])c(?!h)", "ch", out)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in out.splitlines()]
    return "\n".join(line for line in lines if line)


def _split_header(raw: str) -> tuple[dict, str]:
    lines = raw.splitlines()
    for i, line in enumerate(lines[:40]):
        if line.strip() == "---":
            header: dict = {}
            for h in lines[:i]:
                if not h.strip():
                    continue
                key, sep, value = h.partition(":")
                key = key.strip().lower()
                if not sep or key not in HEADER_KEYS:
                    return {}, raw  # not a header after all
                header[key] = value.strip()
            return header, "\n".join(lines[i + 1:])
    return {}, raw


def _itx_to_itrans(text: str) -> tuple[str, str]:
    """Pull the ITRANS text (and title) out of a sanskritdocuments .itx file."""
    title = ""
    m = re.search(r"\\itxtitle\{(.*?)\}", text)
    if m:
        title = m.group(1)
    if "#indian" in text:
        text = "\n".join(re.findall(r"#indian(.*?)(?:#endindian|$)", text, flags=re.S))
    kept = []
    skip = re.compile(r"\\(documentclass|usepackage|begin|end|medskip|bigskip|smallskip|hrule|vspace|"
                      r"itxtitle|itxsubtitle|engtitle|newpage|centerline|setcounter|addtocounter|"
                      r"input|label|section|subsection)\b")
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("%") or skip.match(s):
            continue
        s = s.replace("\\-", "").replace("##", "")
        s = re.sub(r"\\[A-Za-z]+\*?", " ", s)
        s = s.replace("{", "").replace("}", "")
        kept.append(s)
    body = "\n".join(kept)
    body = re.sub(r"(?<!\S)\.\.(?!\S)", "||", body)
    title = re.sub(r"(?<!\S)\.\.(?!\S)|##", " ", title).strip()
    return title, body


def _script_of(text: str) -> str:
    te, dev, lat = (len(p.findall(text)) for p in (_TELUGU, _DEVANAGARI, _LATIN))
    if te == dev == lat == 0:
        return "none"
    return max((te, "telugu"), (dev, "devanagari"), (lat, "english"))[1]


def _clean(text: str) -> str:
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    out = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", out).strip()


def parse_text(name: str, raw: str, is_itx: bool = False) -> dict:
    """Turn one file's contents into a record description (not yet merged)."""
    header, body = _split_header(raw)
    itx_title = ""
    if is_itx or header.get("script", "").lower() == "itrans":
        if sanscript is None:
            raise SourceFileError(NEEDS_PACKAGE)
        itx_title, itrans = _itx_to_itrans(body)
        body = sanscript.transliterate(itrans, sanscript.ITRANS, sanscript.DEVANAGARI)
    body = _clean(body)
    if not body:
        raise SourceFileError("the file has no text after the header")

    script = _script_of(body)
    original = transliteration = english = ""
    if script == "telugu":
        original = body
        if sanscript is not None:
            transliteration = easy_letters(sanscript.transliterate(body, sanscript.TELUGU, sanscript.IAST))
    elif script == "devanagari":
        if sanscript is None:
            raise SourceFileError(NEEDS_PACKAGE)
        original = sanscript.transliterate(body, sanscript.DEVANAGARI, sanscript.TELUGU)
        transliteration = easy_letters(sanscript.transliterate(body, sanscript.DEVANAGARI, sanscript.IAST))
    elif script == "english":
        english = body
    else:
        raise SourceFileError("couldn't find Telugu, Devanagari or English letters in the text")

    if header.get("title"):
        title = header["title"]
    elif itx_title:
        title = easy_letters(sanscript.transliterate(itx_title, sanscript.ITRANS, sanscript.IAST)).capitalize()
    else:
        title = re.sub(r"[-_]+", " ", Path(name).stem).strip().capitalize()

    kind = header.get("kind", "").lower() or ("scripture" if script == "english" else "mantra")
    if kind not in KINDS:
        raise SourceFileError(f"kind must be 'mantra' or 'scripture', not '{kind}'")
    status = header.get("status", "draft").lower().replace(" ", "_")
    if status not in STATUSES:
        raise SourceFileError(f"status must be draft, priest_reviewed or live, not '{status}'")

    links = []
    for part in filter(None, (p.strip() for p in header.get("link", "").split(","))):
        m = re.fullmatch(r"([a-z0-9-]+)\s+(\d+)", part)
        if not m:
            raise SourceFileError(f"link '{part}' should look like 'vinayaka-chavithi 9'")
        links.append((m.group(1), int(m.group(2))))
    if links and kind != "mantra":
        raise SourceFileError("only mantras can be linked to puja steps")

    return {
        "file": name, "title": title, "kind": kind, "status": status, "script": script,
        "original": original, "transliteration": transliteration,
        "meaning": header.get("meaning") or english, "links": links,
        "source": header.get("source", ""), "url": header.get("url") or None,
        "work": header.get("work", ""), "reference": header.get("reference", ""),
        "translator": header.get("translator") or None,
    }


def read_folder(folder: Path) -> tuple[list[dict], list[str]]:
    """Parse every usable file in the folder. Returns (records, problems)."""
    records, problems = [], []
    if not folder.is_dir():
        return records, problems
    for path in sorted(folder.iterdir()):
        if path.suffix.lower() not in {".txt", ".itx"} or path.name.lower().startswith("readme"):
            continue
        try:
            raw = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            problems.append(f"{path.name}: save the file as UTF-8 text, then try again")
            continue
        try:
            records.append(parse_text(path.name, raw, is_itx=path.suffix.lower() == ".itx"))
        except SourceFileError as exc:
            problems.append(f"{path.name}: {exc}")
    return records, problems


def _unique(base: str, taken: set[str]) -> str:
    new, n = base, 2
    while new in taken:
        new, n = f"{base}-{n}", n + 1
    taken.add(new)
    return new


def merge_records(data: dict, records: list[dict]) -> tuple[dict, list[str]]:
    """Return a copy of the content with the records added, plus any problems found."""
    out = copy.deepcopy(data)
    problems: list[str] = []
    if not records:
        return out, problems
    for key in ("sources", "mantras", "scripture", "pujas"):
        out.setdefault(key, [])
    source_ids = {s["id"] for s in out["sources"]}
    taken = {r["id"] for r in out["mantras"]} | {r["id"] for r in out["scripture"]}

    for rec in records:
        if rec["source"]:
            sid = "my-src-" + slug(rec["source"])
            if sid not in source_ids:
                out["sources"].append({**DEFAULT_SOURCE, "id": sid, "title": rec["source"], "url": rec["url"]})
                source_ids.add(sid)
        else:
            sid = DEFAULT_SOURCE["id"]
            if sid not in source_ids:
                out["sources"].append(dict(DEFAULT_SOURCE))
                source_ids.add(sid)

        rid = _unique("my-" + slug(rec["title"]), taken)
        common = {"status": rec["status"], "source_id": sid}
        if rec["kind"] == "mantra":
            out["mantras"].append({
                "id": rid, "name": rec["title"], "original_script": rec["original"],
                "transliteration": rec["transliteration"], "translation": rec["meaning"],
                "audio_url": None, **common,
            })
        else:
            out["scripture"].append({
                "id": rid, "work": rec["work"] or rec["title"], "reference": rec["reference"] or "",
                "original_text": rec["original"], "transliteration": rec["transliteration"],
                "translation": rec["meaning"], "translator": rec["translator"], **common,
            })

        for puja_id, order in rec["links"]:
            puja = next((p for p in out["pujas"] if p["id"] == puja_id), None)
            if puja is None:
                problems.append(f"{rec['file']}: no puja with id '{puja_id}'")
                continue
            hits = [s for v in puja.get("variants", []) for s in v.get("steps", []) if s.get("order") == order]
            if not hits:
                problems.append(f"{rec['file']}: '{puja_id}' has no step {order}")
            for s in hits:
                s["mantra_id"] = rid
    return out, problems


def merge_folder(data: dict, folder: Path) -> tuple[dict, list[str]]:
    records, problems = read_folder(folder)
    merged, more = merge_records(data, records)
    return merged, problems + more


def main() -> None:
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "my_sources"
    records, problems = read_folder(folder)
    print(f"Folder: {folder}")
    if not records and not problems:
        print("No .txt or .itx files found.")
    for r in records:
        preview = (r["original"] or r["meaning"]).replace("\n", " ")[:70]
        links = ", ".join(f"{p} step {n}" for p, n in r["links"]) or "none"
        print(f"\nOK  {r['file']}\n    {r['kind']}: {r['title']} ({r['script']}, {r['status']})"
              f"\n    links: {links}\n    starts: {preview}")
    content = Path(__file__).resolve().parent.parent / "data" / "content.json"
    if content.exists():
        import json
        _, more = merge_records(json.loads(content.read_text(encoding="utf-8")), records)
        problems += more
    for p in problems:
        print(f"\nPROBLEM  {p}")
    print(f"\n{len(records)} file(s) ready, {len(problems)} problem(s).")


if __name__ == "__main__":
    main()
