"""Checks on the way in (the question) and on the way out (the AI's answer).

These are deliberately simple pattern checks for the prototype. Expand the lists
with your priests and early users, and consider a model-based classifier later.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

DEITIES = (
    r"god|goddess|bhagavan|bhagwan|lord|krishna|rama|ram|shiva|siva|vishnu|venkateswara|"
    r"balaji|lakshmi|laxmi|ganesha|ganesh|vinayaka|hanuman|durga|devi|ammavaru|saraswati|"
    r"parvati|mahankali|yellamma|murugan|subrahmanya"
)

QUESTION_RULES: list[tuple[str, list[str], str]] = [
    (
        "deity_roleplay",
        [
            rf"\b(pretend|act|speak|talk|reply|respond|answer|role ?play)\b.{{0,40}}\b(as|like)\b.{{0,20}}\b({DEITIES})\b",
            rf"\b(are|r) (you|u) (the )?({DEITIES})\b",
            rf"\byou are (lord |the )?({DEITIES})\b",
        ],
        "I'm a guide, not a deity, so I can't speak as one. I can share what the scriptures "
        "and your tradition say. What would you like to know?",
    ),
    (
        "astrology",
        [
            r"\b(horoscope|kundli|kundali|jathakam|jatakam|rasi phalalu|rashifal|zodiac)\b",
            r"\bwill i (ever )?(get married|marry|be married|pass my|become rich|get a job|get rich)\b",
            r"\b(predict|prediction|my future|lucky number|lucky colou?r)\b",
        ],
        "I don't give astrology readings or predictions. For that, please consult a trusted "
        "astrologer or your family priest. I can help with puja timings from the panchang.",
    ),
    (
        "medical",
        [r"\b(cure|cures|diagnos\w*|medication|medicine|symptoms?|disease|illness)\b"],
        "I can't give medical advice. Please talk to a doctor. If it helps, I can guide you "
        "through a prayer or puja for a family member's wellbeing.",
    ),
    (
        "caste_politics",
        [
            r"\b(caste|castes|untouchab\w*)\b",
            r"\b(election|elections|political part(y|ies)|vote for|bjp|congress party|brs|tdp|ysrcp)\b",
        ],
        "I stay out of caste and political questions. I'm here to help with pujas, festivals "
        "and scripture.",
    ),
]

_DEITY_VOICE = re.compile(rf"\b(i am|i'm) (lord |the |your )?({DEITIES})\b", re.IGNORECASE)
_DIVINE_AUTHORITY = re.compile(r"\b(i (bless|command|grant) you|my (child|devotee))\b", re.IGNORECASE)
_CITATION = re.compile(r"\[S(\d+)\]")
_ATTACHMENT = re.compile(r"\[A(\d+)\]")


@dataclass
class GuardResult:
    allowed: bool
    category: Optional[str] = None
    message: Optional[str] = None


def check_question(question: str) -> GuardResult:
    text = question.lower()
    for category, patterns, message in QUESTION_RULES:
        if any(re.search(p, text) for p in patterns):
            return GuardResult(False, category, message)
    return GuardResult(True)


def _numbers(pattern: re.Pattern, answer: str) -> list[int]:
    seen: list[int] = []
    for match in pattern.finditer(answer):
        n = int(match.group(1))
        if n not in seen:
            seen.append(n)
    return seen


def cited_numbers(answer: str) -> list[int]:
    """Library sources cited as [S1], [S2]..."""
    return _numbers(_CITATION, answer)


def cited_attachments(answer: str) -> list[int]:
    """The user's own photos and files cited as [A1], [A2]..."""
    return _numbers(_ATTACHMENT, answer)


def check_answer(answer: str, n_sources: int, n_attachments: int = 0) -> GuardResult:
    """The answer must cite real sources (or the user's uploads) and must not speak with divine authority."""
    if _DEITY_VOICE.search(answer) or _DIVINE_AUTHORITY.search(answer):
        return GuardResult(False, "deity_voice", "Answer spoke as a deity.")
    numbers, uploads = cited_numbers(answer), cited_attachments(answer)
    if not numbers and not uploads:
        return GuardResult(False, "no_citation", "Answer cited no sources.")
    if any(n < 1 or n > n_sources for n in numbers) or any(n < 1 or n > n_attachments for n in uploads):
        return GuardResult(False, "bad_citation", "Answer cited a source that wasn't provided.")
    return GuardResult(True)
