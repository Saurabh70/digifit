"""No orphan claims: prove that every fired rule links back through
rule → framework result → indicator score → evidence card → source page.

    python scripts/trace_check.py --run runs/<id>

Writes trace.json. Exit code 1 if any fired rule's chain is broken.
build_dashboard.py hides a verdict whose chain fails and shows the reason instead.
"""
import common as C
import quote_match


def check_card(run, cid, cards, sources, pages_cache):
    node = {"type": "card", "id": cid, "ok": True, "problems": []}
    c = cards.get(cid)
    if not c:
        node.update(ok=False, problems=[f"card {cid} not found in cards.json"])
        return node, None
    node.update(indicator_id=c["indicator_id"], quote=c["quote"], tag=C.effective_tag(c), anchor=C.effective_anchor(c))
    if not c.get("verified"):
        node["problems"].append(f"{cid} quote not verified")
    if c.get("cp2") not in ("accepted", "retagged"):
        node["problems"].append(f"{cid} not accepted at CP2 ({c.get('cp2')})")
    s = sources.get(c["source_id"])
    page = {"type": "page", "id": f"{c['source_id']}#p{c['page_no']}", "source_id": c["source_id"],
            "page_no": c["page_no"], "ok": True, "problems": []}
    if not s:
        page["problems"].append(f"source {c['source_id']} not in sources.json")
    else:
        page["title"] = s["title"]
        if s["status"] != "PRESENT":
            page["problems"].append(f"{s['id']} is {s['status']}")
        if s.get("cp1") != "approved":
            page["problems"].append(f"{s['id']} not CP1-approved")
        if c["source_id"] not in pages_cache:
            pages_cache[c["source_id"]] = run.pages(c["source_id"])
        pg = pages_cache[c["source_id"]]
        if c["page_no"] not in pg:
            page["problems"].append(f"page {c['page_no']} missing from pages/{c['source_id']}.json")
        else:
            m = quote_match.verify_card(c, {c["page_no"]: pg[c["page_no"]]}, c["page_no"],
                                        quote_match.source_pdf(run, c["source_id"]))
            if not m["verified"]:
                what = "table cell" if c.get("evidence_kind") == "table_cell" else "quote"
                page["problems"].append(f"{what} no longer matches page {c['page_no']}: {m['reason']}")
    page["ok"] = not page["problems"]
    node["ok"] = not node["problems"]
    return node, page


def check_sample(run, iid, s, sources, pages_cache, inode):
    """Trace a job-sample indicator (IN-13): every pack is CP1-approved, every matched title is on its page."""
    probs = []
    smp = s.get("sample") or {}
    for sid in smp.get("source_ids", []):
        src = sources.get(sid)
        if not src:
            probs.append(f"{iid}: source {sid} not in sources.json")
        elif src.get("cp1") != "approved" or src["status"] != "PRESENT":
            probs.append(f"{iid}: job postings pack {sid} not CP1-approved")
    for m in smp.get("matches", []):
        if m["source_id"] not in pages_cache:
            pages_cache[m["source_id"]] = run.pages(m["source_id"])
        pg = pages_cache[m["source_id"]].get(m["page"], "")
        ok = f"Title: {m['title']}" in pg
        inode["children"].append({"type": "page", "id": f"{m['source_id']}#p{m['page']}", "source_id": m["source_id"],
                                  "page_no": m["page"], "title": m["title"], "ok": ok,
                                  "problems": [] if ok else [f"posting title '{m['title']}' not on page {m['page']}"]})
        if not ok:
            probs.append(f"{iid}: posting title '{m['title']}' not on {m['source_id']} page {m['page']}")
    if not smp.get("n"):
        probs.append(f"{iid}: job sample is empty")
    return probs


