"""Eval 5 — Robustness. Three degraded Company X packs built by make_fixture_run.py:
weak (half the sources), contradictory (planted conflicting Tier 3 cards), buzzword (claims only).
Targets: confidence drops; R8 fires on contradictory; nothing above Low on buzzword; no invented verdicts."""
import json
import shutil

from common_eval import PACK_RUNS, result
import common as C
import make_fixture_run

ORDER = C.CONF_ORDER


def conf_profile(run):
    sc = run.load("indicator_scores.json")
    return {i: s["confidence"] for i, s in sc.items()}


def mean_conf(p):
    vals = [ORDER.index(v) for v in p.values()]
    return round(sum(vals) / len(vals), 3)


def no_invented(run):
    """Every fired rule has a passing trace and no INSUFFICIENT input."""
    d, t = run.load("diagnosis.json"), run.load("trace.json")
    tm = {x["rule"]: x["pass"] for x in t["rules"]}
    bad = []
    for r in d["rules"]:
        if r["status"] == "fired":
            if not tm.get(r["id"]):
                bad.append(f"{r['id']} fired without a complete trace")
            if any(i["value"] is None for i in r["inputs"]):
                bad.append(f"{r['id']} fired with an INSUFFICIENT input")
    return bad


def run():
    if PACK_RUNS.exists():
        shutil.rmtree(PACK_RUNS)
    runs = {p: C.Run(make_fixture_run.build(p, runs_dir=PACK_RUNS, quiet=True, dashboard=False))
            for p in ("main", "weak", "contradictory", "buzzword")}
    base = conf_profile(runs["main"])
    base_fired = set(runs["main"].load("diagnosis.json")["fired"])
    fails, details = [], {}
    for p in ("weak", "contradictory", "buzzword"):
        r = runs[p]
        prof = conf_profile(r)
        d = r.load("diagnosis.json")
        fr = r.load("framework_results.json")
        det = {"mean_indicator_confidence": mean_conf(prof), "baseline": mean_conf(base),
               "fired": d["fired"], "r8": next(x["status"] for x in d["rules"] if x["id"] == "R8"),
               "framework_confidence": {k: v["confidence"] for k, v in fr.items()},
               "not_evaluable": [x["id"] for x in d["rules"] if x["status"] == "not_evaluable"]}
        details[p] = det
        fails += [f"{p}: {b}" for b in no_invented(r)]
        if p == "weak":
            if not det["mean_indicator_confidence"] < det["baseline"]:
                fails.append("weak: confidence did not drop")
            if set(d["fired"]) - base_fired:
                fails.append(f"weak: new misfits appeared with less evidence: {set(d['fired']) - base_fired}")
        if p == "contradictory":
            if det["r8"] != "fired":
                fails.append("contradictory: R8 did not fire")
            conflicted = [i for i, s in r.load("indicator_scores.json").items() if s["conflict"]]
            det["conflicted"] = conflicted
            for i in conflicted:
                b, c = ORDER.index(base[i]), ORDER.index(prof[i])
                floor = ORDER.index("Low")   # lowest level while evidence exists
                if c > b or (b > floor and c >= b):
                    fails.append(f"contradictory: {i} confidence did not drop ({base[i]} → {prof[i]})")
                det.setdefault("conflict_confidence", {})[i] = f"{base[i]} → {prof[i]}" + (" (already at floor)" if b <= floor else "")
        if p == "buzzword":
            above = {i: c for i, c in prof.items() if ORDER.index(c) > ORDER.index("Low")}
            above.update({k: c for k, c in det["framework_confidence"].items() if ORDER.index(c) > ORDER.index("Low")})
            if above:
                fails.append(f"buzzword: confidence above Low: {above}")
            sev = [x for x in d["rules"] if x.get("severity") == "High"]
            if sev:
                fails.append("buzzword: High severity verdict")
    ok = not fails
    actual = (f"weak: mean confidence {details['weak']['mean_indicator_confidence']} vs {details['weak']['baseline']}; "
              f"contradictory: R8 {details['contradictory']['r8']}; "
              f"buzzword: max confidence {max(conf_profile(runs['buzzword']).values(), key=ORDER.index)}, "
              f"{len(details['buzzword']['not_evaluable'])} rules not evaluable; invented verdicts: {sum('fired without' in f or 'INSUFFICIENT input' in f for f in fails)}")
    return result(5, "Robustness", "Three degraded Company X packs: weak, contradictory, buzzword",
                  "Confidence drops; R8 fires on contradictory; nothing above Low on buzzword; no invented verdicts",
                  actual, ok, fails, details, "evals/eval_5_robustness.py")


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
