"""Skill 3 — Miles and Snow posture from the claimed indicators IN-01..IN-04.

    python scripts/score_miles_snow.py --run runs/<run_id>
"""
import common as C

FW = "miles_snow"


def compute(v: dict) -> dict:
    """v: {indicator_id: 0|1|2|None}. Pure function used by the golden tests."""
    cfg = C.rules()["frameworks"][FW]
    rz = cfg["reactor_if_zero"]
    sum_ids = cfg["posture_sum"]
    def f(i):
        return f"{i}={'INSUFFICIENT' if v.get(i) is None else v[i]}"
    if all(v.get(i) == 0 for i in rz):
        return {"result": "Reactor", "posture_sum": None, "indicators_used": list(rz),
                "calculation": " and ".join(f(i) for i in rz) + " → Reactor: strategy incoherence; design not analysed"}
    missing = [i for i in sum_ids if v.get(i) is None]
    if missing:
        return {"result": C.INSUFFICIENT, "posture_sum": None,
                "indicators_used": [i for i in cfg["indicators"] if v.get(i) is not None],
                "calculation": " + ".join(f(i) for i in sum_ids) + f" → INSUFFICIENT (no evidence for {', '.join(missing)})"}
    if v.get(rz[0]) == 0 and v.get(rz[1]) is None:
        return {"result": C.INSUFFICIENT, "posture_sum": None,
                "indicators_used": [i for i in cfg["indicators"] if v.get(i) is not None],
                "calculation": f"{f(rz[0])} and {f(rz[1])} → Reactor cannot be ruled out → INSUFFICIENT"}
    s = sum(v[i] for i in sum_ids)
    posture = next(b["posture"] for b in cfg["bands"] if b["min"] <= s <= b["max"])
    used = list(sum_ids) + ([rz[1]] if v.get(rz[1]) is not None else [])
    return {"result": posture, "posture_sum": s, "indicators_used": used,
            "calculation": " + ".join(f(i) for i in sum_ids) + f" = {s} → {posture}"
                           + (f" (Reactor test: {f(rz[0])}, {f(rz[1])} → not Reactor)")}


def build(scores: dict, fr: dict | None = None) -> dict:
    ids = C.rules()["frameworks"][FW]["indicators"]
    res = compute({i: C.val(scores, i) for i in ids})
    res["inputs"] = {i: scores.get(i, {}).get("score", C.INSUFFICIENT) for i in ids}
    res["confidence"] = C.framework_conf(scores, res["indicators_used"]) if res["result"] != C.INSUFFICIENT else "Insufficient"
    res["required_profile"] = C.rules()["required_profile"].get(res["result"])
    return res


def main():
    run, _ = C.run_arg(__doc__)
    C.require_status(run, ["SCORING"], "score_miles_snow.py")
    ids = C.rules()["frameworks"][FW]["indicators"]
    scores = C.score_and_store(run, ids)
    res = build(scores)
    C.save_framework(run, FW, res)
    print(f"[Skill 3] Miles and Snow — {run.id}")
    C.print_indicators(scores, ids)
    C.print_result(FW, res)
    if res["required_profile"]:
        print(f"  required profile: {res['required_profile']}")


if __name__ == "__main__":
    main()
