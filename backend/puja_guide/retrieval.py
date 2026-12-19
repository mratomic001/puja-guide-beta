"""Turn visible library records into searchable chunks and rank them for a question.

This prototype uses BM25 keyword search over chunks built on the fly, which is fine
for a library of a few thousand records. Swap ``Retriever`` for an embedding search
(e.g. pgvector) later; the rest of the pipeline only needs ``search()``.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Optional

from sqlmodel import Session, select

from .config import Settings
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
    visible_statuses,
)
from .traditions import Script, TraditionProfile, festival_applies, match_score

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for", "from",
    "how", "i", "if", "in", "is", "it", "me", "my", "of", "on", "or", "should", "so",
    "that", "the", "this", "to", "we", "what", "when", "where", "which", "who", "why",
    "with", "you", "your", "our", "us", "have", "has", "into", "about", "then",
    "say", "says", "said", "tell", "explain", "mean", "means", "please",
}


def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOPWORDS]


@dataclass
class Chunk:
    id: str  # e.g. "step:12"
    record_kind: str  # "puja", "step", "samagri", "festival", "scripture", "mantra"
    record_id: str
    title: str
    text: str
    source_title: str
    licence: str
    puja_id: Optional[str] = None
    step_order: Optional[int] = None


@dataclass
class ScoredChunk:
    chunk: Chunk
    score: float


@dataclass
class _Index:
    chunks: list[Chunk]
    doc_tokens: list[list[str]] = field(default_factory=list)
    doc_freq: Counter = field(default_factory=Counter)
    avg_len: float = 0.0


class BM25:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.index = _Index(chunks=chunks)
        for chunk in chunks:
            tokens = tokenize(f"{chunk.title} {chunk.text}")
            self.index.doc_tokens.append(tokens)
            self.index.doc_freq.update(set(tokens))
        lengths = [len(t) for t in self.index.doc_tokens]
        self.index.avg_len = (sum(lengths) / len(lengths)) if lengths else 0.0

    def score(self, query: str) -> list[ScoredChunk]:
        terms = tokenize(query)
        n_docs = len(self.index.chunks)
        results = []
        for chunk, tokens in zip(self.index.chunks, self.index.doc_tokens):
            counts = Counter(tokens)
            total = 0.0
            for term in terms:
                if term not in counts:
                    continue
                df = self.index.doc_freq[term]
                idf = math.log((n_docs - df + 0.5) / (df + 0.5) + 1)
                tf = counts[term]
                norm = self.k1 * (1 - self.b + self.b * len(tokens) / (self.index.avg_len or 1))
                total += idf * tf * (self.k1 + 1) / (tf + norm)
            if total > 0:
                results.append(ScoredChunk(chunk, total))
        results.sort(key=lambda r: r.score, reverse=True)
        return results


# --- Building chunks from the library ---------------------------------------


def _mantra_text(mantra: Mantra, script: Script) -> str:
    if script == Script.original and mantra.original_script:
        verse = mantra.original_script
    elif script == Script.english:
        verse = ""
    else:
        verse = mantra.transliteration
    parts = [f"Mantra: {mantra.name}."]
    if verse:
        parts.append(verse)
    if mantra.translation:
        parts.append(f"Meaning: {mantra.translation}")
    return " ".join(parts)


def best_variant(
    session: Session, puja_id: str, profile: TraditionProfile, settings: Settings
) -> Optional[PujaVariant]:
    """The most specific visible variant of a puja for this profile, if any."""
    statuses = visible_statuses(settings)
    variants = session.exec(select(PujaVariant).where(PujaVariant.puja_id == puja_id)).all()
    scored = []
    for v in variants:
        if v.status not in statuses:
            continue
        score = match_score(profile, v.region, v.sub_region, v.sampradaya)
        if score is not None:
            scored.append((score, -(v.id or 0), v))
    if not scored:
        return None
    scored.sort(key=lambda s: (s[0], s[1]), reverse=True)
    return scored[0][2]


def build_chunks(session: Session, profile: TraditionProfile, settings: Settings) -> list[Chunk]:
    statuses = visible_statuses(settings)
    sources = {s.id: s for s in session.exec(select(Source)).all()}

    def src(source_id: Optional[str]) -> tuple[str, str]:
        s = sources.get(source_id or "")
        return (s.title, s.licence) if s else ("Unknown source", "unknown")

    region = session.get(Region, profile.region)
    region_live = bool(region and region.is_live)
    chunks: list[Chunk] = []

    mantras = {m.id: m for m in session.exec(select(Mantra)).all() if m.status in statuses}
    items = {i.id: i for i in session.exec(select(SamagriItem)).all() if i.status in statuses}

    if region_live:
        for puja in session.exec(select(Puja)).all():
            if puja.status not in statuses:
                continue
            variant = best_variant(session, puja.id, profile, settings)
            if variant is None:
                continue
            title, licence = src(variant.source_id or puja.source_id)
            chunks.append(Chunk(
                id=f"puja:{puja.id}", record_kind="puja", record_id=puja.id,
                title=puja.name,
                text=f"{puja.name} ({variant.title}). Deity: {puja.deity or 'n/a'}. "
                     f"Occasion: {puja.occasion or 'n/a'}. {puja.meaning}",
                source_title=title, licence=licence, puja_id=puja.id,
            ))
            steps = session.exec(
                select(Step).where(Step.variant_id == variant.id).order_by(Step.order)
            ).all()
            for step in steps:
                text = f"{puja.name}, step {step.order}: {step.title}. {step.instruction}"
                if step.tips:
                    text += f" Tip: {step.tips}"
                if step.mantra_id and step.mantra_id in mantras:
                    text += " " + _mantra_text(mantras[step.mantra_id], profile.script)
                chunks.append(Chunk(
                    id=f"step:{step.id}", record_kind="step", record_id=str(step.id),
                    title=f"{puja.name}: {step.title}", text=text,
                    source_title=title, licence=licence,
                    puja_id=puja.id, step_order=step.order,
                ))
            links = session.exec(
                select(VariantSamagri).where(VariantSamagri.variant_id == variant.id)
            ).all()
            lines = []
            for link in links:
                item = items.get(link.item_id)
                if item is None:
                    continue
                name = item.english_name + (f" ({item.telugu_name})" if item.telugu_name else "")
                lines.append(f"{name}: {link.quantity or 'as needed'}")
            if lines:
                chunks.append(Chunk(
                    id=f"samagri-list:{variant.id}", record_kind="puja", record_id=puja.id,
                    title=f"{puja.name}: what you need (samagri list)",
                    text=f"What you need for {puja.name} (samagri, items, things to buy, checklist): "
                         + "; ".join(lines) + ".",
                    source_title=title, licence=licence, puja_id=puja.id,
                ))

        dates: dict[str, list[str]] = {}
        for d in session.exec(select(FestivalDate).order_by(FestivalDate.starts_on)).all():
            if d.status in statuses:
                day = f"{d.starts_on.day} {d.starts_on:%B %Y}"
                if d.ends_on:
                    day += f" to {d.ends_on.day} {d.ends_on:%B %Y}"
                dates.setdefault(d.festival_id, []).append(
                    day + (f" ({d.label})" if d.label else "") + (f" [{d.note}]" if d.note else ""))
        for fest in session.exec(select(Festival)).all():
            if fest.status not in statuses or not festival_applies(profile, fest.regions, fest.sub_regions):
                continue
            title, licence = src(fest.source_id)
            on = f" Dates (India): {'; '.join(dates[fest.id])}." if fest.id in dates else ""
            chunks.append(Chunk(
                id=f"festival:{fest.id}", record_kind="festival", record_id=fest.id,
                title=fest.name,
                text=f"{fest.name} festival. Month: {fest.lunar_month or 'n/a'}. "
                     f"When: {fest.tithi_rule or 'n/a'}.{on} {fest.description}",
                source_title=title, licence=licence,
            ))

    for item in items.values():
        title, licence = src(item.source_id)
        text = item.english_name + (f" ({item.telugu_name})" if item.telugu_name else "") + "."
        if item.us_substitutes:
            text += f" Substitutes in the US: {item.us_substitutes}."
        if item.where_to_buy:
            text += f" Where to buy: {item.where_to_buy}."
        if item.safety_note:
            text += f" Safety: {item.safety_note}"
        chunks.append(Chunk(
            id=f"samagri:{item.id}", record_kind="samagri", record_id=item.id,
            title=item.english_name, text=text, source_title=title, licence=licence,
        ))

    for mantra in mantras.values():
        title, licence = src(mantra.source_id)
        chunks.append(Chunk(
            id=f"mantra:{mantra.id}", record_kind="mantra", record_id=mantra.id,
            title=mantra.name, text=_mantra_text(mantra, profile.script),
            source_title=title, licence=licence,
        ))

    for passage in session.exec(select(ScripturePassage)).all():
        if passage.status not in statuses:
            continue
        title, licence = src(passage.source_id)
        verse = passage.original_text if profile.script == Script.original else passage.transliteration
        text = f"{passage.work} {passage.reference}. "
        if verse and profile.script != Script.english:
            text += f"{verse} "
        text += f"Meaning: {passage.translation}"
        chunks.append(Chunk(
            id=f"scripture:{passage.id}", record_kind="scripture", record_id=passage.id,
            title=f"{passage.work} {passage.reference}", text=text,
            source_title=title, licence=licence,
        ))

    return chunks


# Question types that keyword search alone ranks poorly once a puja has many steps
# (every step repeats the puja's name). Matching chunks get a score boost.
NEED_WORDS = {"need", "needed", "items", "item", "samagri", "buy", "bring", "list", "checklist",
              "things", "ingredients", "require", "required", "shopping", "materials"}
WHEN_WORDS = {"when", "date", "dates", "day", "month", "tithi", "celebrated", "falls"}
BOOST = 1.6


def _boost(question: str, ranked: list[ScoredChunk]) -> list[ScoredChunk]:
    words = set(re.findall(r"[a-z]+", question.lower()))
    wants_list = bool(words & NEED_WORDS)
    wants_date = bool(words & WHEN_WORDS)
    if not (wants_list or wants_date):
        return ranked
    for r in ranked:
        if wants_list and r.chunk.id.startswith("samagri-list:"):
            r.score *= BOOST
        if wants_date and r.chunk.record_kind == "festival":
            r.score *= BOOST
    return sorted(ranked, key=lambda r: r.score, reverse=True)


class Retriever:
    def __init__(self, session: Session, settings: Settings):
        self.session, self.settings = session, settings

    def search(
        self,
        question: str,
        profile: TraditionProfile,
        top_k: Optional[int] = None,
        puja_id: Optional[str] = None,
        step_order: Optional[int] = None,
        extra_terms: str = "",
    ) -> tuple[list[ScoredChunk], Optional[Chunk]]:
        """Return (ranked chunks, the current-step chunk if the user is mid-puja)."""
        chunks = build_chunks(self.session, profile, self.settings)
        current = None
        if puja_id is not None and step_order is not None:
            current = next(
                (c for c in chunks if c.record_kind == "step" and c.puja_id == puja_id
                 and c.step_order == step_order),
                None,
            )
        query = question if current is None else f"{question} {current.title}"
        if extra_terms:
            query = f"{query} {extra_terms}"
        ranked = _boost(question, BM25(chunks).score(query))
        if current is not None:
            ranked = [r for r in ranked if r.chunk.id != current.id]
        return ranked[: top_k or self.settings.retrieval_top_k], current
