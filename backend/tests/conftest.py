"""Test fixtures. Set TEST_DATABASE_URL to run the whole suite against Postgres."""

import dataclasses
import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlmodel import SQLModel

from puja_guide import api
from puja_guide.config import Settings
from puja_guide.db import init_db, make_engine, set_engine
from puja_guide.llm import OfflineClient
from puja_guide.seed import DEFAULT_FILE, load_content

REVIEW_KEY = "test-review-key"


def make_settings(tmp_path: Path, allow_draft: bool, **overrides) -> Settings:
    base = Settings(
        database_url=f"sqlite:///{tmp_path}/test.db",
        allow_draft_content=allow_draft,
        llm_provider="offline",
        llm_model="none",
        anthropic_api_key=None,
        retrieval_top_k=5,
        min_match_score=1.0,
        review_api_key=REVIEW_KEY,
        cors_origins=["*"],
        invite_codes=[],
        ask_daily_limit=30,
        ask_global_daily_limit=500,
        content_file=None,
    )
    return dataclasses.replace(base, **overrides)


def _make_engine(tmp_path):
    url = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{tmp_path}/test.db"
    eng = make_engine(url)
    SQLModel.metadata.drop_all(eng)
    return eng


@pytest.fixture
def empty_engine(tmp_path):
    eng = _make_engine(tmp_path)
    set_engine(eng)
    init_db(eng)
    yield eng
    eng.dispose()


@pytest.fixture
def engine(empty_engine):
    load_content(json.loads(Path(DEFAULT_FILE).read_text(encoding="utf-8")), empty_engine)
    return empty_engine


def _client(tmp_path, engine, allow_draft, llm=None, **overrides):
    settings = make_settings(tmp_path, allow_draft, **overrides)
    api.app.dependency_overrides[api.settings_dep] = lambda: settings
    api.app.dependency_overrides[api.llm_dep] = lambda: (llm or OfflineClient())
    return TestClient(api.app)


@pytest.fixture
def dev_client(tmp_path, engine):
    """Drafts visible, as in local development."""
    with _client(tmp_path, engine, allow_draft=True) as client:
        yield client
    api.app.dependency_overrides.clear()


@pytest.fixture
def prod_client(tmp_path, engine):
    """Only live records visible, as in production."""
    with _client(tmp_path, engine, allow_draft=False) as client:
        yield client
    api.app.dependency_overrides.clear()


@pytest.fixture
def beta_client(tmp_path, engine):
    """Factory: a dev client with beta settings (invite codes, limits) overridden."""
    clients = []

    def factory(**overrides):
        client = _client(tmp_path, engine, allow_draft=True, **overrides)
        client.__enter__()
        clients.append(client)
        return client

    yield factory
    for client in clients:
        client.__exit__(None, None, None)
    api.app.dependency_overrides.clear()


@pytest.fixture
def client_with_llm(tmp_path, engine):
    """Factory: a dev client whose LLM returns a fixed answer."""
    clients = []

    def factory(answer_text: str):
        class FixedLLM:
            def generate(self, question, sources, profile, current_step=None):
                return answer_text

        client = _client(tmp_path, engine, allow_draft=True, llm=FixedLLM())
        client.__enter__()
        clients.append(client)
        return client

    yield factory
    for client in clients:
        client.__exit__(None, None, None)
    api.app.dependency_overrides.clear()
