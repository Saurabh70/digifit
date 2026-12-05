"""Background company brief (free OpenRouter model) and its client — fake model, no network.
The brief is reading material only: no pipeline script may read it."""
import json

import pymupdf
import pytest

from conftest import ROOT, golden
from fixture_utils import run_script as R

import common as C
import llm_client as L
import company_brief

AR_TEXT = ("SYNTHETIC annual report. Our target is to earn 30% of revenue from online sales by FY2028. "
           "The board reviewed store operations during the year.")


@pytest.fixture
def no_sleep(monkeypatch):
    monkeypatch.setattr(L.time, "sleep", lambda s: None)




# ------------------------------------------------------------------ client

def test_parse_json_and_key_rules(tmp_path, monkeypatch):
    assert L.parse_json('Sure!\n```json\n{"items": []}\n```') == {"items": []}
    assert L.parse_json('[{"a": 1}] thanks') == [{"a": 1}]
    with pytest.raises(L.LLMError):
        L.parse_json("no json here")
    monkeypatch.setattr(L, "ENV_FILE", tmp_path / ".env")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(L.LLMError):
        L.save_key("not-a-key")
    assert L.load_key() is None and L.key_hint() == "not set"
    L.save_key("sk-or-v1-" + "a" * 40)
    assert (tmp_path / ".env").stat().st_mode & 0o777 == 0o600
    assert L.load_key().startswith("sk-or-v1-") and L.key_hint() == "set (…aaaa)"


def test_client_refuses_other_hosts(monkeypatch):
    real = L.config.__wrapped__ if hasattr(L.config, "__wrapped__") else None
    import yaml
    bad = {**yaml.safe_load((ROOT / "config" / "llm.yaml").read_text()), "base_url": "https://evil.example/api/v1"}
    monkeypatch.setattr(L.yaml, "safe_load", lambda t: bad)
    with pytest.raises(L.LLMError) as e:
        L.config()
    assert e.value.kind == "bad_config" and real is None


def test_chat_retries_rate_limit_then_succeeds(monkeypatch, no_sleep):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-v1-" + "b" * 40)
    calls = []

    def fake(method, path, body=None, key=None, timeout=60):
        calls.append((method, path, key == "sk-or-v1-" + "b" * 40))
        if len(calls) == 1:
            e = L.LLMError("rate_limit", "429")
            e.retry_after = None
            raise e
        return {"model": "fake/free", "choices": [{"message": {"content": '{"items": []}'}}], "usage": {"total_tokens": 5}}
    monkeypatch.setattr(L, "_http", fake)
    waits = []
    r = L.chat([{"role": "user", "content": "x"}], model="fake/free", on_wait=waits.append)
    assert r["text"] == '{"items": []}' and len(calls) == 2 and all(c[2] for c in calls) and calls[0][1] == "/chat/completions"
    assert waits and "waiting" in waits[0]


def test_chat_sends_fallback_models(monkeypatch, no_sleep):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-v1-" + "c" * 40)
    seen = {}

    def fake(method, path, body=None, key=None, timeout=60):
        seen.update(body)
        return {"model": "b/backup:free", "choices": [{"message": {"content": "{}"}}]}
    monkeypatch.setattr(L, "_http", fake)
    r = L.chat([{"role": "user", "content": "x"}], model="a/main:free", fallbacks=["b/backup:free", "c:free", "d:free"])
    assert seen["models"] == ["a/main:free", "b/backup:free", "c:free"] and r["model"] == "b/backup:free"


def test_chat_without_key_stops(monkeypatch, tmp_path):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr(L, "ENV_FILE", tmp_path / "none.env")
    with pytest.raises(L.LLMError) as e:
        L.chat([{"role": "user", "content": "x"}], model="m")
    assert e.value.kind == "no_key"


# ------------------------------------------------------------------ brief

