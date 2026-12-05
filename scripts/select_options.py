"""Skill 9 — select 2–4 options per fired rule from config/options_library.csv.

    python scripts/select_options.py --run runs/<run_id>
    python scripts/select_options.py --run runs/<run_id> --add-explanation --rule R2 --option OP-05 --text "..."

fits_when conditions are small boolean expressions in config/rules.yaml, evaluated by a
whitelisted AST walker (no eval). Explanations are the only AI-written text; they are
stored with ai_written: true and logged in ai_log.jsonl.
"""
import ast
import re

import common as C


def safe_eval(expr: str, names: dict) -> bool:
    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.BoolOp):
            vals = [ev(v) for v in n.values]
            return all(vals) if isinstance(n.op, ast.And) else any(vals)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            return not ev(n.operand)
        if isinstance(n, ast.Compare):
            left = ev(n.left)
            for op, comp in zip(n.ops, n.comparators):
                right = ev(comp)
                ok = {ast.Eq: lambda a, b: a == b, ast.NotEq: lambda a, b: a != b,
                      ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b,
                      ast.GtE: lambda a, b: a >= b, ast.LtE: lambda a, b: a <= b,
                      ast.Gt: lambda a, b: a > b, ast.Lt: lambda a, b: a < b}[type(op)](left, right)
                if not ok:
                    return False
                left = right
            return True
        if isinstance(n, ast.Name):
            if n.id in ("True", "False"):
                return n.id == "True"
            if n.id not in names:
                raise ValueError(f"unknown name '{n.id}' in fits_when")
            return names[n.id]
        if isinstance(n, ast.Constant):
            return n.value
        if isinstance(n, (ast.List, ast.Tuple)):
            return [ev(e) for e in n.elts]
        raise ValueError(f"disallowed expression in fits_when: {ast.dump(n)}")
    return bool(ev(ast.parse(expr, mode="eval")))


def select(diagnosis: dict, fr: dict, scores: dict, meta: dict) -> list:
    lib = C.options_library()
    ocfg = C.rules()["options"]
    misfit_ids = C.rules()["misfit_rules"]
    fired = [r for r in diagnosis["rules"] if r["id"] in misfit_ids and r["status"] == "fired"]
    names = {"posture": diagnosis.get("posture"), "structure": (fr.get("structure") or {}).get("result"),
             "ownership": meta.get("ownership"), "sector": meta.get("sector"), "misfit_count": len(fired)}
    out = []
    for r in fired:
        cands = [o for o in lib.values() if r["id"] in o["triggered_by"]]
        evals = {o["id"]: safe_eval(ocfg["fits_when"][o["id"]], names) for o in cands}
        matched = [o for o in cands if evals[o["id"]]]
        if len(matched) >= ocfg["min"]:
            chosen = matched[: ocfg["max"]]
            note = f"{len(matched)} of {len(cands)} options fit"
        else:
            chosen = cands
            note = f"only {len(matched)} of {len(cands)} options fit (< {ocfg['min']}); all returned, non-fitting marked 'fit not confirmed'"
        ind_ids = sorted({i for inp in r["inputs"] for i in inp["indicator_ids"]})
        cards = sorted({e for i in ind_ids for e in (scores.get(i) or {}).get("evidence_ids", [])})
        if r["id"] == "R5" and (fr.get("lewin") or {}).get("largest_restraint"):
            cards = sorted(set(cards) | {fr["lewin"]["largest_restraint"]["card_id"]})
        out.append({"rule": r["id"], "verdict": r["verdict"], "severity": r["severity"], "selection_note": note,
                    "variables": names,
                    "rule_inputs": [{"label": i["label"], "value": i["value"], "indicator_ids": i["indicator_ids"]} for i in r["inputs"]],
                    "accepted_cards": cards,
                    "options": [{"id": o["id"], "name": o["name"], "fits_when": o["fits_when_text"],
                                 "fits_when_expr": ocfg["fits_when"][o["id"]], "fit_confirmed": evals[o["id"]],
                                 "label": "" if evals[o["id"]] else "fit not confirmed",
                                 "benefit": o["benefit"], "risk": o["risk"], "assumptions": o["assumptions"],
                                 "explanation": None} for o in chosen]})
    return out


def save_explanation(run: C.Run, rule: str, option: str, text: str, model: str) -> str:
    """Validate and store one AI-written explanation (used by the CLI and by ai_explain.py). Raises SystemExit to refuse."""
    C.require_status(run, ["DIAGNOSING", "REPORT_READY"], "select_options.py --add-explanation")
    doc = run.load("options.json")
    if not doc:
        raise SystemExit("REFUSED: run select_options.py first")
    grp = next((g for g in doc["by_rule"] if g["rule"] == rule), None)
    opt = next((o for o in (grp or {}).get("options", []) if o["id"] == option), None)
    if not opt:
        raise SystemExit(f"REFUSED: {option} was not selected for {rule}; explain only script-selected options")
    text = (text or "").strip()
    cited = set(re.findall(r"EV-\d{3,}", text))
    bad = cited - set(grp["accepted_cards"])
    if bad:
        raise SystemExit(f"REFUSED: explanation cites cards not listed for {rule}: {sorted(bad)}")
    n = len(re.findall(r"[.!?](\s|$)", text))
    if not 1 <= n <= 4:
        raise SystemExit(f"REFUSED: explanation should be 2–3 sentences (found {n})")
    log_id = C.ai_log(run, {"step": "explanation", "prompt_file": ".claude/skills/skill-2-evidence-mapping/prompts/OPTION-EXPLANATION.md",
                            "prompt_version": "1.0", "model": model, "source_id": None, "pages_read": [],
                            "rule": rule, "option": option, "inputs_used": grp["accepted_cards"],
                            "raw_output": text, "quote_match": None})
    opt["explanation"] = {"text": text, "ai_written": True, "ai_log_id": log_id, "at": C.now()}
    run.save("options.json", doc)
    return log_id


def main():
    def extra(ap):
        ap.add_argument("--add-explanation", action="store_true")
        ap.add_argument("--rule")
        ap.add_argument("--option")
        ap.add_argument("--text")
        ap.add_argument("--model", default="claude (Claude Code session)")
    run, a = C.run_arg(__doc__, extra)
    if a.add_explanation:
        log_id = save_explanation(run, a.rule, a.option, a.text, a.model)
        print(f"Saved AI-written explanation for {a.rule}/{a.option} (logged as {log_id}).")
        return
    C.require_status(run, ["DIAGNOSING"], "select_options.py")
    d = run.load("diagnosis.json")
    sel = select(d, run.load("framework_results.json", {}), run.load("indicator_scores.json", {}), run.meta)
    old = run.load("options.json", {"by_rule": []})
    keep = {(g["rule"], o["id"]): o.get("explanation") for g in old["by_rule"] for o in g["options"]}
    for g in sel:
        for o in g["options"]:
            o["explanation"] = keep.get((g["rule"], o["id"]))
    run.save("options.json", {"by_rule": sel, "computed_at": C.now()})
    print(f"[Skill 9] Options — {run.id}")
    if not sel:
        print("  no misfit rule fired → no options")
    for g in sel:
        print(f"  {g['rule']} {g['verdict']} ({g['severity']}): {g['selection_note']}")
        for o in g["options"]:
            print(f"    {o['id']} {o['name']:<45} fits_when [{o['fits_when_expr']}] → {o['fit_confirmed']}")


if __name__ == "__main__":
    main()
