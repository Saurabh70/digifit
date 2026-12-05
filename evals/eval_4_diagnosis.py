"""Eval 4 — Diagnosis. Company X (and the course case once added) vs the expected file. Target: exactly the expected rules fire."""
import json

from common_eval import FIX, GOLD, result
import common as C


def compare(run, exp):
    d = run.load("diagnosis.json") or {}
    st = {r["id"]: r["status"] for r in d.get("rules", [])}
    got = {"posture": d.get("posture"), "fired": sorted(k for k, v in st.items() if v == "fired" and k != "R8"),
           "readiness": d.get("readiness"), "overall_verdict": d.get("overall_verdict")}
    want = {"posture": exp["posture"], "fired": sorted(x for x in exp["fired"] if x != "R8"),
            "readiness": exp["readiness"], "overall_verdict": exp["overall_verdict"]}
    return got, want, [f"{run.id} {k}: expected {want[k]}, got {got[k]}" for k in want if got[k] != want[k]]


def run():
    cases, fails = {}, []
    fx = C.RUNS / "RUN-companyx-synthetic"
    if fx.exists():
        got, want, f = compare(C.Run(fx), json.loads((FIX / "expected_diagnosis.json").read_text()))
        cases["Company X (synthetic)"] = {"expected": want, "actual": got}
        fails += f
    else:
        fails.append("runs/RUN-companyx-synthetic missing — run make_fixture_run.py")
    cc = GOLD / "course_case_expected.json"
    if cc.exists():
        exp = json.loads(cc.read_text())
        p = C.RUNS / exp["run_id"]
        if p.exists():
            got, want, f = compare(C.Run(p), exp)
            cases["Course case"] = {"expected": want, "actual": got}
            fails += f
        else:
            fails.append(f"course case run {exp['run_id']} not found")
    note = "" if cc.exists() else " (course case not added yet)"
    return result(4, "Diagnosis", "Company X (and the course case once added) vs the expected file", "Exactly the expected rules fire",
                  "; ".join(f"{k}: fired {v['actual']['fired']} vs expected {v['expected']['fired']}" for k, v in cases.items()) + note,
                  bool(cases) and not fails, fails, cases, "evals/eval_4_diagnosis.py")


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