def _run_with_pages(tmp_path):
    pdf = tmp_path / "ar.pdf"
    doc = pymupdf.open()
    doc.new_page().insert_textbox(pymupdf.Rect(72, 72, 520, 400), AR_TEXT + " Our digital platform and app grew fast.", fontname="helv")
    doc.save(pdf)
    d = tmp_path / "RUN-brief"
    for args in (("new_run.py", "--company", "Brief Co (synthetic)", "--sector", "retail", "--size", "large", "--ownership",
                  "private", "--synthetic", "--runs-dir", tmp_path, "--run-id", "RUN-brief"),
                 ("log_source.py", "--run", d, "--file", pdf, "--title", "Annual report (SYNTHETIC)", "--doc-type",
                  "annual_report", "--fy", "FY2025-26", "--url", "synthetic://brief/ar.pdf"),
                 ("extract_pages.py", "--run", d, "--all")):
        p = R(*args)
        assert p.returncode == 0, p.stdout + p.stderr
    return C.Run(d)


REPLY = ("## Who they are\nA retailer (SRC-001 p1).\n\n## Their digital story so far\nAn app and online sales.\n\n"
         "## What to watch for\nStore and app pulling apart.\n\n## Questions this diagnosis will answer\nDoes the structure fit?")


def test_brief_from_sources(tmp_path, monkeypatch):
    run = _run_with_pages(tmp_path)
    status, cards = run.meta["status"], run.cards_doc()
    monkeypatch.setattr(L, "pick_models", lambda n=3: ["fake/free", "fake/backup"])
    sent = {}

    def fake(msgs, model=None, json_mode=True, on_wait=None, fallbacks=None):
        sent.update(prompt=msgs[0]["content"], fallbacks=fallbacks)
        return {"model": "fake/free", "usage": {}, "text": REPLY}
    monkeypatch.setattr(L, "chat", fake)
    doc = company_brief.write_brief(run, from_sources=True, say=lambda m: None)
    assert doc["status"] == "ok" and doc["basis"] == "sources" and doc["pages_used"] == ["SRC-001 p1"]
    assert "=== SRC-001 p1 ===" in sent["prompt"] and "revenue from online sales" in sent["prompt"] and sent["fallbacks"] == ["fake/backup"]
    assert run.meta["status"] == status and run.cards_doc() == cards                 # never touches the pipeline
    log = run.read_jsonl("ai_log.jsonl")[-1]
    assert log["step"] == "context_brief" and log["model"] == "openrouter:fake/free" and log["id"] == doc["ai_log_id"]
    import build_home
    html = build_home.render(build_home.run_rows(tmp_path))
    assert "While you wait" in html and "AI-written background, not evidence." in html and "A retailer (SRC-001 p1)." in html


def test_brief_general_knowledge_and_failure(tmp_path, monkeypatch):
    run = _run_with_pages(tmp_path)
    monkeypatch.setattr(L, "pick_models", lambda n=3: ["fake/free"])
    monkeypatch.setattr(L, "chat", lambda msgs, **k: {"model": "fake/free", "usage": {}, "text": REPLY})
    doc = company_brief.write_brief(run, say=lambda m: None)
    assert doc["basis"] == "general_knowledge" and doc["pages_used"] == []

    def limited(*a, **k):
        raise L.LLMError("rate_limit", "429 busy")
    monkeypatch.setattr(L, "chat", limited)
    doc = company_brief.write_brief(run, say=lambda m: None)                       # no exception: it is a side show
    assert doc["status"] == "failed" and "429" in doc["error"]
    import build_home
    assert "could not be written this time" in build_home.render(build_home.run_rows(tmp_path))


def test_no_pipeline_script_reads_the_brief():
    readers = sorted(p.name for p in (ROOT / "scripts").glob("*.py") if "company_brief" in p.read_text())
    assert readers == ["build_home.py", "company_brief.py"], readers
    golden("Brief is not evidence", "grep scripts/ for company_brief", "only the brief writer and the start page",
           ", ".join(readers))


def test_brief_accepts_markdown_reply():
    import company_brief as B
    md = "## Who they are\nA food delivery firm.\n\n**What to watch for**\nSpeed versus control."
    assert B.sections_from(md) == [
        {"title": "Who they are", "text": "A food delivery firm."},
        {"title": "What to watch for", "text": "Speed versus control."}]
    assert B.sections_from("nothing useful") == []


def test_short_brief_counts_as_failed(tmp_path, monkeypatch):
    import company_brief as B
    assert len(B.sections_from(REPLY)) == 4
    assert len(B.sections_from(REPLY.split("## What")[0])) == 2   # cut-off reply: write_brief treats < 3 as failed
