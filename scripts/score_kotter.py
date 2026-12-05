"""Skill 7 — Kotter's eight stages (IN-17..IN-22) and the current Lewin phase.

    python scripts/score_kotter.py --run runs/<run_id>
"""
import common as C

FW = "kotter"


def _avg(vals):
    vals = [x for x in vals if x is not None]
    return None if not vals else C.round1(sum(vals) / len(vals))


def compute(stages: dict) -> dict:
    """stages: {"S1": 0|1|2|None, ... "S8": ...}. Averages exclude INSUFFICIENT stages."""
    cfg = C.rules()["frameworks"][FW]
    r4 = C.rules()["rules"]["R4"]
    phases = cfg["phases"]
    pav = {p: _avg([stages.get(s) for s in ss]) for p, ss in phases.items()}
    current = None
    for p in phases:  # ordered unfreeze -> change -> refreeze; keep the latest that qualifies
        if pav[p] is not None and pav[p] >= cfg["phase_threshold"]:
            current = p
    missing = [s for s in sorted(stages) if stages.get(s) == 0]
    not_ev = [s for s in sorted(stages) if stages.get(s) is None]
    f = lambda s: f"{s}={'INSUFFICIENT' if stages.get(s) is None else stages[s]}"
    calc = "; ".join(f"{p}: " + ", ".join(f(s) for s in ss) + f" → avg {'INSUFFICIENT' if pav[p] is None else pav[p]}"
                     for p, ss in phases.items())
    if all(x is None for x in pav.values()):
        result = C.INSUFFICIENT
    else:
        result = current or "none (no phase with average ≥ 1)"
    calc += f" → current phase = {result}"
    return {"result": result, "stages": stages, "phase_averages": pav, "missing": missing, "not_evidenced": not_ev,
            "avg_S1_S3": _avg([stages.get(s) for s in r4["early_stages"]]),
            "avg_S6_S8": _avg([stages.get(s) for s in r4["late_stages"]]),
            "calculation": calc}


def build(scores: dict, fr: dict | None = None) -> dict:
    cfg = C.rules()["frameworks"][FW]
    ids = cfg["indicators"]
    stages = {s: (None if iid is None else C.val(scores, iid)) for s, iid in cfg["stages"].items()}
    res = compute(stages)
    res["stage_map"] = cfg["stages"]
    res["indicators_used"] = [i for i in ids if C.val(scores, i) is not None]
    res["inputs"] = {i: scores.get(i, {}).get("score", C.INSUFFICIENT) for i in ids}
    res["confidence"] = C.framework_conf(scores, res["indicators_used"]) if res["result"] != C.INSUFFICIENT else "Insufficient"
    return res


def merge_change(run) -> None:
    """Tutor option: one 'Change readiness' result when merge_change: true. Rules unchanged."""
    if not C.rules().get("merge_change"):
        return
    fr = run.load("framework_results.json", {})
    k, l = fr.get("kotter"), fr.get("lewin")
    if not (k and l):
        return
    C.save_framework(run, "change_readiness", {
        "result": f"{l['result']} readiness, {k['result']} phase",
        "confidence": C.weakest([k["confidence"], l["confidence"]]),
        "indicators_used": k["indicators_used"] + l["indicators_used"],
        "calculation": f"Kotter: {k['calculation']} | Lewin: {l['calculation']}"})
    print("  merge_change: true → wrote framework_results.change_readiness")


def main():
    run, _ = C.run_arg(__doc__)
    C.require_status(run, ["SCORING"], "score_kotter.py")
    cfg = C.rules()["frameworks"][FW]
    ids = cfg["indicators"]
    scores = C.score_and_store(run, ids)
    res = build(scores)
    C.save_framework(run, FW, res)
    print(f"[Skill 7] Kotter — {run.id}")
    C.print_indicators(scores, ids)
    print(f"  missing stages (0): {res['missing'] or '-'};  not evidenced (INSUFFICIENT): {res['not_evidenced'] or '-'}")
    C.print_result(FW, res)
    merge_change(run)


if __name__ == "__main__":
    main()
