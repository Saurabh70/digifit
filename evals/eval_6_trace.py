"""Eval 6 — Trace completeness. trace_check on every run (read-only). Target: 100% of fired rules traced."""
import json

from common_eval import all_runs, result
import trace_check


def run():
    fired = passed = 0
    fails, per = [], {}
    for r in all_runs():
        if not r.load("diagnosis.json"):
            per[r.id] = "not diagnosed yet"
            continue
        t = trace_check.check(r, save=False)
        fired += t["summary"]["fired"]
        passed += t["summary"]["passed"]
        per[r.id] = f"{t['summary']['passed']}/{t['summary']['fired']}"
        fails += [f"{r.id}/{x['rule']}: {x['broken_reason']}" for x in t["rules"] if not x["pass"]]
    ok = fired > 0 and passed == fired
    return result(6, "Trace completeness", "trace_check on every diagnosed run in runs/", "100%",
                  f"{passed}/{fired} fired rules fully traced ({(100 * passed / fired if fired else 0):.0f}%)", ok, fails,
                  {"per_run": per}, "evals/eval_6_trace.py")


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
