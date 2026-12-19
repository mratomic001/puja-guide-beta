"""Load content from a JSON file into the database.

    python -m puja_guide.seed                             # load data/sample_content.json
    python -m puja_guide.seed data/content.json --replace # swap in new content, keep feedback/stats
    python -m puja_guide.seed --reset                     # drop ALL tables first (wipes everything)
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, select

from .db import get_engine, init_db
from .models import (
    Festival,
    FestivalDate,
    Mantra,
    Puja,
    PujaVariant,
    Region,
    SamagriItem,
    ScripturePassage,
    Source,
    Step,
    VariantSamagri,
)

DEFAULT_FILE = Path(__file__).resolve().parent.parent / "data" / "sample_content.json"


# Content tables, children first, so deleting in this order respects foreign keys.
CONTENT_TABLES = [
    VariantSamagri, Step, PujaVariant, Puja, Mantra, SamagriItem,
    FestivalDate, Festival, ScripturePassage, Region, Source,
]


def _insert_content(session: Session, data: dict) -> None:
    for row in data.get("sources", []):
        session.add(Source(**row))
    for row in data.get("regions", []):
        session.add(Region(**row))
    session.flush()
    for row in data.get("mantras", []):
        session.add(Mantra(**row))
    for row in data.get("samagri", []):
        session.add(SamagriItem(**row))
    for row in data.get("festivals", []):
        session.add(Festival(**row))
    for row in data.get("scripture", []):
        session.add(ScripturePassage(**row))
    session.flush()
    for row in data.get("festival_dates", []):
        row = dict(row)
        starts, ends = row.pop("date"), row.pop("end_date", None)
        session.add(FestivalDate(starts_on=date.fromisoformat(starts),
                                 ends_on=date.fromisoformat(ends) if ends else None, **row))
    session.flush()

    for puja_row in data.get("pujas", []):
        puja_row = dict(puja_row)
        variants = puja_row.pop("variants", [])
        session.add(Puja(**puja_row))
        session.flush()
        for variant_row in variants:
            variant_row = dict(variant_row)
            steps = variant_row.pop("steps", [])
            samagri = variant_row.pop("samagri", [])
            variant = PujaVariant(puja_id=puja_row["id"], **variant_row)
            session.add(variant)
            session.flush()
            for step_row in steps:
                session.add(Step(variant_id=variant.id, **step_row))
            for item_row in samagri:
                session.add(VariantSamagri(variant_id=variant.id, **item_row))


def load_content(data: dict, engine: Engine) -> None:
    """Load content into an empty database."""
    with Session(engine) as session:
        if session.exec(select(Source)).first() is not None:
            raise RuntimeError("Database already has content. Use --replace to swap it.")
        _insert_content(session, data)
        session.commit()


def replace_content(data: dict, engine: Engine) -> None:
    """Swap all content in one transaction. Feedback, stats, waitlist and the review queue stay."""
    with Session(engine) as session:
        for table in CONTENT_TABLES:
            session.exec(delete(table))
        session.flush()
        _insert_content(session, data)
        session.commit()


def load_file(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", default=str(DEFAULT_FILE))
    parser.add_argument("--replace", action="store_true", help="swap content, keep feedback/stats/review queue")
    parser.add_argument("--reset", action="store_true", help="drop and recreate ALL tables (wipes everything)")
    args = parser.parse_args()

    engine = get_engine()
    if args.reset:
        SQLModel.metadata.drop_all(engine)
    init_db(engine)
    data = load_file(args.file)
    if args.replace:
        replace_content(data, engine)
    else:
        load_content(data, engine)
    print(f"Loaded content from {args.file}")


if __name__ == "__main__":
    main()
