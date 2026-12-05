"""Skill 6 — ambidexterity class from IN-14..IN-16 (+ IN-22 for Contextual, default).

    python scripts/score_ambidexterity.py --run runs/<run_id>
"""
import common as C

FW = "ambidexterity"


def _and(*xs):
    if any(x is False for x in xs):
        return False
    if any(x is None for x in xs):
        return None
    return True


def _cmp(a, op, b):
    if a is None:
        return None
    return {"==": a == b, ">=": a >= b, "<=": a <= b}[op]


def compute(v: dict) -> dict:
    ctx = C.rules()["frameworks"][FW]["contextual_indicator"]
    i14, i15, i16, i22 = v.get("IN-14"), v.get("IN-15"), v.get("IN-16"), v.get(ctx)
    f = lambda i: f"{i}={'INSUFFICIENT' if v.get(i) is None else v[i]}"
    used = [i for i in ["IN-14", "IN-15", "IN-16", ctx] if v.get(i) is not None]
    structural = _and(_cmp(i14, "==", 2), _cmp(i15, ">=", 1))
    integrated = _and(_cmp(i14, "<=", 1), _cmp(i16, "==", 2))
    tv = lambda x: {True: "true", False: "false", None: "unknown"}[x]
    calc = (f"Structural (IN-14=2 and IN-15≥1): {f('IN-14')}, {f('IN-15')} → {tv(structural)}; "
            f"Integrated (IN-14≤1 and IN-16=2): {f('IN-16')} → {tv(integrated)}")
    if i14 is None and i16 is None:
        return {"result": C.INSUFFICIENT, "indicators_used": used, "calculation": calc + " → IN-14 and IN-16 both missing → INSUFFICIENT"}
    if structural:
        return {"result": "Structural", "indicators_used": used, "calculation": calc + " → Structural"}
    if integrated:
        return {"result": "Integrated", "indicators_used": used, "calculation": calc + " → Integrated"}
    if structural is None or integrated is None:
        return {"result": C.INSUFFICIENT, "indicators_used": used, "calculation": calc + " → class undecided because of missing evidence → INSUFFICIENT"}
    contextual = _cmp(i22, ">=", 1)
    calc += f"; Contextual ({ctx}≥1, default): {f(ctx)} → {tv(contextual)}"
    if contextual is None:
        return {"result": C.INSUFFICIENT, "indicators_used": used, "calculation": calc + " → INSUFFICIENT"}
    return {"result": "Contextual" if contextual else "None", "indicators_used": used,
            "calculation": calc + (" → Contextual" if contextual else " → None")}


def build(scores: dict, fr: dict | None = None) -> dict:
    cfg = C.rules()["frameworks"][FW]
    ids = cfg["indicators"] + [cfg["contextual_indicator"]]
    res = compute({i: C.val(scores, i) for i in ids})
    res["inputs"] = {i: scores.get(i, {}).get("score", C.INSUFFICIENT) for i in ids}
    res["confidence"] = C.framework_conf(scores, res["indicators_used"]) if res["result"] != C.INSUFFICIENT else "Insufficient"
    return res


def main():
    run, _ = C.run_arg(__doc__)
    C.require_status(run, ["SCORING"], "score_ambidexterity.py")
    cfg = C.rules()["frameworks"][FW]
    ids = cfg["indicators"] + [cfg["contextual_indicator"]]
    scores = C.score_and_store(run, ids)
    res = build(scores)
    C.save_framework(run, FW, res)
    print(f"[Skill 6] Ambidexterity — {run.id}")
    C.print_indicators(scores, ids)
    C.print_result(FW, res)


if __name__ == "__main__":
    main()