def trace_rule(run, rule, fr, scores, cards, sources, pages_cache):
    problems = []
    chain = {"type": "verdict", "id": rule["verdict"], "children": []}
    rnode = {"type": "rule", "id": rule["id"], "status": rule["status"], "children": []}
    chain["children"].append(rnode)
    if not rule["inputs"]:
        problems.append(f"{rule['id']} has no inputs")
    for inp in rule["inputs"]:
        fw = inp.get("framework")
        parent = rnode
        if fw:
            fnode = {"type": "framework", "id": fw, "ref": inp["ref"], "value": inp["value"], "children": []}
            if fw not in fr:
                problems.append(f"framework result '{fw}' missing")
            else:
                used = set(fr[fw].get("indicators_used", []))
                extra = [i for i in inp["indicator_ids"] if i not in used]
                if extra:
                    problems.append(f"{inp['ref']} cites {extra} not used by {fw}")
            rnode["children"].append(fnode)
            parent = fnode
        if not inp["indicator_ids"]:
            problems.append(f"input {inp['ref']} has no indicator behind it")
        for iid in inp["indicator_ids"]:
            s = scores.get(iid)
            inode = {"type": "indicator", "id": iid, "children": []}
            parent["children"].append(inode)
            if not s:
                problems.append(f"{iid} has no indicator score")
                continue
            inode.update(score=s["score"], confidence=s["confidence"])
            if s["score"] == C.INSUFFICIENT:
                problems.append(f"{iid} is INSUFFICIENT but used by {rule['id']}")
            if s.get("method") == "job_sample":
                problems += check_sample(run, iid, s, sources, pages_cache, inode)
                continue
            if not s.get("scoring_ids"):
                problems.append(f"{iid} has no evidence card")
            for cid in s.get("scoring_ids", []):
                cnode, pnode = check_card(run, cid, cards, sources, pages_cache)
                inode["children"].append(cnode)
                problems += cnode["problems"]
                if pnode:
                    cnode["children"] = [pnode]
                    problems += pnode["problems"]
    return {"rule": rule["id"], "verdict": rule["verdict"], "status": rule["status"],
            "pass": not problems, "broken_reason": "; ".join(dict.fromkeys(problems)) or None, "chain": chain}


def check(run: C.Run, save: bool = True) -> dict:
    d = run.load("diagnosis.json")
    if not d:
        raise SystemExit("REFUSED: no diagnosis.json; run diagnose.py first")
    fr = run.load("framework_results.json", {})
    scores = run.load("indicator_scores.json", {})
    cards = {c["id"]: c for c in run.cards()}
    sources = {s["id"]: s for s in run.sources()}
    cache = {}
    traces = [trace_rule(run, r, fr, scores, cards, sources, cache) for r in d["rules"] if r["status"] == "fired"]
    ok = {t["rule"]: t["pass"] for t in traces}
    opts = run.load("options.json", {"by_rule": []})
    opt_traces = [{"rule": g["rule"], "options": [o["id"] for o in g["options"]], "pass": ok.get(g["rule"], False),
                   "broken_reason": None if ok.get(g["rule"]) else f"rule {g['rule']} has no passing trace"}
                  for g in opts["by_rule"]]
    misfits = [t for t in traces if t["rule"] in C.rules()["misfit_rules"]]
    out = {"run_id": run.id, "checked_at": C.now(), "rules": traces, "options": opt_traces,
           "overall": {"verdict": d["overall_verdict"], "pass": all(t["pass"] for t in misfits),
                       "fired_rules": [t["rule"] for t in misfits]},
           "summary": {"fired": len(traces), "passed": sum(t["pass"] for t in traces),
                       "failed": [t["rule"] for t in traces if not t["pass"]]}}
    if save:
        run.save("trace.json", out)
    return out


def main():
    run, _ = C.run_arg(__doc__)
    C.require_status(run, ["DIAGNOSING", "REPORT_READY"], "trace_check.py")
    t = check(run)
    print(f"[trace] {run.id}: {t['summary']['passed']}/{t['summary']['fired']} fired rule(s) have a complete chain")
    for r in t["rules"]:
        print(f"  {r['rule']} {r['verdict']}: {'PASS' if r['pass'] else 'FAIL — ' + r['broken_reason']}")
    if t["summary"]["failed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
