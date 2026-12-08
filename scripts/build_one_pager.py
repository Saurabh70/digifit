"""Regenerate docs/ONE_PAGER.md — one A4 page for a professor. Every number is read from files
(evals/results_latest.json, the synthetic Company X run, config/rules.yaml); nothing is typed by hand.

    python scripts/build_one_pager.py [--run runs/RUN-companyx-synthetic]
"""
import argparse
import json

import common as C

FLOW = """```mermaid
flowchart LR
  A["Sourcing<br/>AI"]:::ai --> B["CP1 review<br/>Human"]:::human --> X["Extraction<br/>AI"]:::ai --> Q["Quote check<br/>Script"]:::script
  Q --> E["CP2 review<br/>Human"]:::human --> S["Skills 3-8 scoring<br/>Script"]:::script --> G["Diagnosis R1-R8<br/>Script"]:::script
  G --> O["Options<br/>Script"]:::script --> W["Explanations<br/>AI"]:::ai --> R["Dashboard + checks<br/>Script"]:::script
  classDef ai fill:#fdeee6,stroke:#e8622c,color:#111
  classDef script fill:#e3f3e5,stroke:#2e7d32,color:#111
  classDef human fill:#e6eefc,stroke:#3b5bdb,color:#111
```"""


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", default=str(C.RUNS / "RUN-companyx-synthetic"))
    a = ap.parse_args()
    run = C.Run(a.run)
    R = C.rules()
    ev_path = C.ROOT / "evals" / "results_latest.json"
    evals = json.loads(ev_path.read_text()) if ev_path.exists() else None
    sc = run.load("indicator_scores.json")
    fr = run.load("framework_results.json")
    d = run.load("diagnosis.json")
    cards = {c["id"]: c for c in run.cards()}
    srcs = C.source_index(run)
    s1 = sc["IN-01"]
    c1 = cards[s1["scoring_ids"][0]] if s1["scoring_ids"] else None

    L = ["# DigiFit — how it works (one page)", "",
         "**The question.** Can this company's organisation design deliver its digital strategy, and where does it fall short?", "",
         "## Flow (every box is AI, Script or Human)", "", FLOW, "",
         "## What AI does and does not do", "",
         "| AI does | AI never does |", "|---|---|",
         "| Finds public sources (official filings first) and downloads only URLs the consultant approves | Score an indicator, pick a posture, fire a rule, set severity or choose an option |",
         "| Copies verbatim quotes, proposes an anchor and an evidence tag (one prompt per indicator) | Edit a quote so it passes the quote check, or re-add a rejected quote |",
         "| Writes 2–3 sentence explanations of options the scripts already selected (labelled AI-written, logged) | Treat missing evidence as a zero — missing is INSUFFICIENT |", "",
         "## How one score is made (IN-01, synthetic Company X)", ""]
    if c1:
        s = srcs[c1["source_id"]]
        L += [f"1. **Quote** ({c1['id']}, {s['title']}, page {c1['page_no']}): “{c1['quote']}”",
              f"2. **Quote check:** {c1['match_status']} match, score {c1['match_score']} → verified = {c1['verified']}. **CP2:** {c1['cp2']} by the consultant.",
              f"3. **Indicator score** (common.py): {s1['working']} → IN-01 = **{s1['score']}**, confidence {s1['confidence']}.",
              f"4. **Posture** (score_miles_snow.py): {fr['miles_snow']['calculation']}."]
    L += ["", "## How the verdict is formed", ""]
    for r in d["rules"]:
        L.append(f"- **{r['id']} {r['verdict']}** — {r['condition']}")
    ov = R["overall_verdict"]
    L += ["", f"Any INSUFFICIENT input makes a rule *not evaluable* (never 'not fired'). Severity starts at {R['severity']['base']}, moves with context "
          f"(high-turbulence sector +1) and is capped at Medium when the weakest input is Low. Overall: no misfit = {ov['none']}; only Low/Medium, at most "
          f"{ov['broad_fit_max_count']} = Broad fit; {ov['partial_min_count']}+ misfits or exactly one High = Partial misfit; {ov['misfit_min_high']}+ High = Misfit; "
          f"Reactor = {ov['reactor']}. R8 tensions go to the consultant and do not count. A verdict without a complete trace (verdict → rule → framework → indicator → card → page) is not shown.", "",
          "## How we know it works (latest eval run)", ""]
    if evals:
        L += [f"_From evals/results_latest.json, generated {evals['generated_at']}._", "", "| Eval | Target | Actual | Result |", "|---|---|---|---|"]
        for e in evals["results"]:
            st = {True: "PASS", False: "FAIL", None: "PENDING"}[e["pass"]]
            L.append(f"| {e['id']}. {e['name']} | {e['target']} | {e['actual']} | {st} |")
    else:
        L.append("Evals not run yet — run `evals/run_all_evals.py`.")
    L += ["", "## Limits", "",
          "Public data cannot show informal power, real decision times, team culture, middle-management behaviour or internal politics; each report lists these "
          "and how a consultant would check them. Firms present themselves positively, disclosure falls with company size and annual data lags. "
          "Tagging is done by the AI assistant in a chat session, so it is not perfectly reproducible run to run — that is why every card passes a human CP2. "
          "The Company X example above is SYNTHETIC — illustration only.", ""]
    out = C.ROOT / "docs" / "ONE_PAGER.md"
    out.write_text("\n".join(L))
    print(f"Wrote {out} ({len(L)} lines) from {run.id} and {'evals/results_latest.json' if evals else 'no eval results'}")


if __name__ == "__main__":
    main()
