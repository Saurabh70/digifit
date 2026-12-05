"""Skill 5 — mechanistic/organic structure from IN-09..IN-13.

    python scripts/score_structure.py --run runs/<run_id>
"""
import common as C

FW = "structure"


def compute(v: dict, posture: str | None) -> dict:
    cfg = C.rules()["frameworks"][FW]
    scale = cfg["mechanistic_scale"]
    dims = {}
    for name, iid in cfg["dimensions"].items():
        dims[name] = None if v.get(iid) is None else int(scale[v[iid]])
    scored = {k: x for k, x in dims.items() if x is not None}
    parts = ", ".join(f"{k}({cfg['dimensions'][k]})={'INSUFFICIENT' if x is None else x}" for k, x in dims.items())
    used = [cfg["dimensions"][k] for k in scored]
    if len(scored) < cfg["min_dimensions"]:
        return {"result": C.INSUFFICIENT, "average": None, "dimensions": dims, "furthest_dimension": None,
                "indicators_used": used,
                "calculation": f"{parts} → {len(scored)} scored dimension(s) < {cfg['min_dimensions']} → INSUFFICIENT"}
    avg = C.round1(sum(scored.values()) / len(scored))
    b = cfg["bands"]
    cls = "organic" if avg <= b["organic_max"] else ("mechanistic" if avg >= b["mechanistic_min"] else "mixed")
    target = cfg["posture_target"].get(posture) if posture else None
    furthest = None
    if target is not None:
        furthest = max(scored, key=lambda k: abs(scored[k] - target))   # ties: first in dimension order
        if abs(scored[furthest] - target) == 0:
            furthest = None
    calc = (f"{parts} → ({'+'.join(str(x) for x in scored.values())})/{len(scored)} = {avg} → {cls}"
            f"; posture target {target if target is not None else 'none'}"
            + (f"; furthest from target: {furthest} ({scored[furthest]})" if furthest else ""))
    return {"result": cls, "average": avg, "dimensions": dims, "posture_target": target,
            "furthest_dimension": furthest, "indicators_used": used, "calculation": calc}


def build(scores: dict, fr: dict | None = None) -> dict:
    ids = C.rules()["frameworks"][FW]["indicators"]
    posture = ((fr or {}).get("miles_snow") or {}).get("result")
    res = compute({i: C.val(scores, i) for i in ids}, posture)
    res["inputs"] = {i: scores.get(i, {}).get("score", C.INSUFFICIENT) for i in ids}
    res["dimension_map"] = C.rules()["frameworks"][FW]["dimensions"]
    res["confidence"] = C.framework_conf(scores, res["indicators_used"]) if res["result"] != C.INSUFFICIENT else "Insufficient"
    return res


def main():
    run, _ = C.run_arg(__doc__)
    C.require_status(run, ["SCORING"], "score_structure.py")
    ids = C.rules()["frameworks"][FW]["indicators"]
    scores = C.score_and_store(run, ids)
    fr = run.load("framework_results.json", {})
    posture = (fr.get("miles_snow") or {}).get("result")
    res = build(scores, fr)
    C.save_framework(run, FW, res)
    print(f"[Skill 5] Mechanistic/organic — {run.id} (posture read from miles_snow: {posture})")
    C.print_indicators(scores, ids)
    C.print_result(FW, res)


if __name__ == "__main__":
    main()
