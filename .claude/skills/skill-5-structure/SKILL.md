---
name: skill-5-structure
description: DigiFit Skill 5 — Mechanistic and organic design (does the structure fit?). Calls scripts/score_structure.py and reports its output; never computes the result itself.
---

# Skill 5 — Mechanistic and organic design (does the structure fit?)

## Purpose
Place the enacted structure on the mechanistic–organic scale and find the dimension furthest from what the posture needs.

## Inputs
- `runs/<id>/cards.json` — only cards that are quote-verified **and** CP2 accepted or retagged
- `runs/<id>/sources.json` (tiers), `config/rules.yaml → frameworks.structure`
- `runs/<id>/framework_results.json → miles_snow` (posture), where needed

## Outputs (file + schema)
- `runs/<id>/indicator_scores.json` — per indicator: `{"score": 0|1|2|"INSUFFICIENT", "anchor", "evidence_ids", "scoring_ids", "confidence", "conflict", "sources"}`
- `runs/<id>/framework_results.json → structure`:
  `{"result": "mixed", "average": 2.2, "dimensions": {"centralisation": 2, ...}, "furthest_dimension": "formalisation", "confidence": "...", "calculation": "(2+3+2+2+2)/5 = 2.2 → mixed"}`

## Indicator IDs owned
IN-09, IN-10, IN-11, IN-12, IN-13

## Rubric anchors
| ID | Indicator | High (2) | Mid (1) | Low (0) | Type |
|---|---|---|---|---|---|
| IN-09 | Digital head's reporting line | CEO and exec committee | Other CXO | 2+ levels below CEO | enacted |
| IN-10 | Delegation of authority | Delegated to units | Mixed | Board/CEO approval | enacted |
| IN-11 | Formalisation language | Agile/product terms | Mixed | Policy/procedure terms | enacted |
| IN-12 | Layers between digital teams and CEO | One | Two | Three or more | enacted |
| IN-13 | Product/agile roles in postings | Common | Some | Rare (sample of 20-30) | enacted |

Scoring order: indicator scores first (shared rule in `common.py`), then the framework calculation:
- Convert anchors to a mechanistic scale: high = 1, mid = 2, low = 3.
- Dimension map (default, spec gap): centralisation = IN-10, formalisation = IN-11, hierarchy = IN-12, role flexibility = IN-13, digital proximity = IN-09.
- At least 3 scored dimensions, otherwise INSUFFICIENT.
- Average to 1 decimal (half-up): ≤ 1.6 organic, 1.7–2.3 mixed, ≥ 2.4 mechanistic.
- Furthest dimension: largest |score − posture target| (Prospector 1, Analyzer 2, Defender none).

## Script to call
```
.venv/bin/python scripts/score_structure.py --run runs/<run_id>
```
Copy the script's terminal output into chat as is. **Do not compute, round, re-state or "correct" the result yourself.**

## Confidence rule
Per indicator (`common.py`): High = 2+ independent sources (different source and doc type) with at least one FACT; Medium = one FACT, or 2+ consistent COMPANY_CLAIMs; Low = claims or inference only; Insufficient = nothing. An INFERENCE card alone → INSUFFICIENT. Framework confidence = the lowest confidence among the indicators it used.

## Failure behaviour
- Wrong run status → the script refuses; report it.
- Missing evidence → INSUFFICIENT, excluded from averages, never 0; rules that need it are "not evaluable".
- Conflicting cards → the highest-tier source's anchor is used and `conflict = true` (feeds R8).

## Test cases
`tests/test_golden.py` — test_golden.py::test_structure_4_3, ::test_structure_too_few_dims
