---
name: skill-4-thompson
description: DigiFit Skill 4 — Thompson (does coordination match the work?). Calls scripts/score_thompson.py and reports its output; never computes the result itself.
---

# Skill 4 — Thompson (does coordination match the work?)

## Purpose
Compare the coordination the flagship digital initiatives require (pooled, sequential, reciprocal) with the coordination mechanisms actually in evidence.

## Inputs
- `runs/<id>/cards.json` — only cards that are quote-verified **and** CP2 accepted or retagged
- `runs/<id>/sources.json` (tiers), `config/rules.yaml → frameworks.thompson`
- `runs/<id>/framework_results.json → miles_snow` (posture), where needed

## Outputs (file + schema)
- `runs/<id>/indicator_scores.json` — per indicator: `{"score": 0|1|2|"INSUFFICIENT", "anchor", "evidence_ids", "scoring_ids", "confidence", "conflict", "sources"}`
- `runs/<id>/framework_results.json → thompson`:
  `{"result": "required 3, actual 2", "required": 3, "actual": 2, "confidence": "Low", "indicators_used": [...], "calculation": "..."}`

## Indicator IDs owned
IN-05, IN-06, IN-07, IN-08

## Rubric anchors
| ID | Indicator | High (2) | Mid (1) | Low (0) | Type |
|---|---|---|---|---|---|
| IN-05 | Functions per flagship initiative | 4+, two-way flow | Two or three | One | enacted |
| IN-06 | Cross-functional teams or squads | Named and staffed | Mentioned | None | enacted |
| IN-07 | Integrator roles or digital council | Formal | Ad hoc | None | enacted |
| IN-08 | Shared KPIs across functions | Disclosed | Mentioned | None | enacted |

Scoring order: indicator scores first (shared rule in `common.py`), then the framework calculation:
- Required level from IN-05: 2 → 3 (reciprocal), 1 → 2 (sequential), 0 → 1 (pooled).
- Actual level: 3 if any of IN-06/07/08 = 2; 2 if any = 1; otherwise 1.
- If none of IN-06/07/08 is 2 and any of them is INSUFFICIENT, actual is INSUFFICIENT (a missing mechanism is not an absent one); the lower bound is printed for information.

## Script to call
```
.venv/bin/python scripts/score_thompson.py --run runs/<run_id>
```
Copy the script's terminal output into chat as is. **Do not compute, round, re-state or "correct" the result yourself.**

## Confidence rule
Per indicator (`common.py`): High = 2+ independent sources (different source and doc type) with at least one FACT; Medium = one FACT, or 2+ consistent COMPANY_CLAIMs; Low = claims or inference only; Insufficient = nothing. An INFERENCE card alone → INSUFFICIENT. Framework confidence = the lowest confidence among the indicators it used.

## Failure behaviour
- Wrong run status → the script refuses; report it.
- Missing evidence → INSUFFICIENT, excluded from averages, never 0; rules that need it are "not evaluable".
- Conflicting cards → the highest-tier source's anchor is used and `conflict = true` (feeds R8).

## Test cases
`tests/test_golden.py` — test_golden.py::test_thompson_4_2_r2_fires
