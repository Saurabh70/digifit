"""Phase 5: dashboard.html is one self-contained file; every tab has data; no verdict is shown without a trace."""
import json
import re

from conftest import golden
from fixture_utils import run_script

TABS = ["report", "flow", "sources", "evidence", "scores", "diagnosis", "trace", "evals", "ailog", "how", "underhood"]


def _data(html):
    m = re.search(r'<script type="application/json" id="data">(.*?)</script>', html, re.S)
    assert m, "embedded data block missing"
    return json.loads(m.group(1).replace("<\\/", "</"))


def test_dashboard_self_contained(fixture_run):
    html = (fixture_run / "dashboard.html").read_text()
    for t in TABS:
        assert f'id="tab-{t}"' in html
    # only allowed external resources: mermaid from jsdelivr
    ext = re.findall(r'<(?:script|link)[^>]+(?:src|href)="(https?://[^"]+)"', html)
    assert all(u.startswith("https://cdn.jsdelivr.net/npm/mermaid@") for u in ext), ext
    assert "SYNTHETIC — illustration only" in html
    d = _data(html)
    assert d["synthetic"] is True
    # every tab has data behind it
    assert d["diagnosis"]["rules"] and d["frameworks"] and d["sources"] and d["cards"] and d["scores"]
    assert d["flow"] and d["mermaid_flow"].startswith("flowchart") and d["checks"]["invariants"]
    assert d["trace"]["rules"] and d["ai_log"] and d["audit"] and d["pages"]
    # every card shown links to an embedded page
    for c in d["cards"]:
        assert f"{c['source_id']}#{c['page_no']}" in d["pages"]


def test_no_verdict_without_trace(fixture_run):
    d = _data((fixture_run / "dashboard.html").read_text())
    tmap = {t["rule"]: t["pass"] for t in d["trace"]["rules"]}
    for r in d["diagnosis"]["rules"]:
        if r["status"] == "fired":
            assert r["hidden"] == (not tmap.get(r["id"], False))
            assert not r["hidden"]
    assert d["overall_visible"] is True


def test_broken_trace_hides_verdict(fresh_copy):
    run = fresh_copy
    sc = json.loads((run / "indicator_scores.json").read_text())
    victim = sc["IN-05"]["scoring_ids"][0]
    doc = json.loads((run / "cards.json").read_text())
    doc["cards"] = [c for c in doc["cards"] if c["id"] != victim]
    (run / "cards.json").write_text(json.dumps(doc))
    assert run_script("trace_check.py", "--run", run).returncode == 1
    run_script("run_checks.py", "--run", run)
    p = run_script("build_dashboard.py", "--run", run)
    assert p.returncode == 0 and "HIDDEN verdicts (broken trace): R2" in p.stdout
    d = _data((run / "dashboard.html").read_text())
    r2 = next(r for r in d["diagnosis"]["rules"] if r["id"] == "R2")
    r3 = next(r for r in d["diagnosis"]["rules"] if r["id"] == "R3")
    golden("Broken trace → dashboard", f"delete {victim} behind R2", "R2 hidden with reason; overall verdict withheld",
           f"R2 hidden={r2['hidden']} ({r2['hidden_reason'][:60]}); overall_visible={d['overall_visible']}")
    assert r2["hidden"] and victim in r2["hidden_reason"]
    assert not r3["hidden"]
    assert d["overall_visible"] is False
    assert next(g for g in d["options"]["by_rule"] if g["rule"] == "R2")["hidden"] is True


def test_dashboard_refuses_without_trace(tmp_path):
    import new_run
    run = new_run.create("T", "retail", "large", "private", runs_dir=tmp_path)
    assert run_script("build_dashboard.py", "--run", run.dir).returncode == 2


def test_showcase_iframe_loads_only_when_opened(fixture_run):
    """The embedded showcase used to load hidden on every page load and log "Uncaught (in promise)" errors."""
    html = (fixture_run / "dashboard.html").read_text()
    iframe = re.search(r'<iframe title="Under the hood"[^>]*>', html, re.S)
    if iframe is None:                                  # showcase not built: the tab says so instead
        assert "Not built" in html
        return
    tag = iframe.group(0)
    assert ' data-srcdoc="' in tag and not re.search(r'\ssrcdoc="', tag)
    assert "if (tab==='underhood') loadShowcase();" in html
    # mermaid.run returns a promise; its failure must be caught, not left unhandled
    assert "Promise.resolve(window.mermaid.run({nodes})).catch(fail)" in html
