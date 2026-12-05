"""Change 1 — page targeting (scripts/find_pages.py, config/indicator_keywords.yaml)."""
import json
import re

import pytest

import common as C
import find_pages as F
import quote_match
from conftest import ROOT, golden
from fixture_utils import run_script

FIX = ROOT / "fixtures" / "company_x_synthetic"


def _cfg():
    return F.keyword_config()


def test_keyword_map_complete():
    cfg = _cfg()
    assert set(cfg["indicators"]) == set(C.indicators())
    for iid, kws in cfg["indicators"].items():
        assert 8 <= len(kws) <= 15, (iid, len(kws))
        assert len(set(k.lower() for k in kws)) == len(kws), iid
    assert cfg["settings"]["top_n"] == 12


def test_matching_rules():
    pages = {1: "The Board Committees met. Our policies are documented.",
             2: "Mr. A, Director of operations.",                 # 'CTO' must not match inside 'Director'
             3: "led by the Chief\nTechnology   Officer (CTO)",   # line break / spaces between words
             4: "STRIKE action and two strikes; no union."}
    assert [r["page"] for r in F.rank(pages, ["Board Committee", "policy"], 5)] == [1]
    r = F.rank(pages, ["CTO", "Chief Technology Officer"], 5)
    assert [x["page"] for x in r] == [3] and r[0]["distinct"] == 2
    r = F.rank(pages, ["strike", "union"], 5)[0]
    assert r["keywords"] == {"strike": 2, "union": 1}
    assert len(F.rank({1: "x" * 50 + " attrition " + "y" * 500}, ["attrition"], 1, 200)[0]["snippet"]) == 200
    assert F.rank({1: "nothing relevant"}, ["attrition"], 5) == []


def test_ligatures_and_soft_hyphens_normalised():
    r = F.rank({1: "Signiﬁcant efﬁciency through modern­isation"}, ["efficiency", "modernisation"], 5)
    assert r and r[0]["distinct"] == 2


def _quote_page(pages, quote):
    qn = quote_match.normalise(quote)
    found = [p for p, t in pages.items() if qn in quote_match.normalise(t)]
    return found[0] if found else None


def test_planted_quote_pages_rank_top5(fixture_run):
    """Every real fixture quote: the page that actually contains it ranks in the top 5 for its indicator."""
    run = C.Run(fixture_run)
    items = json.loads((FIX / "cards.json").read_text())
    cfg, checked = _cfg(), 0
    by_name = {s["original_name"]: s["id"] for s in run.sources() if s.get("original_name")}
    for it in items:
        if it.get("not_found") or it["key"] == "K26" or it["file"] not in by_name:   # K26 is the planted fake
            continue
        pages = run.pages(by_name[it["file"]])
        page = _quote_page(pages, it["quote"])
        assert page, f"{it['key']} quote not found in its PDF"
        ranked = F.rank(pages, cfg["indicators"][it["indicator_id"]], 5)
        top = [r["page"] for r in ranked]
        golden(f"find_pages top-5 {it['key']} {it['indicator_id']}", {"file": it["file"], "page": page},
               "in top 5", f"rank {top.index(page) + 1}" if page in top else f"missing from {top}")
        assert page in top, (it["key"], it["indicator_id"], page, top)
        checked += 1
    assert checked >= 24


def test_pages_read_logged_and_shown(fixture_run):
    meta = C.Run(fixture_run).meta
    pr = meta["pages_read"]
    assert pr["read"] == 8 and pr["total"] == 8 and pr["by_source"] == {"SRC-001": 4, "SRC-002": 2, "SRC-003": 2}
    assert meta["page_targeting"]["targeted"]["SRC-001"]["IN-01"]
    assert (fixture_run / "page_targeting.jsonl").exists()
    html = (fixture_run / "dashboard.html").read_text()
    assert "pages read: 8 of 8 total" in html


def _extracting_copy(fresh_copy):
    """Put a copy of the fixture run back to EXTRACTING with no cards and no page records (test-only)."""
    run = C.Run(fresh_copy)
    meta = run.meta
    meta["status"] = "EXTRACTING"
    meta.pop("page_targeting", None)
    meta.pop("pages_read", None)
    run.save_meta(meta)
    run.save("cards.json", {"cards": [], "not_found": []})
    return run


def test_zero_hits_records_not_found_without_reading(fresh_copy):
    run = _extracting_copy(fresh_copy)
    p = run_script("find_pages.py", str(run.dir), "SRC-001", "IN-24")
    assert p.returncode == 0, p.stderr
    assert "0 keyword hits" in p.stdout
    nf = run.cards_doc()["not_found"]
    assert [(n["source_id"], n["indicator_id"]) for n in nf] == [("SRC-001", "IN-24")]
    log = run.read_jsonl("ai_log.jsonl")[-1]
    assert log["step"] == "find_pages" and log["pages_read"] == []
    assert (run.meta.get("pages_read") or {}).get("read", 0) == 0


def test_card_on_unread_page_refused_until_extra_pages_logged(fresh_copy):
    run = _extracting_copy(fresh_copy)
    import add_card
    pages = run.pages("SRC-001")
    quote = "Parts of the core banking system date from 2009"
    page = _quote_page(pages, quote)
    item = {"source_id": "SRC-001", "page_no": page, "indicator_id": "IN-01", "quote": quote,
            "proposed_anchor": "mid", "tag": "COMPANY_CLAIM", "why": "test"}
    r = add_card.add(run, item, "test")
    assert r["status"] == "refused" and "not read" in r["reason"]
    p = run_script("log_extra_pages.py", "--run", str(run.dir), "--source", "SRC-001", "--indicator", "IN-01",
                   "--pages", str(page), "--reason", "short")
    assert p.returncode != 0 and "real reason" in (p.stdout + p.stderr)
    p = run_script("log_extra_pages.py", "--run", str(run.dir), "--source", "SRC-001", "--indicator", "IN-01",
                   "--pages", str(page), "--reason", "checking whether the legacy-system passage states a target")
    assert p.returncode == 0, p.stderr
    log = run.read_jsonl("ai_log.jsonl")[-1]
    assert log["step"] == "extra_pages" and log["pages_read"] == [page] and "legacy" in log["reason"]
    assert add_card.add(run, item, "test")["status"] == "added"
    assert run.meta["pages_read"]["read"] == 1


def test_cli_refuses_outside_extracting(fixture_run):
    p = run_script("find_pages.py", str(fixture_run), "SRC-001", "IN-01")
    assert p.returncode != 0 and "REFUSED" in (p.stdout + p.stderr)
