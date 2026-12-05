"""No orphan claims: trace_check.py proves verdict → rule → framework → indicator → card → page."""
import json

import common as C
import trace_check
from conftest import golden
from fixture_utils import run_script


def test_fixture_traces_pass(fixture_run):
    t = json.loads((fixture_run / "trace.json").read_text())
    assert t["summary"]["fired"] == 2 and t["summary"]["failed"] == []
    chain = t["rules"][0]["chain"]
    kinds = set()

    def walk(n):
        kinds.add(n["type"])
        for c in n.get("children", []):
            walk(c)
    walk(chain)
    assert kinds == {"verdict", "rule", "framework", "indicator", "card", "page"}


def _delete_card_behind(run_dir, rule_id):
    run = C.Run(run_dir)
    t = json.loads((run_dir / "trace.json").read_text())
    r = next(x for x in t["rules"] if x["rule"] == rule_id)
    scores = run.load("indicator_scores.json")
    ind = next(i for inp in r["chain"]["children"][0]["children"] for i in [inp] if i["type"] == "framework")
    iid = ind["children"][0]["id"]
    victim = scores[iid]["scoring_ids"][0]
    doc = run.cards_doc()
    doc["cards"] = [c for c in doc["cards"] if c["id"] != victim]
    run.save("cards.json", doc)
    return victim


def test_broken_trace_detected(fresh_copy):
    victim = _delete_card_behind(fresh_copy, "R2")
    p = run_script("trace_check.py", "--run", fresh_copy)
    t = json.loads((fresh_copy / "trace.json").read_text())
    r2 = next(x for x in t["rules"] if x["rule"] == "R2")
    golden("Broken trace", f"delete {victim} behind fired R2", "trace_check fails; verdict hidden with reason",
           f"exit {p.returncode}; R2 pass={r2['pass']}: {r2['broken_reason']}")
    assert p.returncode == 1 and r2["pass"] is False and victim in r2["broken_reason"]
    assert next(x for x in t["rules"] if x["rule"] == "R3")["pass"] is True
    c = run_script("run_checks.py", "--run", fresh_copy)
    assert c.returncode == 1 and "FAIL  Every fired rule has a complete trace" in c.stdout


def test_tampered_quote_detected(fresh_copy):
    run = C.Run(fresh_copy)
    doc = run.cards_doc()
    sc = run.load("indicator_scores.json")
    target = sc["IN-05"]["scoring_ids"][0]
    for c in doc["cards"]:
        if c["id"] == target:
            c["quote"] = c["quote"].replace("credit", "marketing")
    run.save("cards.json", doc)
    t = trace_check.check(run)
    r2 = next(x for x in t["rules"] if x["rule"] == "R2")
    assert not r2["pass"] and "no longer matches" in r2["broken_reason"]


def test_unapproved_source_breaks_trace(fresh_copy):
    run = C.Run(fresh_copy)
    src = run.sources()
    src[0]["cp1"] = "rejected"
    run.save("sources.json", src)
    t = trace_check.check(run)
    assert all(not r["pass"] for r in t["rules"])
