---
name: skill-3-miles-snow
description: DigiFit Skill 3 — Miles and Snow (what the strategy demands). Calls scripts/score_miles_snow.py and reports its output; never computes the result itself.
---

# Skill 3 — Miles and Snow (what the strategy demands)

## Purpose
Classify the firm's digital posture (Prospector, Analyzer, Defender or Reactor) from its **claimed** ambition. It runs first because every other framework is compared against the profile it sets (report Table 4.1).

## Inputs
- `runs/<id>/cards.json` — only cards that are quote-verified **and** CP2 accepted or retagged
- `runs/<id>/sources.json` (tiers), `config/rules.yaml → frameworks.miles_snow`
- `runs/<id>/framework_results.json → miles_snow` (posture), where needed

## Outputs (file + schema)
- `runs/<id>/indicator_scores.json` — per indicator: `{"score": 0|1|2|"INSUFFICIENT", "anchor", "evidence_ids", "scoring_ids", "confidence", "conflict", "sources"}`
- `runs/<id>/framework_results.json → miles_snow`:
  `{"result": "Analyzer", "posture_sum": 4, "required_profile": {...}, "confidence": "Medium", "indicators_used": ["IN-01","IN-02","IN-03","IN-04"], "calculation": "IN-01=2 + IN-02=1 + IN-03=1 = 4 → Analyzer"}`

## Indicator IDs owned
IN-01, IN-02, IN-03, IN-04

## Rubric anchors
| ID | Indicator | High (2) | Mid (1) | Low (0) | Type |
|---|---|---|---|---|---|
| IN-01 | Digital revenue or growth targets | Numeric target | Stated without number | Absent | claimed |
| IN-02 | New digital products or platforms | Two or more in two years | One | None | claimed |
| IN-03 | How digital is framed | Mainly growth | Mixed | Mainly cost saving | claimed |
| IN-04 | Named digital owner and budget | Both | One | Neither | claimed |

Scoring order: indicator scores first (shared rule in `common.py`), then the framework calculation:
- Reactor if IN-01 = 0 and IN-04 = 0: stop; the design is not analysed and the dashboard leads with "Strategy incoherence".
- Otherwise posture_sum = IN-01 + IN-02 + IN-03 → 5–6 Prospector, 3–4 Analyzer, 0–2 Defender.
- Any of IN-01..IN-03 INSUFFICIENT → posture INSUFFICIENT (rules that need posture are not evaluable). If IN-01 = 0 and IN-04 is INSUFFICIENT, Reactor cannot be ruled out → INSUFFICIENT.
- The required profile for the posture is read from `config/rules.yaml → required_profile`.

## Script to call
```
.venv/bin/python scripts/score_miles_snow.py --run runs/<run_id>
```
Copy the script's terminal output into chat as is. **Do not compute, round, re-state or "correct" the result yourself.**

## Confidence rule
Per indicator (`common.py`): High = 2+ independent sources (different source and doc type) with at least one FACT; Medium = one FACT, or 2+ consistent COMPANY_CLAIMs; Low = claims or inference only; Insufficient = nothing. An INFERENCE card alone → INSUFFICIENT. Framework confidence = the lowest confidence among the indicators it used.

## Failure behaviour
- Wrong run status → the script refuses; report it.
- Missing evidence → INSUFFICIENT, excluded from averages, never 0; rules that need it are "not evaluable".
- Conflicting cards → the highest-tier source's anchor is used and `conflict = true` (feeds R8).

## Test cases
`tests/test_golden.py` — test_golden.py::test_miles_snow_analyzer_4_1, ::test_reactor
