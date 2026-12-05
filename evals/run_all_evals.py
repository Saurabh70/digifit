"""Run all seven evals → evals/results_latest.json (read by the dashboard, the one-pager and the showcase).

    .venv/bin/python evals/run_all_evals.py
"""
import importlib
import json
import pathlib
import sys
import traceback

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common_eval import C  # noqa: E402

EVALS = ["eval_1_quote_fidelity", "eval_2_tagging", "eval_3_scoring", "eval_4_diagnosis",
         "eval_5_robustness", "eval_6_trace", "eval_7_sources"]


def main():
    results = []
    for name in EVALS:
        try:
            results.append(importlib.import_module(name).run())
        except Exception as e:  # an eval that crashes is a FAIL, never silently skipped
            results.append({"id": int(name.split("_")[1]), "name": name, "method": "", "target": "", "actual": f"CRASHED: {e}",
                            "pass": False, "failures": [traceback.format_exc()[-1500:]], "details": {}, "script": f"evals/{name}.py",
                            "last_run": C.now()})
    out = {"generated_at": C.now(), "results": results,
           "summary": {"pass": sum(r["pass"] is True for r in results), "fail": sum(r["pass"] is False for r in results),
                       "pending": sum(r["pass"] is None for r in results)}}
    (HERE / "results_latest.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))
    for r in results:
        st = {True: "PASS", False: "FAIL", None: "PENDING"}[r["pass"]]
        print(f"Eval {r['id']} {r['name']:<22} {st:<8} target: {r['target']}\n    actual: {r['actual']}")
        for f in r["failures"][:5]:
            print(f"    - {f}")
    print(f"summary: {out['summary']}  → {HERE / 'results_latest.json'}")
    return 1 if out["summary"]["fail"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
