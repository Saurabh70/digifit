---
name: skill-9-diagnosis
description: DigiFit Skill 9. Applies rules R1-R8, severity modifiers and the overall-verdict aggregation, selects options, and checks the trace chain. Scripts only.
---

# Skill 9 — Diagnosis

## Purpose
Turn framework results into rule firings, severities, an overall verdict and 2–4 design options per misfit, with a complete trace from each verdict back to a source page.

## Inputs
- `runs/<id>/framework_results.json`, `indicator_scores.json`, `cards.json`, `sources.json`, `run.json` (context modifiers)
- `config/rules.yaml → rules, severity, overall_verdict, options`; `config/context_modifiers.yaml`; `config/options_library.csv`

## Outputs (file + schema)
- `diagnosis.json` — `{"posture", "readiness", "overall_verdict", "overall_working", "rules": [{"id", "verdict", "status": "fired|not_fired|not_evaluable", "reason", "inputs": [{"ref", "value", "indicator_ids", "confidence"}], "severity", "severity_working"}]}`
- `options.json` — per fired rule: 2–4 options with `fit_confirmed`, benefit, risk, assumptions, `rule_inputs`, `accepted_cards`, and `explanation {text, ai_written: true, ai_log_id}` once written
- `trace.json` — per fired rule: the chain verdict → rule → framework → indicator → card → source page, `pass` and `broken_reason`

## Indicator IDs owned
None (reads all).

## Rubric anchors
Rule table R1–R8:

| Rule | Condition | Verdict |
|---|---|---|
| R1 | Prospector AND centralisation = 3 AND formalisation = 3 | Structural misfit |
| R2 | required coordination 3 AND actual ≤ 2 | Coordination misfit |
| R3 | Analyzer AND ambidexterity ∈ {Contextual, None} | Ambidexterity gap |
| R4 | avg(S1–S3) ≥ 1.5 AND avg(S6–S8) < 0.5 | Execution stall |
| R5 | Lewin net ≤ −2 | Low readiness |
| R6 | posture ∈ {Prospector, Analyzer} AND (IN-15 = 2 OR IN-02 = 2) AND structure ∈ {mixed, mechanistic} AND IN-06 ≤ 1 AND IN-07 ≤ 1 | Technology-only transformation |
| R7 | posture_sum ≥ 4 AND mean of scored (IN-06, 07, 08, 21, 22) < 1.0 | Say-do gap |
| R8 | any indicator with conflict = true | Tension, not resolved (to the consultant; not counted) |

If any input is INSUFFICIENT the rule is **not evaluable** (never "not fired"). A Reactor posture stops the diagnosis: verdict "Strategy incoherence".

Severity modifiers: base Medium; + context modifiers (default: high-turbulence sector +1); capped at Medium if the weakest input confidence is Low.

Overall verdict: Fit = no misfits · Broad fit = only Low/Medium misfits, at most 2 · Partial misfit = 3+ misfits or exactly one High · Misfit = 2+ High · Reactor → "Strategy incoherence".

Misfit-to-option mapping: R1, R3 → OP-01/02/03; R2 → OP-04/05/06; R4 → OP-07; R5 → OP-08; R6 → OP-06/07; R7 → OP-07 (`config/options_library.csv`).

## Script to call
```
.venv/bin/python scripts/diagnose.py --run runs/<run_id>
.venv/bin/python scripts/select_options.py --run runs/<run_id>
.venv/bin/python scripts/trace_check.py --run runs/<run_id>
```
Report their output unchanged. Your only writing step is the option explanations (`prompts/OPTION-EXPLANATION.md`, saved with `select_options.py --add-explanation`).

## Confidence rule
A verdict's confidence is the weakest confidence among its inputs; it caps severity at Medium when Low.

## Failure behaviour
- Status before SCORING is complete → `diagnose.py` refuses.
- A fired rule with a broken trace → `trace_check.py` marks it failed; `build_dashboard.py` hides that verdict and shows the reason.
- Fewer than 2 options fit → all options for the rule are returned, the non-fitting ones marked "fit not confirmed".

## Test cases
`tests/test_golden.py`, `tests/test_diagnose.py`, `tests/test_trace.py`, `tests/test_end_to_end.py`
