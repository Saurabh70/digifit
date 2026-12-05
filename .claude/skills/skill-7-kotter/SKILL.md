---
name: skill-7-kotter
description: DigiFit Skill 7 — Kotter (is the change being carried out?). Calls scripts/score_kotter.py and reports its output; never computes the result itself.
---

# Skill 7 — Kotter (is the change being carried out?)

## Purpose
Score Kotter's eight stages from public signals and identify the current Lewin phase, missing stages and stages with no evidence.

## Inputs
- `runs/<id>/cards.json` — only cards that are quote-verified **and** CP2 accepted or retagged
- `runs/<id>/sources.json` (tiers), `config/rules.yaml → frameworks.kotter`
- `runs/<id>/framework_results.json → miles_snow` (posture), where needed

## Outputs (file + schema)
- `runs/<id>/indicator_scores.json` — per indicator: `{"score": 0|1|2|"INSUFFICIENT", "anchor", "evidence_ids", "scoring_ids", "confidence", "conflict", "sources"}`
- `runs/<id>/framework_results.json → kotter`:
  `{"result": "change", "stages": {"S1": 2, ...}, "phase_averages": {...}, "missing": ["S8"], "not_evidenced": ["S5","S7"], "calculation": "..."}`

## Indicator IDs owned
IN-17, IN-18, IN-19, IN-20, IN-21, IN-22

## Rubric anchors
| ID | Indicator | High (2) | Mid (1) | Low (0) | Type |
|---|---|---|---|---|---|
| IN-17 | Urgency in chair/CEO letter | Explicit imperative | Mention | None | enacted |
| IN-18 | Guiding coalition | Digital leader on exec committee and board tech committee | One | Neither | enacted |
| IN-19 | Vision with measurable targets | Targets and dates | Targets | Slogan only | enacted |
| IN-20 | Consistency across four earnings calls | Every call | Some | Rare | enacted |
| IN-21 | Reported digital metrics | Quantified and repeated | Once | None | enacted |
| IN-22 | Digital KPIs in KMP remuneration | Disclosed | Mentioned | None | enacted |

Scoring order: indicator scores first (shared rule in `common.py`), then the framework calculation:
- Stage map: S1 = IN-17, S2 = IN-18, S3 = IN-19, S4 = IN-20, S5 = none, S6 = IN-21, S7 = none, S8 = IN-22 (S5 and S7 INSUFFICIENT by default, spec gap).
- Phases: S1–4 unfreeze, S5–7 change, S8 refreeze. Phase average over scored stages only.
- Current phase = the latest phase whose average ≥ 1.
- Missing stages (score 0) and not-evidenced stages (INSUFFICIENT) are listed separately.

## Script to call
```
.venv/bin/python scripts/score_kotter.py --run runs/<run_id>
```
Copy the script's terminal output into chat as is. **Do not compute, round, re-state or "correct" the result yourself.**

## Confidence rule
Per indicator (`common.py`): High = 2+ independent sources (different source and doc type) with at least one FACT; Medium = one FACT, or 2+ consistent COMPANY_CLAIMs; Low = claims or inference only; Insufficient = nothing. An INFERENCE card alone → INSUFFICIENT. Framework confidence = the lowest confidence among the indicators it used.

## Failure behaviour
- Wrong run status → the script refuses; report it.
- Missing evidence → INSUFFICIENT, excluded from averages, never 0; rules that need it are "not evaluable".
- Conflicting cards → the highest-tier source's anchor is used and `conflict = true` (feeds R8).

## Test cases
`tests/test_golden.py` — test_golden.py::test_kotter_4_5
