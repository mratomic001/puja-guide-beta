"""Ask should handle questions in everyday words and 'why/what can I learn' questions."""

import json

import httpx

from conftest import _client
from puja_guide import api
from puja_guide.config import Settings
from puja_guide.llm import AnthropicClient, build_prompt
from puja_guide.retrieval import Chunk
from puja_guide.traditions import TraditionProfile

CHUNK = Chunk(id="scripture:x", record_kind="scripture", record_id="x", title="Bhagavad Gita 2.47",
              text="Krishna: You have a right to your actions alone, never to their fruits.",
              source_title="Sample", licence="draft")


def ask(client, question):
    return client.post("/ask", json={"question": question, "profile": {"region": "telugu"}}).json()


def test_prompt_allows_explaining_and_applying_but_keeps_rituals_strict():
    system, _ = build_prompt("q", [CHUNK], TraditionProfile())
    assert "how a teaching applies to someone's life" in system
    assert "Don't add steps, items or rules of your own" in system
    assert "only when none of the sources or attachments relate" in system
    assert "Tell me about this" in system


class ExpandingLLM:
    """Fake model: the question shares no words with the library; the search terms do."""

    def __init__(self, terms="turmeric kumkum flowers", fail=False):
        self.terms, self.fail, self.seen_sources = terms, fail, []

    def search_terms(self, question):
        if self.fail:
            raise RuntimeError("search model unavailable")
        return self.terms

    def generate(self, question, sources, profile, current_step=None):
        self.seen_sources = [s.title for s in sources]
        return "Here is what the sources say [S1]."


def _run(tmp_path, engine, llm, question):
    with _client(tmp_path, engine, allow_draft=True, llm=llm) as client:
        result = ask(client, question)
    api.app.dependency_overrides.clear()
    return result


QUESTION = "What do grandmas smear on foreheads?"  # shares no keywords with the library


def test_search_terms_find_passages_for_everyday_wording(tmp_path, engine):
    assert _run(tmp_path, engine, ExpandingLLM(terms=""), QUESTION)["status"] == "not_verified"
    llm = ExpandingLLM(terms="kumkum turmeric")
    assert _run(tmp_path, engine, llm, QUESTION)["status"] == "answered"
    assert llm.seen_sources  # the model was given the matching passages


def test_failed_search_terms_fall_back_to_the_question(tmp_path, engine):
    result = _run(tmp_path, engine, ExpandingLLM(fail=True), "What is the capital of France?")
    assert result["status"] == "not_verified"  # still answers normally, just without the extra terms


def test_claude_search_terms_use_the_small_model():
    seen = {}

    def handler(request: httpx.Request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"content": [{"type": "text", "text": "karma yoga duty 2.47 2.48"}]})

    settings = Settings(llm_provider="anthropic", llm_model="claude-sonnet-5-5",
                        llm_search_model="claude-haiku-5-5", anthropic_api_key="k")
    client = AnthropicClient(settings, transport=httpx.MockTransport(handler))
    assert client.search_terms("How do I do my job without stress?") == "karma yoga duty 2.47 2.48"
    assert seen["body"]["model"] == "claude-haiku-5-5" and seen["body"]["max_tokens"] <= 200


def test_search_terms_can_be_switched_off():
    def handler(request):  # pragma: no cover - must not be called
        raise AssertionError("no request expected")

    settings = Settings(llm_provider="anthropic", llm_search_model="none", anthropic_api_key="k")
    client = AnthropicClient(settings, transport=httpx.MockTransport(handler))
    assert client.search_terms("anything") == ""
