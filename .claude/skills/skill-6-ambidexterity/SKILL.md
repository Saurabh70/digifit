---
name: skill-6-ambidexterity
description: DigiFit Skill 6 — Ambidexterity (how digital is housed). Calls scripts/score_ambidexterity.py and reports its output; never computes the result itself.
---

# Skill 6 — Ambidexterity (how digital is housed)

## Purpose
Classify how exploration (digital) is housed relative to the exploiting core: Structural, Integrated, Contextual or None.

## Inputs
- `runs/<id>/cards.json` — only cards that are quote-verified **and** CP2 accepted or retagged
- `runs/<id>/sources.json` (tiers), `config/rules.yaml → frameworks.ambidexterity`
- `runs/<id>/framework_results.json → miles_snow` (posture), where needed

## Outputs (file + schema)
- `runs/<id>/indicator_scores.json` — per indicator: `{"score": 0|1|2|"INSUFFICIENT", "anchor", "evidence_ids", "scoring_ids", "confidence", "conflict", "sources"}`
- `runs/<id>/framework_results.json → ambidexterity`:
  `{"result": "Contextual", "confidence": "...", "indicators_used": ["IN-14","IN-15","IN-16","IN-22"], "calculation": "..."}`

## Indicator IDs owned
IN-14, IN-15, IN-16

## Rubric anchors
| ID | Indicator | High (2) | Mid (1) | Low (0) | Type |
|---|---|---|---|---|---|
| IN-14 | Separate digital unit or subsidiary | Exists with own leader | Exists | None | enacted |
| IN-15 | Dedicated digital budget | Disclosed amount | Mentioned | None | enacted |
| IN-16 | Links between digital unit and core | Formal | Informal | None | enacted |

Scoring order: indicator scores first (shared rule in `common.py`), then the framework calculation:
- Structural = IN-14 = 2 and IN-15 ≥ 1.
- Integrated = IN-14 ≤ 1 and IN-16 = 2.
- Contextual = neither, but IN-22 ≥ 1 (default, spec gap: IN-22 digital KPIs in pay stands in for incentives).
- None otherwise.
- Three-valued logic: if an INSUFFICIENT input leaves the class undecided, the result is INSUFFICIENT. Always INSUFFICIENT if IN-14 and IN-16 are both missing.

## Script to call
```
.venv/bin/python scripts/score_ambidexterity.py --run runs/<run_id>
```
Copy the script's terminal output into chat as is. **Do not compute, round, re-state or "correct" the result yourself.**

## Confidence rule
Per indicator (`common.py`): High = 2+ independent sources (different source and doc type) with at least one FACT; Medium = one FACT, or 2+ consistent COMPANY_CLAIMs; Low = claims or inference only; Insufficient = nothing. An INFERENCE card alone → INSUFFICIENT. Framework confidence = the lowest confidence among the indicators it used.

## Failure behaviour
- Wrong run status → the script refuses; report it.
- Missing evidence → INSUFFICIENT, excluded from averages, never 0; rules that need it are "not evaluable".
- Conflicting cards → the highest-tier source's anchor is used and `conflict = true` (feeds R8).

## Test cases
`tests/test_golden.py` — test_golden.py::test_missing_not_absent_in22
