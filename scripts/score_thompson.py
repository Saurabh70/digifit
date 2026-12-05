"""Skill 4 — Thompson: required vs actual coordination (IN-05..IN-08).

    python scripts/score_thompson.py --run runs/<run_id>
"""
import common as C

FW = "thompson"


def compute(v: dict) -> dict:
    cfg = C.rules()["frameworks"][FW]
    names = cfg["level_names"]
    rq_id = cfg["required_from"]
    act_ids = cfg["actual_from"]
    f = lambda i: f"{i}={'INSUFFICIENT' if v.get(i) is None else v[i]}"
    required = None if v.get(rq_id) is None else int(cfg["required_map"][v[rq_id]])
    scored = {i: v[i] for i in act_ids if v.get(i) is not None}
    missing = [i for i in act_ids if v.get(i) is None]
    lower = None
    if any(x == 2 for x in scored.values()):
        actual = 3
    elif not scored:
        actual = None
    elif missing:
        actual = None
        lower = 2 if any(x == 1 for x in scored.values()) else 1
    elif any(x == 1 for x in scored.values()):
        actual = 2
    else:
        actual = 1
    req_s = f"required: {f(rq_id)} → " + ("INSUFFICIENT" if required is None else f"{required} ({names[required]})")
    act_s = "actual: " + ", ".join(f(i) for i in act_ids) + " → " + (
        f"{actual} ({names[actual]})" if actual else
        ("INSUFFICIENT" + (f" (at least {lower}; {', '.join(missing)} not evidenced — missing is not absent)" if lower else "")))
    if required is None and actual is None:
        result = C.INSUFFICIENT
    else:
        result = f"required {required if required else 'INSUFFICIENT'}, actual {actual if actual else 'INSUFFICIENT'}"
    return {"result": result, "required": required, "actual": actual, "actual_lower_bound": lower,
            "indicators_used": [i for i in [rq_id] + act_ids if v.get(i) is not None],
            "calculation": f"{req_s}; {act_s}"}


def build(scores: dict, fr: dict | None = None) -> dict:
    ids = C.rules()["frameworks"][FW]["indicators"]
    res = compute({i: C.val(scores, i) for i in ids})
    res["inputs"] = {i: scores.get(i, {}).get("score", C.INSUFFICIENT) for i in ids}
    res["confidence"] = C.framework_conf(scores, res["indicators_used"])
    return res


def main():
    run, _ = C.run_arg(__doc__)
    C.require_status(run, ["SCORING"], "score_thompson.py")
    ids = C.rules()["frameworks"][FW]["indicators"]
    scores = C.score_and_store(run, ids)
    res = build(scores)
    C.save_framework(run, FW, res)
    print(f"[Skill 4] Thompson — {run.id}")
    C.print_indicators(scores, ids)
    C.print_result(FW, res)


if __name__ == "__main__":
    main()
