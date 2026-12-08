# DigiFit — how it works (one page)

**The question.** Can this company's organisation design deliver its digital strategy, and where does it fall short?

## Flow (every box is AI, Script or Human)

```mermaid
flowchart LR
  A["Sourcing<br/>AI"]:::ai --> B["CP1 review<br/>Human"]:::human --> X["Extraction<br/>AI"]:::ai --> Q["Quote check<br/>Script"]:::script
  Q --> E["CP2 review<br/>Human"]:::human --> S["Skills 3-8 scoring<br/>Script"]:::script --> G["Diagnosis R1-R8<br/>Script"]:::script
  G --> O["Options<br/>Script"]:::script --> W["Explanations<br/>AI"]:::ai --> R["Dashboard + checks<br/>Script"]:::script
  classDef ai fill:#fdeee6,stroke:#e8622c,color:#111
  classDef script fill:#e3f3e5,stroke:#2e7d32,color:#111
  classDef human fill:#e6eefc,stroke:#3b5bdb,color:#111
```

## What AI does and does not do

| AI does | AI never does |
|---|---|
| Finds public sources (official filings first) and downloads only URLs the consultant approves | Score an indicator, pick a posture, fire a rule, set severity or choose an option |
| Copies verbatim quotes, proposes an anchor and an evidence tag (one prompt per indicator) | Edit a quote so it passes the quote check, or re-add a rejected quote |
| Writes 2–3 sentence explanations of options the scripts already selected (labelled AI-written, logged) | Treat missing evidence as a zero — missing is INSUFFICIENT |

## How one score is made (IN-01, synthetic Company X)

1. **Quote** (EV-003, Company X Bank — Annual Report FY2025-26 (SYNTHETIC), page 1): “We aim to source 30% of retail loans through digital channels by FY2028.”
2. **Quote check:** exact match, score 100.0 → verified = True. **CP2:** accepted by the consultant.
3. **Indicator score** (common.py): 1 card(s) agree on 'high' → IN-01 = **2**, confidence Low.
4. **Posture** (score_miles_snow.py): IN-01=2 + IN-02=1 + IN-03=1 = 4 → Analyzer (Reactor test: IN-01=2, IN-04=2 → not Reactor).

## How the verdict is formed

- **R1 Structural misfit** — Prospector AND centralisation = 3 AND formalisation = 3
- **R2 Coordination misfit** — required coordination 3 AND actual ≤ 2
- **R3 Ambidexterity gap** — Analyzer AND ambidexterity ∈ {Contextual, None}
- **R4 Execution stall** — avg(S1–S3) ≥ 1.5 AND avg(S6–S8) < 0.5
- **R5 Low readiness** — Lewin net ≤ −2
- **R6 Technology-only transformation** — posture ∈ {Prospector, Analyzer} AND (IN-15 = 2 OR IN-02 = 2) AND structure ∈ {mixed, mechanistic} AND IN-06 ≤ 1 AND IN-07 ≤ 1
- **R7 Say-do gap** — posture_sum ≥ 4 AND mean of scored (IN-06, 07, 08, 21, 22) < 1.0
- **R8 Tension, not resolved** — any indicator with conflict = true

Any INSUFFICIENT input makes a rule *not evaluable* (never 'not fired'). Severity starts at Medium, moves with context (high-turbulence sector +1) and is capped at Medium when the weakest input is Low. Overall: no misfit = Fit; only Low/Medium, at most 2 = Broad fit; 3+ misfits or exactly one High = Partial misfit; 2+ High = Misfit; Reactor = Strategy incoherence. R8 tensions go to the consultant and do not count. A verdict without a complete trace (verdict → rule → framework → indicator → card → page) is not shown.

## How we know it works (latest eval run)

_From evals/results_latest.json, generated 2026-12-05T19:57:14+05:30._

| Eval | Target | Actual | Result |
|---|---|---|---|
| 1. Quote fidelity | 100% verified; 20/20 fakes rejected | 96/96 accepted cards verified (100%); 20/20 fakes rejected | PASS |
| 2. Tagging | ≥ 80% agreement, plus Cohen's kappa | PENDING — 0/10 sample cards coded by members (gold must be human-coded; see evals/gold/README.md) | PENDING |
| 3. Scoring consistency | Scripts identical 100%; member disagreements listed | scripts identical on 4/4 runs; members: PENDING — 0/10 indicators coded | PASS |
| 4. Diagnosis | Exactly the expected rules fire | Company X (synthetic): fired ['R2', 'R3'] vs expected ['R2', 'R3'] (course case not added yet) | PASS |
| 5. Robustness | Confidence drops; R8 fires on contradictory; nothing above Low on buzzword; no invented verdicts | weak: mean confidence 1.038 vs 1.462; contradictory: R8 fired; buzzword: max confidence Low, 7 rules not evaluable; invented verdicts: 0 | PASS |
| 6. Trace completeness | 100% | 7/7 fired rules fully traced (100%) | PASS |
| 7. Source validity | All required sources found or flagged MISSING | RUN-companyx-synthetic: 3/3 sources valid; RUN-eternal-20261205-1: 7/7 sources valid; RUN-state-20261205-1: 0/0 sources valid; RUN-swiggy-20261205-1: 6/7 sources valid; RUN-trent-20261204-1: 2/2 sources valid; manual packs PENDING (none in evals/gold/) | FAIL |

## Limits

Public data cannot show informal power, real decision times, team culture, middle-management behaviour or internal politics; each report lists these and how a consultant would check them. Firms present themselves positively, disclosure falls with company size and annual data lags. Tagging is done by the AI assistant in a chat session, so it is not perfectly reproducible run to run — that is why every card passes a human CP2. The Company X example above is SYNTHETIC — illustration only.
