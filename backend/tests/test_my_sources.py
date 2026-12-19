import dataclasses
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from puja_guide import api
from puja_guide.my_sources import merge_folder, parse_text, read_folder
from puja_guide.seed import DEFAULT_FILE

from conftest import make_settings

pytest.importorskip("indic_transliteration")  # installed on Render; optional on Windows

SAMPLE = json.loads(Path(DEFAULT_FILE).read_text(encoding="utf-8"))


def write(folder: Path, name: str, text: str) -> None:
    folder.mkdir(exist_ok=True)
    (folder / name).write_text(text, encoding="utf-8")


def test_devanagari_becomes_telugu_with_easy_letters():
    rec = parse_text("x.txt", "title: Shiva\nmeaning: Salutations to Shiva\n---\nॐ नमः शिवाय ॥")
    assert rec["kind"] == "mantra"
    assert rec["original"].startswith("ఓం నమః శివాయ")
    assert rec["transliteration"].startswith("om namah shivaaya")
    assert rec["meaning"] == "Salutations to Shiva"


def test_english_text_defaults_to_scripture():
    rec = parse_text("rama-birth.txt", "King Dasharatha prayed for children.")
    assert rec["kind"] == "scripture" and rec["title"] == "Rama birth"
    assert rec["meaning"].startswith("King Dasharatha")


def test_itx_file_from_sanskritdocuments():
    itx = ("% comment line\n\\begin{document}\n\\itxtitle{.. gaNesha nAmAvalI ..}##\n"
           "OM gajAnanAya namaH |\nOM ga\\-NAdhyakShAya namaH || 2 ||\n\\end{document}\n")
    rec = parse_text("g.itx", itx, is_itx=True)
    assert rec["original"] == "ఓం గజాననాయ నమః ।\nఓం గణాధ్యక్షాయ నమః ॥ ౨ ॥"
    assert rec["title"].lower().startswith("ganesha")


def test_merge_links_step_adds_source_and_keeps_input(tmp_path):
    folder = tmp_path / "my_sources"
    write(folder, "names.txt", "title: Ganesha names\nsource: My book\nlink: daily-puja 2\n---\nॐ गं गणपतये नमः")
    write(folder, "README.txt", "ignored")
    merged, problems = merge_folder(SAMPLE, folder)
    assert problems == []
    mantra = next(m for m in merged["mantras"] if m["id"] == "my-ganesha-names")
    assert mantra["source_id"] == "my-src-my-book" and mantra["status"] == "draft"
    step = next(s for v in next(p for p in merged["pujas"] if p["id"] == "daily-puja")["variants"]
                for s in v["steps"] if s["order"] == 2)
    assert step["mantra_id"] == "my-ganesha-names"
    assert not any(m["id"] == "my-ganesha-names" for m in SAMPLE["mantras"])  # input untouched


def test_bad_files_are_reported_not_fatal(tmp_path):
    folder = tmp_path / "my_sources"
    write(folder, "kind.txt", "kind: poem\n---\nhello")
    write(folder, "link.txt", "link: no-such-puja 1\n---\nॐ")
    write(folder, "empty.txt", "title: nothing\n---\n")
    (folder / "latin1.txt").write_bytes("caf\xe9".encode("latin-1"))
    records, problems = read_folder(folder)
    merged, more = merge_folder(SAMPLE, folder)
    joined = " ".join(problems + more)
    assert "kind must be" in joined and "no text" in joined and "UTF-8" in joined
    assert "no puja with id 'no-such-puja'" in joined


def test_server_start_loads_folder(tmp_path, empty_engine, monkeypatch):
    content = tmp_path / "content.json"
    content.write_text(json.dumps(SAMPLE), encoding="utf-8")
    folder = tmp_path / "my_sources"
    write(folder, "lakshmi.txt", "title: Lakshmi prayer\nmeaning: A prayer to Lakshmi\n---\nॐ महालक्ष्म्यै नमः")
    settings = make_settings(tmp_path, allow_draft=True, content_file=str(content), my_sources_dir=str(folder))
    monkeypatch.setattr(api, "get_settings", lambda: settings)
    api.app.dependency_overrides[api.settings_dep] = lambda: settings
    try:
        with TestClient(api.app) as client:
            body = client.post("/ask", json={"question": "Lakshmi prayer", "profile": {"region": "telugu"}}).json()
        assert any("Lakshmi prayer" in c["title"] for c in body["citations"])
    finally:
        api.app.dependency_overrides.clear()
