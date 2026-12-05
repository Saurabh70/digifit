"""Flow-checker invariants for one run → checks.json (shown in the dashboard).

    python scripts/run_checks.py --run runs/<id>

Exit code 1 if any invariant fails.
"""
import common as C

INVARIANTS = [
    ("required_sources", "Every required source is present or flagged MISSING"),
    ("checkpoint_audit", "CP1 and CP2 both have audit entries"),
    ("accepted_verified", "100% of accepted cards are verified"),
    ("claimed_separation", "Claimed indicators fed only Skill 3"),
    ("fired_rules_traced", "Every fired rule has a complete trace"),
    ("verdicts_map_to_rules", "Every verdict shown maps to a fired rule"),
    ("ai_text_logged", "Every AI-written text is logged in ai_log.jsonl"),
]


def check(run: C.Run) -> dict:
    R = C.rules()
    res = {}
    src = run.sources()
    # 1 required sources
    probs = []
    for req in R["required_sources"]["required"]:
        present = [s for s in src if s["doc_type"] == req["doc_type"] and s["status"] == "PRESENT"]
        missing = [s for s in src if s["doc_type"] == req["doc_type"] and s["status"] == "MISSING"]
        if len(present) < req["count"] and not missing:
            probs.append(f"{req['label']}: {len(present)}/{req['count']} present and not flagged MISSING")
    res["required_sources"] = probs
    # 2 checkpoint audit
    audit = run.read_jsonl("audit.jsonl")
    probs = [f"no {cp} audit entry" for cp in ("CP1", "CP2") if not any(a["what"] == cp for a in audit)]
    res["checkpoint_audit"] = probs
    # 3 accepted verified
    cards = run.cards()
    res["accepted_verified"] = [f"{c['id']} accepted but not verified" for c in cards
                                if c.get("cp2") in ("accepted", "retagged") and not c.get("verified")]
    # 4 claimed separation
    fr = run.load("framework_results.json", {})
    claimed = set(R["claimed_indicators"])
    probs = []
    for k, f in fr.items():
        if k in ("change_readiness",):
            continue
        used = set(f.get("indicators_used", []))
        if k == "miles_snow":
            probs += [f"enacted {i} used by Skill 3" for i in used - claimed]
        else:
            probs += [f"claimed {i} used by {k}" for i in used & claimed]
    res["claimed_separation"] = probs
    # 5 traced
    tr = run.load("trace.json")
    d = run.load("diagnosis.json", {})
    fired = [r["id"] for r in d.get("rules", []) if r["status"] == "fired"]
    if tr is None:
        res["fired_rules_traced"] = ["trace.json missing — run trace_check.py"]
    else:
        tmap = {t["rule"]: t for t in tr["rules"]}
        res["fired_rules_traced"] = [f"{r}: {tmap[r]['broken_reason']}" if r in tmap else f"{r}: no trace"
                                     for r in fired if not (r in tmap and tmap[r]["pass"])]
    # 6 verdicts map to fired rules
    probs = []
    for rid in d.get("fired", []):
        if rid not in fired:
            probs.append(f"{rid} listed as a misfit but not fired")
    opts = run.load("options.json", {"by_rule": []})
    for g in opts["by_rule"]:
        if g["rule"] not in fired:
            probs.append(f"options for {g['rule']} but the rule did not fire")
    res["verdicts_map_to_rules"] = probs
    # 7 AI text logged
    logs = {l["id"]: l for l in run.read_jsonl("ai_log.jsonl")}
    probs = []
    for g in opts["by_rule"]:
        for o in g["options"]:
            e = o.get("explanation")
            if e and (not e.get("ai_written") or e.get("ai_log_id") not in logs):
                probs.append(f"{g['rule']}/{o['id']} explanation not logged")
            elif e and logs[e["ai_log_id"]].get("raw_output") != e["text"]:
                probs.append(f"{g['rule']}/{o['id']} explanation differs from its log entry")
    for c in cards:
        if c.get("ai_log_id") not in logs:
            probs.append(f"{c['id']} has no ai_log entry")
    for n in run.cards_doc().get("not_found", []):
        if n.get("ai_log_id") not in logs:
            probs.append(f"not_found {n['source_id']}/{n['indicator_id']} has no ai_log entry")
    res["ai_text_logged"] = probs
    out = {"run_id": run.id, "checked_at": C.now(),
           "invariants": [{"id": k, "description": desc, "pass": not res[k], "problems": res[k]} for k, desc in INVARIANTS]}
    out["all_pass"] = all(i["pass"] for i in out["invariants"])
    run.save("checks.json", out)
    return out


def main():
    run, _ = C.run_arg(__doc__)
    C.require_status(run, ["DIAGNOSING", "REPORT_READY"], "run_checks.py")
    out = check(run)
    print(f"[checks] {run.id}")
    for i in out["invariants"]:
        print(f"  {'PASS' if i['pass'] else 'FAIL'}  {i['description']}" + ("" if i["pass"] else "  — " + "; ".join(i["problems"][:5])))
    if not out["all_pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
