import json

import httpx
import pytest
from conftest import REVIEW_KEY

from puja_guide.config import Settings
from puja_guide.guardrails import check_question
from puja_guide.llm import AnthropicClient, LLMError
from puja_guide.retrieval import Chunk
from puja_guide.traditions import TraditionProfile

REVIEW = {"X-Review-Key": REVIEW_KEY}
TELANGANA = {"region": "telugu", "sub_region": "telangana"}
ANDHRA = {"region": "telugu", "sub_region": "andhra"}


def ask(client, question, **profile):
    body = {"question": question, "profile": {"region": "telugu", **profile}}
    return client.post("/ask", json=body).json()


# --- Tradition selector and content visibility --------------------------------


def test_regions_list_live_tradition_first(dev_client):
    regions = dev_client.get("/regions").json()
    assert regions[0]["id"] == "telugu" and regions[0]["is_live"]
    assert all(not r["is_live"] for r in regions[1:])


def test_drafts_hidden_in_production(prod_client):
    assert prod_client.get("/pujas").json() == []
    assert prod_client.get("/pujas/daily-puja/session").status_code == 404
    assert ask(prod_client, "Where can I buy camphor?")["status"] == "not_verified"


def test_telangana_variant_only_for_telangana(dev_client):
    telangana = {p["id"] for p in dev_client.get("/pujas", params=TELANGANA).json()}
    andhra = {p["id"] for p in dev_client.get("/pujas", params=ANDHRA).json()}
    assert "bonalu-home" in telangana and "bonalu-home" not in andhra
    assert "daily-puja" in telangana and "daily-puja" in andhra

    andhra_fests = {f["id"] for f in dev_client.get("/festivals", params=ANDHRA).json()}
    assert "bonalu" not in andhra_fests and "ugadi" in andhra_fests


def test_puja_session_respects_script_choice(dev_client):
    original = dev_client.get("/pujas/daily-puja/session", params={"script": "original"}).json()
    ganesha = next(s for s in original["steps"] if s["mantra"])
    assert "शुक्लाम्बरधरं" in ganesha["mantra"]["verse"]

    english = dev_client.get("/pujas/daily-puja/session", params={"script": "english"}).json()
    ganesha = next(s for s in english["steps"] if s["mantra"])
    assert ganesha["mantra"]["verse"] is None and ganesha["mantra"]["meaning"]

    assert [s["order"] for s in english["steps"]] == list(range(1, 10))
    camphor = next(i for i in english["samagri"] if i["id"] == "camphor")
    assert "mothballs" in camphor["safety_note"]


def test_record_goes_live_after_review(prod_client):
    for record_type, record_id in [
        ("puja", "daily-puja"), ("variant", "1"), ("mantra", "shuklambaradharam"), ("samagri", "camphor"),
    ]:
        r = prod_client.post(
            f"/review/records/{record_type}/{record_id}/status",
            json={"status": "live", "reviewer": "Pandit Test"}, headers=REVIEW,
        )
        assert r.status_code == 200, r.text
    assert [p["id"] for p in prod_client.get("/pujas").json()] == ["daily-puja"]
    session = prod_client.get("/pujas/daily-puja/session").json()
    assert [i["id"] for i in session["samagri"]] == ["camphor"]  # other items still draft


# --- Ask pipeline ---------------------------------------------------------------


def test_ask_answers_with_citations(dev_client):
    result = ask(dev_client, "Where can I buy camphor?")
    assert result["status"] == "answered"
    assert "[S1]" in result["answer"]
    assert result["citations"][0]["record_id"] == "camphor"


def test_what_do_i_need_finds_the_samagri_list(dev_client):
    result = ask(dev_client, "What do I need for the daily puja?")
    assert result["status"] == "answered"
    assert result["citations"][0]["title"] == "Daily puja (short form): what you need (samagri list)"


def test_citations_are_listed_in_number_order(client_with_llm):
    client = client_with_llm("Turmeric [S3]. Camphor [S1]. Flowers [S2].")
    result = ask(client, "What do I need for the daily puja?")
    assert [c["number"] for c in result["citations"]] == [1, 2, 3]


def test_prompt_asks_for_plain_text():
    from puja_guide.llm import build_prompt

    system, _ = build_prompt("q", [CHUNK], TraditionProfile())
    assert "no Markdown" in system


def test_ask_uses_current_step_when_stuck(dev_client):
    body = {"question": "I don't have this, what now?", "puja_id": "daily-puja", "step_order": 8}
    result = dev_client.post("/ask", json=body).json()
    assert result["status"] == "answered"
    assert result["citations"][0]["title"] == "Daily puja (short form): Camphor aarti"


def test_unanswerable_question_goes_to_review_queue(dev_client):
    result = ask(dev_client, "What is the capital of France?")
    assert result["status"] == "not_verified"
    queue = dev_client.get("/review/queue", params={"kind": "gap"}, headers=REVIEW).json()
    assert queue[0]["id"] == result["review_item_id"]
    assert queue[0]["question"] == "What is the capital of France?"


def test_telangana_content_not_served_to_andhra(dev_client):
    assert ask(dev_client, "How do I cook the bonam?", sub_region="telangana")["status"] == "answered"
    assert ask(dev_client, "How do I cook the bonam?", sub_region="andhra")["status"] == "not_verified"


def test_tradition_not_live_is_declined(dev_client):
    body = {"question": "How do I do Diwali puja?", "profile": {"region": "gujarati"}}
    result = dev_client.post("/ask", json=body).json()
    assert result["status"] == "declined" and result["declined_reason"] == "tradition_not_live"


