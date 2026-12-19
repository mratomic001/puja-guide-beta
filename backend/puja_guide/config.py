"""App settings, read from environment variables (see .env.example)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    database_url: str = field(
        default_factory=lambda: os.getenv("DATABASE_URL", "sqlite:///./puja_guide.db")
    )
    # Only "live" (priest-approved) records reach users. For local development
    # you can let draft records through so the sample content is usable.
    allow_draft_content: bool = field(
        default_factory=lambda: _bool("ALLOW_DRAFT_CONTENT", False)
    )
    # "anthropic" uses the Claude API; "offline" stitches retrieved text together
    # without calling any model (handy for tests and demos with no API key).
    llm_provider: str = field(default_factory=lambda: os.getenv("LLM_PROVIDER", "offline"))
    llm_model: str = field(default_factory=lambda: os.getenv("LLM_MODEL", "claude-sonnet-5-5"))
    # A small, fast model that turns each question into search keywords before retrieval.
    # Set LLM_SEARCH_MODEL=none to switch this off.
    llm_search_model: str = field(default_factory=lambda: os.getenv("LLM_SEARCH_MODEL", "claude-haiku-5-5"))
    anthropic_api_key: str | None = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY"))
    # How many library chunks the AI sees per question.
    retrieval_top_k: int = field(default_factory=lambda: int(os.getenv("RETRIEVAL_TOP_K", "8")))
    # Minimum BM25 score for the best chunk to count as a "verified match".
    # Tune this once the real library is loaded.
    min_match_score: float = field(
        default_factory=lambda: float(os.getenv("MIN_MATCH_SCORE", "1.0"))
    )
    # Shared secret for the priest review endpoints (sent as the X-Review-Key header).
    # Leave unset only for local development.
    review_api_key: str | None = field(default_factory=lambda: os.getenv("REVIEW_API_KEY"))
    # Web origins allowed to call the API (comma-separated). "*" is fine for local
    # development; set your real website's address in production.
    cors_origins: list[str] = field(
        default_factory=lambda: [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]
    )
    # Beta access: comma-separated invite codes, one per tester or family
    # (e.g. "RAO-FAMILY,PRIYA-2027"). Empty = no code needed (local development).
    invite_codes: list[str] = field(
        default_factory=lambda: [
            c.strip().upper() for c in os.getenv("INVITE_CODES", "").split(",") if c.strip()
        ]
    )
    # Cost guards: questions per invite code per day, and for everyone combined.
    ask_daily_limit: int = field(default_factory=lambda: int(os.getenv("ASK_DAILY_LIMIT", "30")))
    ask_global_daily_limit: int = field(
        default_factory=lambda: int(os.getenv("ASK_GLOBAL_DAILY_LIMIT", "500"))
    )
    # Content file to load into the database every time the server starts
    # (e.g. "data/content.json"). Replaces content only; feedback, stats and the
    # review queue are kept. Leave unset locally and use `python -m puja_guide.seed`.
    content_file: str | None = field(default_factory=lambda: os.getenv("CONTENT_FILE") or None)
    # Texts you drop in this folder are added on top of CONTENT_FILE at start-up.
    my_sources_dir: str = field(default_factory=lambda: os.getenv("MY_SOURCES_DIR", "my_sources"))


def get_settings() -> Settings:
    return Settings()
