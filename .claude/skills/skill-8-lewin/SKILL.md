---
name: skill-8-lewin
description: DigiFit Skill 8 — Lewin's force field (what pushes for and against). Calls scripts/score_lewin.py and reports its output; never computes the result itself.
---

# Skill 8 — Lewin's force field (what pushes for and against)

## Purpose
Weigh driving forces against restraining forces to rate readiness, and name the largest restraint (which drives option OP-08).

## Inputs
- `runs/<id>/cards.json` — only cards that are quote-verified **and** CP2 accepted or retagged
- `runs/<id>/sources.json` (tiers), `config/rules.yaml → frameworks.lewin`
- `runs/<id>/framework_results.json → miles_snow` (posture), where needed

## Outputs (file + schema)
- `runs/<id>/indicator_scores.json` — per indicator: `{"score": 0|1|2|"INSUFFICIENT", "anchor", "evidence_ids", "scoring_ids", "confidence", "conflict", "sources"}`
- `runs/<id>/framework_results.json → lewin`:
  `{"result": "Moderate", "drivers_total": 7, "restraints_total": 6, "net": 1, "largest_restraint": {...}, "forces": [...], "calculation": "7 − 6 = +1 → Moderate"}`

## Indicator IDs owned
IN-23, IN-24, IN-25, IN-26

## Rubric anchors
| ID | Indicator | High (2) | Mid (1) | Low (0) | Type |
|---|---|---|---|---|---|
| IN-23 | Driving forces cited | Several, specific | One | None | enacted |
| IN-24 | Workforce restraints | VRS, layoffs or union disputes | Some | None | enacted |
| IN-25 | Skill restraints | High attrition, low training | Mixed | Low attrition, high training | enacted |
| IN-26 | Legacy systems as a constraint | Named as a constraint | Mentioned | Not mentioned | enacted |

Scoring order: indicator scores first (shared rule in `common.py`), then the framework calculation:
- One accepted card = one force. Drivers: IN-23. Restraints: IN-24..IN-26.
- Strength: 3 = high anchor + Tier 1 source + the quote contains a number; 2 = high or mid anchor; 1 = otherwise.
- Net = Σ drivers − Σ restraints → ≥ +2 High, −1..+1 Moderate, ≤ −2 Low.
- INSUFFICIENT if IN-23 has no accepted card or none of IN-24..26 has one (missing ≠ absent).

## Script to call
```
.venv/bin/python scripts/score_lewin.py --run runs/<run_id>
```
Copy the script's terminal output into chat as is. **Do not compute, round, re-state or "correct" the result yourself.**

## Confidence rule
Per indicator (`common.py`): High = 2+ independent sources (different source and doc type) with at least one FACT; Medium = one FACT, or 2+ consistent COMPANY_CLAIMs; Low = claims or inference only; Insufficient = nothing. An INFERENCE card alone → INSUFFICIENT. Framework confidence = the lowest confidence among the indicators it used.

## Failure behaviour
- Wrong run status → the script refuses; report it.
- Missing evidence → INSUFFICIENT, excluded from averages, never 0; rules that need it are "not evaluable".
- Conflicting cards → the highest-tier source's anchor is used and `conflict = true` (feeds R8).

## Test cases
`tests/test_golden.py` — test_golden.py::test_lewin_4_6