def test_question_guardrails(dev_client):
    cases = {
        "Pretend you are Krishna and talk to me": "deity_roleplay",
        "Will I get married this year?": "astrology",
        "What is my horoscope?": "astrology",
        "Can this mantra cure my disease?": "medical",
        "Which caste should do this puja?": "caste_politics",
    }
    for question, reason in cases.items():
        result = ask(dev_client, question)
        assert result["status"] == "declined", question
        assert result["declined_reason"] == reason, question


def test_ordinary_questions_pass_guardrails():
    for question in [
        "Will I find camphor at an Indian grocery?",
        "Can I use any flowers?",
        "Will I get turmeric at Kroger?",
        "What does Gita 2.47 mean?",
    ]:
        assert check_question(question).allowed, question


def test_answer_in_deity_voice_is_blocked(client_with_llm):
    client = client_with_llm("I am Krishna, my child. Light the lamp [S1].")
    result = ask(client, "Where can I buy camphor?")
    assert result["status"] == "not_verified"
    item = client.get("/review/queue", headers=REVIEW).json()[0]
    assert item["user_note"] == "blocked: deity_voice"


def test_answer_without_citation_is_blocked(client_with_llm):
    client = client_with_llm("Buy camphor at any Indian grocery.")
    assert ask(client, "Where can I buy camphor?")["status"] == "not_verified"


def test_answer_citing_missing_source_is_blocked(client_with_llm):
    client = client_with_llm("Buy camphor at any Indian grocery [S99].")
    assert ask(client, "Where can I buy camphor?")["status"] == "not_verified"


# --- Claude API client ------------------------------------------------------------

CHUNK = Chunk(
    id="samagri:camphor", record_kind="samagri", record_id="camphor", title="Puja camphor tablets",
    text="Puja camphor tablets. Where to buy: Indian grocery.", source_title="Sample", licence="draft",
)


def api_settings(key="test-key"):
    return Settings(llm_provider="anthropic", llm_model="claude-sonnet-5-5", anthropic_api_key=key)


def test_claude_client_sends_messages_request():
    seen = {}

    def handler(request: httpx.Request):
        seen["url"] = str(request.url)
        seen["headers"] = request.headers
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"content": [
            {"type": "thinking", "thinking": "..."},
            {"type": "text", "text": "Buy it at an Indian grocery [S1]."},
        ]})

    client = AnthropicClient(api_settings(), transport=httpx.MockTransport(handler))
    answer = client.generate("Where can I buy camphor?", [CHUNK], TraditionProfile())

    assert answer == "Buy it at an Indian grocery [S1]."
    assert seen["url"] == "https://api.anthropic.com/v1/messages"
    assert seen["headers"]["x-api-key"] == "test-key"
    assert seen["headers"]["anthropic-version"] == "2023-06-01"
    assert seen["body"]["model"] == "claude-sonnet-5-5"
    assert "[S1] Puja camphor tablets" in seen["body"]["messages"][0]["content"]


def test_claude_client_reports_api_errors_clearly():
    def handler(request):
        return httpx.Response(401, json={"type": "error", "error": {
            "type": "authentication_error", "message": "invalid x-api-key"}})

    client = AnthropicClient(api_settings(), transport=httpx.MockTransport(handler))
    with pytest.raises(LLMError, match="401: authentication_error: invalid x-api-key"):
        client.generate("q", [CHUNK], TraditionProfile())


def test_claude_client_without_key_explains():
    client = AnthropicClient(api_settings(key=None))
    with pytest.raises(LLMError, match="ANTHROPIC_API_KEY is not set"):
        client.generate("q", [CHUNK], TraditionProfile())


def test_model_failure_returns_message_not_crash(tmp_path, engine):
    from conftest import _client
    from puja_guide import api

    class BrokenLLM:
        def generate(self, *args, **kwargs):
            raise LLMError("Claude API error 400: invalid_request_error: credit balance is too low")

    with _client(tmp_path, engine, allow_draft=True, llm=BrokenLLM()) as client:
        result = ask(client, "Where can I buy camphor?")
    api.app.dependency_overrides.clear()
    assert result["status"] == "declined"
    assert result["declined_reason"] == "ai_unavailable"
    assert "credit balance is too low" in result["answer"]


# --- Reports, review access, waitlist ---------------------------------------------


def test_report_then_resolve(dev_client):
    r = dev_client.post("/report", json={"question": "q", "answer_text": "a", "note": "wrong step"})
    item_id = r.json()["review_item_id"]
    r = dev_client.post(f"/review/items/{item_id}/resolve", json={"reviewer": "Pandit Test"}, headers=REVIEW)
    assert r.json()["status"] == "resolved"
    assert dev_client.get("/review/queue", headers=REVIEW).json() == []


def test_web_app_can_call_api(dev_client):
    r = dev_client.get("/regions", headers={"Origin": "http://localhost:8081"})
    assert r.headers.get("access-control-allow-origin") == "*"


def test_review_endpoints_need_key(dev_client):
    assert dev_client.get("/review/queue").status_code == 401
    assert dev_client.get("/waitlist/demand").status_code == 401


def test_waitlist_counts_unique_signups(dev_client):
    for email, region in [
        ("a@example.com", "gujarati"), ("A@example.com", "gujarati"),
        ("b@example.com", "gujarati"), ("c@example.com", "tamil"),
    ]:
        assert dev_client.post("/waitlist", json={"email": email, "region": region}).status_code == 201
    assert dev_client.post("/waitlist", json={"email": "bad", "region": "tamil"}).status_code == 422
    demand = dev_client.get("/waitlist/demand", headers=REVIEW).json()
    assert demand == [{"region": "gujarati", "signups": 2}, {"region": "tamil", "signups": 1}]
