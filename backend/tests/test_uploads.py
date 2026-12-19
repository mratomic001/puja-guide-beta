"""Photos and files attached in Ask."""

import base64
import json

import httpx

from puja_guide.config import Settings
from puja_guide.guardrails import check_answer
from puja_guide.llm import AnthropicClient, PreparedAttachment, build_prompt
from puja_guide.traditions import TraditionProfile

PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
PDF = base64.b64encode(b"%PDF-1.4 tiny").decode()


def ask(client, question, attachments, **extra):
    body = {"question": question, "profile": {"region": "telugu"}, "attachments": attachments, **extra}
    return client.post("/ask", json=body)


def photo(name="item.png", data=PNG, media_type="image/png"):
    return {"name": name, "media_type": media_type, "data": data}


def test_photo_question_is_answered_from_the_upload(dev_client):
    result = ask(dev_client, "What is this?", [photo()]).json()
    assert result["status"] == "answered"
    assert result["citations"][0]["record_kind"] == "attachment"
    assert result["citations"][0]["title"] == "item.png"
    assert result["citations"][0]["source_title"] == "Your photo"


def test_upload_problems_get_a_friendly_message(dev_client):
    zip_file = ask(dev_client, "What is this?", [photo("a.zip", media_type="application/zip")]).json()
    assert zip_file["status"] == "declined" and zip_file["declined_reason"] == "attachment_invalid"
    assert "photos (JPEG, PNG, WebP or GIF), PDFs and text files" in zip_file["answer"]

    broken = ask(dev_client, "What is this?", [photo(data="not base64!!")]).json()
    assert "didn't upload properly" in broken["answer"]

    big = base64.b64encode(b"x" * 5_000_001).decode()
    too_big = ask(dev_client, "What is this?", [photo("big.jpg", big, "image/jpeg")]).json()
    assert "too large" in too_big["answer"] and "5 MB" in too_big["answer"]


def test_at_most_four_uploads(dev_client):
    assert ask(dev_client, "What are these?", [photo()] * 5).status_code == 422


def test_uploads_still_pass_the_question_guardrails(dev_client):
    result = ask(dev_client, "What is my horoscope?", [photo()]).json()
    assert result["status"] == "declined" and result["declined_reason"] == "astrology"


def test_answer_may_cite_uploads_but_only_real_ones():
    assert check_answer("This is a kalasham [A1].", n_sources=0, n_attachments=1).allowed
    assert check_answer("See [A2].", n_sources=0, n_attachments=1).category == "bad_citation"
    assert check_answer("Nothing cited.", n_sources=2, n_attachments=1).category == "no_citation"


def test_text_files_go_into_the_prompt_and_photos_are_listed():
    uploads = [PreparedAttachment("A1", "katha.txt", "text/plain", "", text="Om Sri Satyanarayana"),
               PreparedAttachment("A2", "altar.jpg", "image/jpeg", PNG)]
    system, user = build_prompt("Summarise", [], TraditionProfile(), attachments=uploads)
    assert "[A1] katha.txt (text file)\nOm Sri Satyanarayana" in user
    assert "[A2] altar.jpg (photo)" in user
    assert "Sources: none matched" in user
    assert "Don't identify real people from their faces" in system


def test_claude_receives_images_and_pdfs_as_content_blocks():
    seen = []

    def handler(request: httpx.Request):
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"content": [{"type": "text", "text": "A brass kalasham [A1]."}]})

    settings = Settings(llm_provider="anthropic", llm_model="claude-sonnet-5-5",
                        llm_search_model="claude-haiku-5-5", anthropic_api_key="k")
    client = AnthropicClient(settings, transport=httpx.MockTransport(handler))
    uploads = [PreparedAttachment("A1", "pot.png", "image/png", PNG),
               PreparedAttachment("A2", "vidhi.pdf", "application/pdf", PDF)]
    client.search_terms("What is this?", uploads)
    client.generate("What is this?", [], TraditionProfile(), attachments=uploads)
    search, answer = seen
    assert search["model"] == "claude-haiku-5-5"
    for body in (search, answer):
        blocks = body["messages"][0]["content"]
        assert [b["type"] for b in blocks] == ["image", "document", "text"]
        assert blocks[0]["source"] == {"type": "base64", "media_type": "image/png", "data": PNG}
        assert blocks[1]["source"]["media_type"] == "application/pdf"


def test_questions_without_uploads_send_plain_text():
    seen = []

    def handler(request: httpx.Request):
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"content": [{"type": "text", "text": "ok [S1]"}]})

    settings = Settings(llm_provider="anthropic", anthropic_api_key="k")
    AnthropicClient(settings, transport=httpx.MockTransport(handler)).generate("q", [], TraditionProfile())
    assert isinstance(seen[0]["messages"][0]["content"], str)
