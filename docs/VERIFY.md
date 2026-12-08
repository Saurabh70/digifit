# VERIFY — proof per build phase

Real terminal output, pasted by the build after each phase. Environment: macOS, Python 3.11.18 in .venv.

## Phase 1 — structure, config, CLAUDE.md, SKILL.md files

```
$ .venv/bin/python -m pytest tests/test_config.py -v
tests/test_config.py::test_26_indicators PASSED                          [  6%]
tests/test_config.py::test_claimed_vs_enacted PASSED                     [ 12%]
tests/test_config.py::test_8_options PASSED                              [ 18%]
tests/test_config.py::test_rules_reference_valid_ids PASSED              [ 25%]
tests/test_config.py::test_skill_md_headings_in_order[digifit-run] PASSED [ 31%]
tests/test_config.py::test_skill_md_headings_in_order[skill-1-sourcing] PASSED [ 37%]
tests/test_config.py::test_skill_md_headings_in_order[skill-2-evidence-mapping] PASSED [ 43%]
tests/test_config.py::test_skill_md_headings_in_order[skill-3-miles-snow] PASSED [ 50%]
tests/test_config.py::test_skill_md_headings_in_order[skill-4-thompson] PASSED [ 56%]
tests/test_config.py::test_skill_md_headings_in_order[skill-5-structure] PASSED [ 62%]
tests/test_config.py::test_skill_md_headings_in_order[skill-6-ambidexterity] PASSED [ 68%]
tests/test_config.py::test_skill_md_headings_in_order[skill-7-kotter] PASSED [ 75%]
tests/test_config.py::test_skill_md_headings_in_order[skill-8-lewin] PASSED [ 81%]
tests/test_config.py::test_skill_md_headings_in_order[skill-9-diagnosis] PASSED [ 87%]
tests/test_config.py::test_26_prompts PASSED                             [ 93%]
tests/test_config.py::test_claude_md PASSED                              [100%]
============================== 16 passed in 0.03s ==============================
```

## Phase 2 — common.py, six scoring scripts, diagnose.py, select_options.py

Golden tests from §5 that need no run folder (the broken-trace, script-guard and state-guard tests are Phase 3).

```
$ .venv/bin/python -m pytest tests/test_golden.py -v
tests/test_golden.py::test_miles_snow_analyzer_4_1 PASSED                [  5%]
tests/test_golden.py::test_reactor PASSED                                [ 11%]
tests/test_golden.py::test_thompson_4_2_r2_fires PASSED                  [ 17%]
tests/test_golden.py::test_thompson_missing_mechanism_is_not_absent PASSED [ 23%]
tests/test_golden.py::test_structure_4_3 PASSED                          [ 29%]
tests/test_golden.py::test_structure_too_few_dims PASSED                 [ 35%]
tests/test_golden.py::test_structure_bands_and_rounding PASSED           [ 41%]
tests/test_golden.py::test_kotter_4_5 PASSED                             [ 47%]
tests/test_golden.py::test_kotter_s5_s7_default_insufficient PASSED      [ 52%]
tests/test_golden.py::test_lewin_4_6 PASSED                              [ 58%]
tests/test_golden.py::test_inference_only PASSED                         [ 64%]
tests/test_golden.py::test_missing_not_absent_in22 PASSED                [ 70%]
tests/test_golden.py::test_conflict_tier1_wins_r8_fires PASSED           [ 76%]
tests/test_golden.py::test_confidence_ladder PASSED                      [ 82%]
tests/test_golden.py::test_ambidexterity_classes PASSED                  [ 88%]
tests/test_golden.py::test_r1_r5_r6_r7_and_severity PASSED               [ 94%]
tests/test_golden.py::test_overall_verdict_bands PASSED                  [100%]
============================== 17 passed in 0.04s ==============================
```

Note: the first run had 1 failure in test_overall_verdict_bands. The test input also met R7 (posture_sum 4, action mean 0.3 < 1.0), so R7 fired correctly. The test input was wrong, not the code; IN-21 and IN-22 were added to the input so only R2 fires.

## Phase 3 — quote_match, trace_check, state machine, apply_review, run_checks, network/import guard

```
$ .venv/bin/python -m pytest tests/test_quote_match.py tests/test_state_machine.py tests/test_trace.py tests/test_guards.py tests/test_sources.py -v
tests/test_quote_match.py::test_exact_and_normalisation PASSED           [  4%]
tests/test_quote_match.py::test_fuzzy_small_difference_passes PASSED     [  8%]
tests/test_quote_match.py::test_changed_number_rejected PASSED           [ 12%]
tests/test_quote_match.py::test_removed_negation_rejected PASSED         [ 16%]
tests/test_quote_match.py::test_changed_word_rejected PASSED             [ 20%]
tests/test_quote_match.py::test_page_correction_plus_minus_one PASSED    [ 25%]
tests/test_quote_match.py::test_wrong_page_beyond_one_rejected PASSED    [ 29%]
tests/test_quote_match.py::test_short_and_missing_page PASSED            [ 33%]
tests/test_quote_match.py::test_fixture_planted_fake_rejected_and_kept PASSED [ 37%]
tests/test_quote_match.py::test_edited_rejected_quote_refused PASSED     [ 41%]
tests/test_quote_match.py::test_cli_recheck PASSED                       [ 45%]
tests/test_state_machine.py::test_diagnose_before_cp2_refuses PASSED     [ 50%]
tests/test_state_machine.py::test_other_refusals PASSED                  [ 54%]
tests/test_state_machine.py::test_checkpoints_are_the_only_way_through PASSED [ 58%]
tests/test_state_machine.py::test_cp1_requires_every_source_decided PASSED [ 62%]
tests/test_trace.py::test_fixture_traces_pass PASSED                     [ 66%]
tests/test_trace.py::test_broken_trace_detected PASSED                   [ 70%]
tests/test_trace.py::test_tampered_quote_detected PASSED                 [ 75%]
tests/test_trace.py::test_unapproved_source_breaks_trace PASSED          [ 79%]
tests/test_guards.py::test_no_ai_imports_anywhere PASSED                 [ 83%]
tests/test_guards.py::test_network_only_in_fetch_source PASSED           [ 87%]
tests/test_guards.py::test_no_todo_or_placeholder_in_pipeline_scripts PASSED [ 91%]
tests/test_guards.py::test_claimed_enacted_separation_in_fixture PASSED  [ 95%]
tests/test_sources.py::test_log_extract_missing PASSED                   [100%]
============================== 24 passed in 5.72s ==============================

$ .venv/bin/python evals/eval_1_quote_fidelity.py   (key fields)
actual: 25/25 accepted cards verified (100%); 20/20 fakes rejected
pass: True
fakes by kind: {'fabricated': '6/6', 'altered_number': '5/5', 'negation': '4/4', 'word_swap': '3/3', 'wrong_page': '2/2'}

$ .venv/bin/python evals/eval_6_trace.py   (key fields)
actual: 2/2 fired rules fully traced (100%)
pass: True
```

Finding: with the spec's plain rule (rapidfuzz partial_ratio ≥ 95 alone), 8 of the 20 planted fakes would have been VERIFIED: all 5 altered-number fakes (scores 98.6–99.1), 2 negation fakes and 1 word swap. quote_match.py therefore adds three guards to the fuzzy path (all numbers, negation words and words of 4+ letters must appear in the matched window). Logged in OPEN_QUESTIONS.md. A first test run also showed the negation guard counting a 'not' from the padding next to the matched window; it now counts negations in the exact aligned text only.

## Phase 4 — Company X fixture + make_fixture_run.py

expected_diagnosis.json was written by hand from the fixture cards and rules.yaml BEFORE the first pipeline run; the first run matched it with no changes.

```
$ .venv/bin/python -m pytest tests/test_end_to_end.py -v
tests/test_end_to_end.py::test_end_to_end_matches_expected PASSED        [ 20%]
tests/test_end_to_end.py::test_options_and_insufficient PASSED           [ 40%]
tests/test_end_to_end.py::test_quote_check_expectations PASSED           [ 60%]
tests/test_end_to_end.py::test_checks_all_pass_and_logs PASSED           [ 80%]
tests/test_end_to_end.py::test_rerun_is_deterministic PASSED             [100%]
============================== 5 passed in 6.41s ===============================

$ .venv/bin/python fixtures/company_x_synthetic/make_fixture_run.py   (diagnosis section of the log)
[Skill 9] Diagnosis — RUN-companyx-synthetic
  posture: Analyzer (Low)   readiness: Moderate (Low)
  R1 Structural misfit                NOT_FIRED      condition not met: posture=Analyzer, centralisation (IN-10)=2, formalisation (IN-11)=3
  R2 Coordination misfit              FIRED          condition met: required coordination=3, actual coordination=2  severity Medium [base Medium +1 high-turbulence sector (banking) → High ; weakest input confidence Low → capped at Medium]
  R3 Ambidexterity gap                FIRED          condition met: posture=Analyzer, ambidexterity=Contextual  severity Medium [base Medium +1 high-turbulence sector (banking) → High ; weakest input confidence Low → capped at Medium]
  R4 Execution stall                  NOT_FIRED      condition not met: avg(S1–S3)=1.3, avg(S6–S8)=1.5
  R5 Low readiness                    NOT_FIRED      condition not met: Lewin net=-1
  R6 Technology-only transformation   NOT_FIRED      condition not met: posture=Analyzer, IN-15 Dedicated digital budget=1, IN-02 New digital products or platforms=1, structure class=mixed, IN-06 Cross-functional teams or squads=1, IN-07 Integrator roles or digital council=1
  R7 Say-do gap                       NOT_FIRED      condition not met: posture_sum=4, mean of scored (IN-06, IN-07, IN-08, IN-21, IN-22)=1.2
  R8 Tension, not resolved            NOT_FIRED      no indicator has conflicting evidence
  OVERALL VERDICT: Broad fit  (2 Low/Medium misfit(s) (≤ 2), no High; fired: R2, R3)
```

## Phase 5 — build_dashboard.py + template

```
$ .venv/bin/python scripts/build_dashboard.py --run runs/RUN-companyx-synthetic
Wrote /Users/saurabhkumar/Desktop/DWO Tool/runs/RUN-companyx-synthetic/dashboard.html (135 KB)
  note: showcase.html not built yet — 'Under the hood' tab shows 'Not built'

$ .venv/bin/python -m pytest tests/test_dashboard.py -v
tests/test_dashboard.py::test_dashboard_self_contained PASSED            [ 25%]
tests/test_dashboard.py::test_no_verdict_without_trace PASSED            [ 50%]
tests/test_dashboard.py::test_broken_trace_hides_verdict PASSED          [ 75%]
tests/test_dashboard.py::test_dashboard_refuses_without_trace PASSED     [100%]
============================== 4 passed in 3.84s ===============================
```

Opened runs/RUN-companyx-synthetic/dashboard.html from disk (file://) in the in-app browser: no console errors; all 11 tabs have content; clicking EV-024 shows page 2 of SRC-002 with the quote highlighted (page corrected from 1); the trace explorer draws R2 as verdict → rule → framework → indicator → card → page. The browser preview had no internet, so Mermaid did not load; the page now says so next to each diagram and shows the diagram source plus the same counts in a table. Bug found and fixed: the header showed status DIAGNOSING because the data was captured before the status changed to REPORT_READY.


## Phase 6 — evals, one-pager

`.venv/bin/python evals/run_all_evals.py`:

```
Eval 1 Quote fidelity         PASS     target: 100% verified; 20/20 fakes rejected
    actual: 25/25 accepted cards verified (100%); 20/20 fakes rejected
Eval 2 Tagging                PENDING  target: ≥ 80% agreement, plus Cohen's kappa
    actual: PENDING — 0/10 sample cards coded by members (gold must be human-coded; see evals/gold/README.md)
Eval 3 Scoring consistency    PASS     target: Scripts identical 100%; member disagreements listed
    actual: scripts identical on 1/1 runs; members: PENDING — 0/10 indicators coded
Eval 4 Diagnosis              PASS     target: Exactly the expected rules fire
    actual: Company X (synthetic): fired ['R2', 'R3'] vs expected ['R2', 'R3'] (course case not added yet)
Eval 5 Robustness             PASS     target: Confidence drops; R8 fires on contradictory; nothing above Low on buzzword; no invented verdicts
    actual: weak: mean confidence 1.038 vs 1.462; contradictory: R8 fired; buzzword: max confidence Low, 6 rules not evaluable; invented verdicts: 0
Eval 6 Trace completeness     PASS     target: 100%
    actual: 2/2 fired rules fully traced (100%)
Eval 7 Source validity        PASS     target: All required sources found or flagged MISSING
    actual: RUN-companyx-synthetic: 3/3 sources valid; manual packs PENDING (none in evals/gold/)
summary: {'pass': 6, 'fail': 0, 'pending': 1}  → /Users/saurabhkumar/Desktop/DWO Tool/evals/results_latest.json
```

Fix made during this phase: at first, Eval 5 failed on IN-05, where confidence went from Low to Low. Low is already the bottom of the scale, so it cannot drop. The criterion was changed: it fails only if confidence **rose**, or if it started above Low and did **not** drop. Eval 2 stays PENDING until two group members code the gold tags (OPEN_QUESTIONS Q24).

`scripts/build_one_pager.py` wrote `docs/ONE_PAGER.md` (54 lines) from RUN-companyx-synthetic and `evals/results_latest.json`.

## Phase 6b — showcase.html ("Under the hood")

`scripts/build_showcase.py`: `Wrote showcase.html (732 KB): 113 files, 28 prompts, 10 SKILL.md, 22 scripts, 7 evals, 7 invariants`.

Stale-build guard checked: right after `tests/test_showcase.py` was added, `test_no_repo_file_missing` failed with `tests/test_showcase.py is in the repo but not in showcase.html — rebuild it`. After a rebuild it passes.

```
tests/test_showcase.py::test_all_prompts PASSED                          [ 16%]
tests/test_showcase.py::test_all_skill_md PASSED                         [ 33%]
tests/test_showcase.py::test_every_script PASSED                         [ 50%]
tests/test_showcase.py::test_all_evals_and_invariants PASSED             [ 66%]
tests/test_showcase.py::test_three_mermaid_diagrams PASSED               [ 83%]
tests/test_showcase.py::test_no_repo_file_missing PASSED                 [100%]
============================== 6 passed in 0.07s ===============================
72 passed in 10.12s
```

Browser check. The in-app browser pane would not open local files of this size, so the page was rendered in headless Chrome (`--dump-dom`, from file://). Results:
- 3 Mermaid diagrams rendered (`data-processed="true"`, 3 `<svg>`);
- highlight.js applied;
- all 6 sub-tabs contain real content: how (pipeline + click-through), prompts (frameworks, IN-01..26), files (tree from `.claude/skills/`), evals (pass 6, fail 0, pending 1), checks (the 7 invariants with code and the run result), questions (OPEN_QUESTIONS.md).

The Company X dashboard was rebuilt (1089 KB) to embed the evals, one-pager and showcase.

## Phase 7 — live run: "run DigiFit on Trent Limited" (RUN-trent-20261204-1)

Chat flow followed `.claude/skills/digifit-run/SKILL.md`. The run stopped three times for the user:
1. **Download approval.** The user approved the FY2025-26 annual report and the Q2 FY27 investor deck.
2. **CP1.** The user approved SRC-001 and SRC-002.
3. **CP2.** The user accepted all 26 cards.

Download notes:
- The approved annual-report link (with `%20`) returned 404.
- The BSE filing of 30 May 2026 held only the 2-page cover letter. It was deleted and never logged.
- The report was fetched from the same Trent document server as `Annual_Report_FY_2025-26.pdf` (261 PDF pages).
- Governance report, BRSR and earnings calls were logged as MISSING, with notes. Governance is at PDF pages 128–139 and the BRSR at PDF pages 140–165, both inside SRC-001.

Extraction:
- 26 cards, all exact matches (score 100).
- 9 source–indicator pairs not found.
- IN-12, IN-13 and IN-20 have no source type in the pack (job postings, leadership page, earnings calls).

Scoring output (unchanged):

```
################ score_miles_snow.py
[Skill 3] Miles and Snow — RUN-trent-20261204-1
  IN-01 Digital revenue or growth targets            score=1            conf=Low          cards=EV-001
  IN-02 New digital products or platforms            score=1            conf=Medium       cards=EV-002,EV-003
  IN-03 How digital is framed                        score=1            conf=Medium       cards=EV-004,EV-005
  IN-04 Named digital owner and budget               score=1            conf=Low          cards=EV-006
  calculation: IN-01=1 + IN-02=1 + IN-03=1 = 3 → Analyzer (Reactor test: IN-01=1, IN-04=1 → not Reactor)
  RESULT: Analyzer   confidence: Low
  indicators used: IN-01, IN-02, IN-03, IN-04
  required profile: {'centralisation': 'Medium', 'coordination': 'Plans plus cross-functional teams', 'digital_housing': 'Structural ambidexterity', 'structure_target': 'mixed'}
################ score_thompson.py
[Skill 4] Thompson — RUN-trent-20261204-1
  IN-05 Functions per flagship initiative            score=2            conf=Low          cards=EV-007
  IN-06 Cross-functional teams or squads             score=1            conf=Low          cards=EV-008
  IN-07 Integrator roles or digital council          score=1            conf=Low          cards=EV-009
  IN-08 Shared KPIs across functions                 score=INSUFFICIENT conf=Insufficient cards=-
  calculation: required: IN-05=2 → 3 (reciprocal / mutual adjustment); actual: IN-06=1, IN-07=1, IN-08=INSUFFICIENT → INSUFFICIENT (at least 2; IN-08 not evidenced — missing is not absent)
  RESULT: required 3, actual INSUFFICIENT   confidence: Low
  indicators used: IN-05, IN-06, IN-07
################ score_structure.py
[Skill 5] Mechanistic/organic — RUN-trent-20261204-1 (posture read from miles_snow: Analyzer)
  IN-09 Digital head's reporting line                score=INSUFFICIENT conf=Insufficient cards=-
  IN-10 Delegation of authority                      score=INSUFFICIENT conf=Insufficient cards=-
  IN-11 Formalisation language                       score=0            conf=Low          cards=EV-010,EV-011  CONFLICT
  IN-12 Layers between digital teams and CEO         score=INSUFFICIENT conf=Insufficient cards=-
  IN-13 Product/agile roles in postings              score=INSUFFICIENT conf=Insufficient cards=-
  calculation: centralisation(IN-10)=INSUFFICIENT, formalisation(IN-11)=3, hierarchy(IN-12)=INSUFFICIENT, role_flexibility(IN-13)=INSUFFICIENT, digital_proximity(IN-09)=INSUFFICIENT → 1 scored dimension(s) < 3 → INSUFFICIENT
  RESULT: INSUFFICIENT   confidence: Insufficient
  indicators used: IN-11
################ score_ambidexterity.py
[Skill 6] Ambidexterity — RUN-trent-20261204-1
  IN-14 Separate digital unit or subsidiary          score=1            conf=Low          cards=EV-012
  IN-15 Dedicated digital budget                     score=1            conf=Low          cards=EV-013
  IN-16 Links between digital unit and core          score=1            conf=Low          cards=EV-014
  IN-22 Digital KPIs in KMP remuneration             score=INSUFFICIENT conf=Insufficient cards=EV-019
  calculation: Structural (IN-14=2 and IN-15≥1): IN-14=1, IN-15=1 → false; Integrated (IN-14≤1 and IN-16=2): IN-16=1 → false; Contextual (IN-22≥1, default): IN-22=INSUFFICIENT → unknown → INSUFFICIENT
  RESULT: INSUFFICIENT   confidence: Insufficient
  indicators used: IN-14, IN-15, IN-16
################ score_kotter.py
[Skill 7] Kotter — RUN-trent-20261204-1
  IN-17 Urgency in chair/CEO letter                  score=1            conf=Low          cards=EV-015
  IN-18 Guiding coalition                            score=INSUFFICIENT conf=Insufficient cards=EV-016
  IN-19 Vision with measurable targets               score=INSUFFICIENT conf=Insufficient cards=-
  IN-20 Consistency across four earnings calls       score=INSUFFICIENT conf=Insufficient cards=-
  IN-21 Reported digital metrics                     score=1            conf=Low          cards=EV-017,EV-018  CONFLICT
  IN-22 Digital KPIs in KMP remuneration             score=INSUFFICIENT conf=Insufficient cards=EV-019
  missing stages (0): -;  not evidenced (INSUFFICIENT): ['S2', 'S3', 'S4', 'S5', 'S7', 'S8']
  calculation: unfreeze: S1=1, S2=INSUFFICIENT, S3=INSUFFICIENT, S4=INSUFFICIENT → avg 1.0; change: S5=INSUFFICIENT, S6=1, S7=INSUFFICIENT → avg 1.0; refreeze: S8=INSUFFICIENT → avg INSUFFICIENT → current phase = change
  RESULT: change   confidence: Low
  indicators used: IN-17, IN-21
################ score_lewin.py
[Skill 8] Lewin — RUN-trent-20261204-1
  IN-23 Driving forces cited                         score=1            conf=Low          cards=EV-020,EV-021,EV-022  CONFLICT
  IN-24 Workforce restraints                         score=INSUFFICIENT conf=Insufficient cards=-
  IN-25 Skill restraints                             score=0            conf=Low          cards=EV-023,EV-024,EV-025  CONFLICT
  IN-26 Legacy systems as a constraint               score=1            conf=Low          cards=EV-026
    driver    EV-020 IN-23 anchor=high tier=1 number=False → strength 2
    driver    EV-021 IN-23 anchor=mid tier=1 number=False → strength 2
    driver    EV-022 IN-23 anchor=mid tier=1 number=False → strength 2
    restraint EV-023 IN-25 anchor=high tier=1 number=True → strength 3
    restraint EV-024 IN-25 anchor=high tier=1 number=False → strength 2
    restraint EV-025 IN-25 anchor=low tier=1 number=True → strength 1
    restraint EV-026 IN-26 anchor=mid tier=1 number=False → strength 2
  calculation: drivers [EV-020(IN-23)=2 + EV-021(IN-23)=2 + EV-022(IN-23)=2] = 6; restraints [EV-023(IN-25)=3 + EV-024(IN-25)=2 + EV-025(IN-25)=1 + EV-026(IN-26)=2] = 8; drivers 6 − restraints 8 = -2 → Low
  RESULT: Low   confidence: Low
  indicators used: IN-23, IN-25, IN-26
  largest restraint: EV-023 (IN-25, strength 3)

################ diagnose.py
[Skill 9] Diagnosis — RUN-trent-20261204-1
  posture: Analyzer (Low)   readiness: Low (Low)
  R1 Structural misfit                NOT_EVALUABLE  INSUFFICIENT input(s): centralisation (IN-10)
  R2 Coordination misfit              NOT_EVALUABLE  INSUFFICIENT input(s): actual coordination
  R3 Ambidexterity gap                NOT_EVALUABLE  INSUFFICIENT input(s): ambidexterity
  R4 Execution stall                  NOT_FIRED      condition not met: avg(S1–S3)=1.0, avg(S6–S8)=1.0
  R5 Low readiness                    FIRED          condition met: Lewin net=-2  severity Medium [base Medium +1 high-turbulence sector (retail) → High ; weakest input confidence Low → capped at Medium]
  R6 Technology-only transformation   NOT_EVALUABLE  INSUFFICIENT input(s): structure class
  R7 Say-do gap                       NOT_FIRED      condition not met: posture_sum=3, mean of scored (IN-06, IN-07, IN-08, IN-21, IN-22)=1.0
  R8 Tension, not resolved            FIRED          conflicting cards on IN-11, IN-21, IN-23, IN-25 → to the consultant
  OVERALL VERDICT: Broad fit  (1 Low/Medium misfit(s) (≤ 2), no High; fired: R5; not evaluable: R1, R2, R3, R6)
exit=0
################ select_options.py
[Skill 9] Options — RUN-trent-20261204-1
  R5 Low readiness (Medium): only 1 of 1 options fit (< 2); all returned, non-fitting marked 'fit not confirmed'
    OP-08 Reduce the largest restraining force          fits_when [True] → True
exit=0
################ trace_check.py
[trace] RUN-trent-20261204-1: 2/2 fired rule(s) have a complete chain
  R5 Low readiness: PASS
  R8 Tension, not resolved: PASS
exit=0

[checks] RUN-trent-20261204-1
  PASS  Every required source is present or flagged MISSING
  PASS  CP1 and CP2 both have audit entries
  PASS  100% of accepted cards are verified
  PASS  Claimed indicators fed only Skill 3
  PASS  Every fired rule has a complete trace
  PASS  Every verdict shown maps to a fired rule
  PASS  Every AI-written text is logged in ai_log.jsonl
```

### Comparison with report §9.2 (Trent worked application)

| Item | Report §9.2 | DigiFit run | Match? | Why it differs |
|---|---|---|---|---|
| Overall verdict | Broad fit | Broad fit | Yes | |
| Miles & Snow | Defender in digital | Analyzer (sum 3, Low) | No | FY2025-26 annual report: digital framed as mixed growth/efficiency (IN-03 = 1), a stated intent to grow online (IN-01 = 1) and new platforms (IN-02 = 1). The report probably used FY2024-25 and read these as 0. |
| R2 coordination misfit | Met (Low) | Not evaluable | No (expected) | IN-08 has no evidence, so "actual" is INSUFFICIENT. Missing ≠ absent (SPEC_DIFFS D6, OPEN_QUESTIONS Q13). Required = 3 (IN-05 = 2); the lower bound for actual is 2. |
| Structure | Insufficient | INSUFFICIENT (1 of 5 dimensions) | Yes | |
| Ambidexterity | Integrated | INSUFFICIENT | No | IN-16 = 1, not 2, so Integrated is false; IN-22 has only an INFERENCE card, so Contextual cannot be decided. |
| Kotter phase | Change | change | Yes | |
| Lewin | 7 vs 7, Moderate | drivers 6 vs restraints 8 (net −2), Low → R5 fired (Medium) | No | The BRSR attrition table (59.28%, strength 3) is counted as a restraint, plus the attrition risk text and the legacy-network mention. |
| R8 | — | Fired (conflicts on IN-11, IN-21, IN-23, IN-25) | n/a | Sent to the consultant |

Overall: 3 of 7 items match. Two differences come from the build spec's "missing ≠ absent" rule (R2, ambidexterity). Two come from evidence in the newer FY2025-26 report (posture, Lewin). A new spec gap was found: inside the top tier, IN-25's conflict goes to the lower anchor (OPEN_QUESTIONS Q25).

## Follow-up change 1 — page targeting (find_pages.py)

What was built:
- `config/indicator_keywords.yaml`: 8–15 keywords for each of IN-01..IN-26, including Indian-filing variants such as "skill upgradation", "Digital Banking Unit", "Committees of the Board", "Digital / Technology", plus `settings.top_n: 12` and `snippet_chars: 200`.
- `scripts/find_pages.py <run_id> <source_id> <indicator_id>`:
  - Matching is case-insensitive and whole-word. It tolerates plurals (s/es, y→ies), line breaks between words, ligatures and soft hyphens.
  - Ranking: distinct keywords, then total hits, then page number (Q26).
  - Prints the top N pages with hit counts and a 200-character snippet.
  - Records the pages read in `run.json → page_targeting` and `pages_read`, and keeps a log in `page_targeting.jsonl`.
  - Zero hits: it records `not_found` itself (step `find_pages`, `pages_read: []`).
- `scripts/log_extra_pages.py`: the only way to read other pages. It needs a reason of at least 15 characters and writes an `extra_pages` entry to `ai_log.jsonl`.
- `add_card.py` now **refuses** a card whose page was neither targeted nor logged as an extra page.
- Skill 2 SKILL.md and digifit-run SKILL.md Step 2: calling find_pages first is mandatory.
- Flow checker (Extraction box): "pages read: X of Y total". Runs from before this change show "not recorded".
- The fixture builder now calls find_pages for every (source, indicator) pair, as a live run does. Cards on untargeted pages are dropped and listed in `fixture_skipped.json`; the main pack must drop none.

Problems the new tests and evals caught (and the fixes):
1. **Keyword gap.** The fixture build first refused K07, because the IN-14 list had "digital unit" but the text says "Digital Banking Unit". Added "Digital Banking Unit" (the RBI term for this unit in Indian banks) and "business unit".
2. **Eval 5 crashed.** Robustness-pack cards B01 and N02 sit on pages with 0 keyword hits, so a live run would never read them. The fixture now follows the rule strictly and drops them (Q28). Eval 5 passes again.
3. **Eval 7 failed** once the Trent run was included: `docs.trent-tata.com` was not in that run's allow-list. Added an audited `new_run.py --add-domain … --reason …`. It was used for Trent, citing the 30 May 2026 exchange letter. The eval still checks every source.

Held-out check on the real Trent report (keywords were not written from it). Rank of each accepted card's page:

```
EV-001 IN-01 p117  rank 2
EV-002 IN-02 p77   rank 26   MISSED by top 12
EV-003 IN-02 p117  rank — (0 hits on page)   MISSED by top 12
EV-004 IN-03 p8    rank 2
EV-005 IN-03 p77   rank 1
EV-006 IN-04 p68   rank 1
EV-007 IN-05 p77   rank 1
EV-008 IN-06 p77   rank 1
EV-009 IN-07 p91   rank 1
EV-010 IN-11 p68   rank 1
EV-011 IN-11 p77   rank 73   MISSED by top 12
EV-012 IN-14 p77   rank 37   MISSED by top 12
EV-013 IN-15 p77   rank 3
EV-014 IN-16 p77   rank 1
EV-015 IN-17 p8    rank 1
EV-016 IN-18 p66   rank 2
EV-017 IN-21 p10   rank 1
EV-018 IN-21 p117  rank 2
EV-019 IN-22 p179  rank 15   MISSED by top 12
EV-020 IN-23 p114  rank 3
EV-021 IN-23 p74   rank 2
EV-022 IN-23 p74   rank 2
EV-023 IN-25 p142  rank 13   MISSED by top 12
EV-024 IN-25 p75   rank 4
EV-025 IN-25 p95   rank 1
EV-026 IN-26 p111  rank 2
recall@12 on Trent (accepted cards, held out): 20/26
```

Tests:
```
tests/test_find_pages.py::test_keyword_map_complete PASSED               [ 10%]
tests/test_find_pages.py::test_matching_rules PASSED                     [ 20%]
tests/test_find_pages.py::test_ligatures_and_soft_hyphens_normalised PASSED [ 30%]
tests/test_find_pages.py::test_planted_quote_pages_rank_top5 PASSED      [ 40%]
tests/test_find_pages.py::test_pages_read_logged_and_shown PASSED        [ 50%]
tests/test_find_pages.py::test_zero_hits_records_not_found_without_reading PASSED [ 60%]
tests/test_find_pages.py::test_card_on_unread_page_refused_until_extra_pages_logged PASSED [ 70%]
tests/test_find_pages.py::test_cli_refuses_outside_extracting PASSED     [ 80%]
tests/test_end_to_end.py::test_checks_all_pass_and_logs PASSED           [ 90%]
tests/test_sources.py::test_add_domain_needs_evidence_and_is_audited PASSED [100%]
============================== 10 passed in 3.61s ==============================
81 passed in 8.52s
```

Evals:
```
Eval 1 Quote fidelity         PASS     target: 100% verified; 20/20 fakes rejected
    actual: 51/51 accepted cards verified (100%); 20/20 fakes rejected
Eval 2 Tagging                PENDING  target: ≥ 80% agreement, plus Cohen's kappa
    actual: PENDING — 0/10 sample cards coded by members (gold must be human-coded; see evals/gold/README.md)
Eval 3 Scoring consistency    PASS     target: Scripts identical 100%; member disagreements listed
    actual: scripts identical on 2/2 runs; members: PENDING — 0/10 indicators coded
Eval 4 Diagnosis              PASS     target: Exactly the expected rules fire
    actual: Company X (synthetic): fired ['R2', 'R3'] vs expected ['R2', 'R3'] (course case not added yet)
Eval 5 Robustness             PASS     target: Confidence drops; R8 fires on contradictory; nothing above Low on buzzword; no invented verdicts
    actual: weak: mean confidence 1.038 vs 1.462; contradictory: R8 fired; buzzword: max confidence Low, 7 rules not evaluable; invented verdicts: 0
Eval 6 Trace completeness     PASS     target: 100%
    actual: 4/4 fired rules fully traced (100%)
Eval 7 Source validity        PASS     target: All required sources found or flagged MISSING
    actual: RUN-companyx-synthetic: 3/3 sources valid; RUN-trent-20261204-1: 2/2 sources valid; manual packs PENDING (none in evals/gold/)
summary: {'pass': 6, 'fail': 0, 'pending': 1}  → /Users/saurabhkumar/Desktop/DWO Tool/evals/results_latest.json
```

## Follow-up change 2 — table-cell evidence

What was built:
- **Card type.** `evidence_kind` is `text` (default) or `table_cell`. A table_cell card stores `table_label`, `row_label`, `column_label`, `value` (as printed) and `page_no`. Its quote is built as "Table: <label> → <row> / <column> = <value>", so the duplicate checks, the edited-rejected checks and the Lewin "contains a number" check keep working.
- **`quote_match.match_cell()`**, run on the stated page and then ±1:
  - **Table parser first.** pymupdf `find_tables()`. When a table has the row (ratio ≥ 90 on the first two cells) and a *unique* column header (ratio ≥ 90), the actual cell must equal the value, giving `verified_by: table_parser`. A different cell value is rejected, even if the value appears elsewhere on the page.
  - **Proximity otherwise:** (a) the exact value string is on the page and not inside a longer number, (b) the row label's partial_ratio is ≥ 90, (c) the value is within 400 characters of the row label. This gives `verified_by: proximity`.
  - The matched window is stored (`match_window`, plus `table_row` for the parser).
  - Thresholds are in `rules.yaml → quote_match.table_cell`.
- **Callers.** `verify_card()` dispatches on the card kind and is used by `add_card.py`, `trace_check.py`, the `quote_match.py` CLI and Eval 1. Text cards keep the old rules (`test_text_cards_unchanged`).
- **Dashboard.** A table_cell card shows "Table: label → row / column = value" and "verified by …", and highlights the matched window on the page. Screenshot: `docs/verify_change2_table_cell_card.png`.
- **Fixture.** `fixtures/table_cell/make_table_pdf.py` builds a SYNTHETIC BRSR PDF with real reportlab Tables: turnover table, training table, and a two-level-header table.
- Skill 2 SKILL.md documents when and how to write a table_cell card.
- Fixed in passing: the SYNTHETIC banner said "Company X" on every synthetic run. It now uses the run's company name.

Found while building: on Trent's real BRSR page, "Total" sits under several years. The parser picked the first match, which was correct only by luck. It now declines when the column header is ambiguous and falls back to proximity, logged as Q30.

Read-only check on the real Trent BRSR (SRC-001, PDF page 142). No cards were added to the Trent run:
```
Permanent Employees / Total = 59.28 → VERIFIED (table_parser) — table parser: cell (row 2, column 3) = '59.28'
Permanent Employees / Total = 59.82 → REJECTED (None) — page 142: table parser: cell for 'Permanent Employees' / 'Total' is '59.28', not '59.82'; page 141: value '59.82' not on
Permanent Workers / Total = 59.28 → REJECTED (None) — page 142: table parser: cell for 'Permanent Workers' / 'Total' is '', not '59.28'; page 141: value '59.28' not on the pa
```

Tests:
```
tests/test_table_cell.py::test_correct_cell_verifies_by_table_parser PASSED [ 11%]
tests/test_table_cell.py::test_wrong_value_rejected PASSED               [ 22%]
tests/test_table_cell.py::test_right_value_wrong_row_label_rejected PASSED [ 33%]
tests/test_table_cell.py::test_proximity_fallback_and_its_limit PASSED   [ 44%]
tests/test_table_cell.py::test_value_inside_longer_number_not_matched PASSED [ 55%]
tests/test_table_cell.py::test_page_correction_and_missing_fields PASSED [ 66%]
tests/test_table_cell.py::test_text_cards_unchanged PASSED               [ 77%]
tests/test_table_cell.py::test_table_cell_end_to_end_run PASSED          [ 88%]
tests/test_table_cell.py::test_ambiguous_column_header_falls_back_to_proximity PASSED [100%]
============================== 9 passed in 3.80s ===============================
90 passed in 12.46s
```

Evals: 6 pass, 0 fail, 1 pending (Eval 2), unchanged.

## Follow-up change 3 — manual source drop as a first-class path

**What changed**
- `scripts/fetch_source.py` (rewritten): saves to `runs/<id>/inbox/`; sends a Chrome User-Agent plus Accept / Accept-Language headers; timeout 20 s, one retry (`config/rules.yaml → fetch`). 401/403/404/429/timeout are **not retried**: the URL goes to `runs/<id>/manual_download_needed.csv` (url, suggested_name, reason, attempts, at), the script prints `MANUAL DOWNLOAD NEEDED` and exits 3. A later successful fetch removes the row.
- `scripts/import_sources.py` (new): `--make-manifest` writes `inbox_manifest.csv` (url_if_known pre-filled from the manual list); `--manifest … --confirmed-by` or `--file … --doc-type --fy --title --url --confirmed-by` imports PDF/HTML/TXT through `log_source.log` (sha256, tier, duplicate refusal), sets `origin: manual_inbox`, removes the file from the inbox, extracts pages, audits `IMPORT_SOURCE`. Rows not confirmed by the user, with a bad FY or unknown doc_type are skipped with a reason. Only before CP1.
- `scripts/import_jobs.py` (new): CSV (title, company, date, url, description) → one "job postings pack" source, doc_type `job_postings`, **tier 3**, one page per posting; other-company and empty rows are excluded and listed. `postings` list stored on the source.
- `scripts/common.py`: `job_sample_score` — when a CP1-approved pack exists, IN-13 = share of postings whose title matches a product/agile role title; n < 15 → INSUFFICIENT "sample too small (n=X)". `scripts/trace_check.py`: `check_sample` traces IN-13 to each matched posting page. Dashboard shows "job sample: SRC-00x (n=…, matched …)" for IN-13.
- `config/rules.yaml`: `fetch`, `job_postings: 3`, `structure.in13_job_sample`. Skill 1 SKILL.md, `source_checklist.md`, digifit-run SKILL.md Step 1: manual list → STOP → user drops files → import before CP1.

**Proof — `tests/test_manual_sources.py`** (local `http.server` on 127.0.0.1 with fake URLs; no internet)
```
tests/test_manual_sources.py::test_403_lands_in_manual_download_csv_without_retry PASSED
tests/test_manual_sources.py::test_429_and_timeout_not_retried PASSED
tests/test_manual_sources.py::test_server_error_retried_once_then_saved_with_browser_headers PASSED
tests/test_manual_sources.py::test_fetch_refused_without_approval PASSED
tests/test_manual_sources.py::test_inbox_import_produces_valid_sources PASSED
tests/test_manual_sources.py::test_import_refused_after_cp1 PASSED
tests/test_manual_sources.py::test_jobs_csv_20_rows_becomes_20_page_tier3_source PASSED
tests/test_manual_sources.py::test_in13_scored_from_job_sample PASSED
tests/test_manual_sources.py::test_in13_sample_too_small_is_insufficient PASSED
tests/test_manual_sources.py::test_in13_unapproved_pack_not_used PASSED
10 passed
```
What the three required tests assert:
- **403 → manual list:** the server saw exactly 1 request; the CSV row is `(url, forbidden.pdf, HTTP 403, 1)`; nothing saved. 429 and a 1 s timeout likewise give 1 attempt each; a 500 is retried once and then saved, with a `Mozilla/5.0 … Chrome/` User-Agent.
- **Inbox import:** a PDF (the URL from the manual list, now downloaded by hand), an HTML press note and an unconfirmed TXT with a bad FY. Result: `SRC-001` brsr tier 1, 3 pages, sha256, `url` = the manual-list URL, `origin manual_inbox`; `SRC-002` press_release from HTML → text; TXT skipped ("must look like FY2025-26", "not confirmed") and still in inbox; duplicate bytes refused; `--make-cp1` works on the result.
- **Jobs CSV, 20 rows (+1 other company, +1 empty title):** one source, job_postings, tier 3, 20 pages, 20 postings, 2 excluded; page 3 starts `Job posting 3 of 20\nTitle: Scrum Master`.

CLI output (scratch demo, synthetic):
```
IMPORTED jobs.csv → SRC-001 job postings pack: 20 postings = 20 pages (tier 3, FY2026-27)
  excluded row 21 'Product Manager': company 'OtherCo Ltd' is not Jobco (synthetic)
IN-13: 2 high Low | 7 of 20 postings (35%) have a product/agile role title → Common → 'high' (high ≥ 30%, mid ≥ 10%)
```
n = 10 → `INSUFFICIENT`, working `sample too small (n=10); need at least 15 postings`. A pack rejected at CP1 is not used (IN-13 falls back to cards). Tampering with a matched posting page makes `trace_check` report `IN-13: posting title 'Product Manager - App' not on SRC-001 page 1`.

**One test fixed, not the code:** the first run of the jobs test expected FY2025-26, but the synthetic dates run to 2026-09-15, which is FY2026-27 (April–March). The expectation was wrong; the code was right.

**Regression:** full suite 100 passed (was 90; +10). Evals 6 pass, 0 fail, 1 pending (unchanged). Company X fixture, showcase and both dashboards rebuilt; neither existing run has a job pack, so their IN-13 is unchanged. `test_guards::test_network_only_in_fetch_source` still passes — `import_sources.py` reads the manual CSV directly instead of importing `fetch_source`.

New spec gaps: Q31–Q34 in OPEN_QUESTIONS.md.

## Follow-up change 4 — text extraction quality guard

**What changed**
- `scripts/extract_pages.py`:
  - Stored page text is cleaned losslessly by `quote_match.clean_text`: ligature glyphs (ﬀ ﬁ ﬂ ﬃ ﬄ ﬅ ﬆ) become letters, and soft hyphens are removed. A soft hyphen at a line break rejoins the word.
  - Each PDF page records its text length and image count. A page is flagged image-only if it has fewer than 50 characters of text and at least one image.
  - If more than 20% of a source's pages are flagged, the source gets `low_text_quality: true`. The result is stored as `sources.json → text_quality {flagged_pages, flagged, pages, share, low_text_quality}`. No OCR.
- `scripts/apply_review.py --make-cp1`: prints `WARNING SRC-00x: scanned/image PDF – evidence may be missed (k of n pages image-only: …)`. `cp1_review.csv` gains `text_quality_warning` and `origin` columns.
- Dashboard source log: a red chip "scanned/image PDF – evidence may be missed" (the tooltip lists the pages), the count of image-only pages, and a "manual" marker.
- `scripts/quote_match.py → normalise` is applied to both quote and page. It now covers:
  - ligatures and soft hyphens, including a soft hyphen at a line break;
  - ₹ / Rs. / INR → rs (whole word only, so "rsvp" and "Mrs." are untouched);
  - digit grouping 1,23,456 = 123,456 = 123456 (a comma is removed only when 2–3 digits follow, so "2,3" stays);
  - crore / crores / cr. → crore, and lakh / lakhs / lac / lacs → lakh.
- `scripts/find_pages.py → search_text` also joins soft-hyphen breaks, so keywords are found.
- `config/rules.yaml → text_quality {min_chars: 50, max_flagged_share: 0.20, cp1_warning}`.
- Skill 1, Skill 2 and digifit-run SKILL.md: show the warning at CP1; list what gets normalised.

**Before the change (probe):** `normalise("trans­\nformation ₹1,23,456 … Rs. 123,456")` gave `'trans formation rs 1,23,456 … rs 123,456'`. The word was split, and the two numbers did not match. Ligatures already worked through NFKC.

**Proof — `tests/test_text_quality.py`**
```
tests/test_text_quality.py::test_image_only_page_flagged PASSED
tests/test_text_quality.py::test_threshold_is_more_than_20_percent PASSED
tests/test_text_quality.py::test_text_quality_rule_unit PASSED
tests/test_text_quality.py::test_ligature_and_soft_hyphen_quote_verifies PASSED
tests/test_text_quality.py::test_ligature_quote_verifies_on_real_pdf_page PASSED
tests/test_text_quality.py::test_rupee_and_indian_number_formats PASSED
tests/test_text_quality.py::test_list_commas_and_words_are_not_merged PASSED
tests/test_text_quality.py::test_table_cell_value_in_indian_format PASSED
8 passed
```

- **Image-only page flagged.** A 5-page synthetic PDF has these pages: text, image only, image plus "Figure 3", image plus a long paragraph, and a blank page with no image.
  - Result: `flagged_pages [2, 3]`, share 0.4, `low_text_quality true`.
  - `extract_pages.py` prints `WARNING low_text_quality: scanned/image PDF – evidence may be missed (2 of 5 pages image-only: 2, 3)`. `--make-cp1` prints the same warning and puts it in the CSV.
  - With 1 of 5 pages flagged (exactly 20%), there is no warning: "1 image-only page(s) (2; below the 20% source threshold)".
- **Ligature quote verifies.** The PDF is built with an embedded Georgia font. Its raw text really contains U+FB01 "ﬁ", U+FB03 "ﬃ" and U+00AD (the soft hyphen).
  - The stored page reads "financial difficulties of digital transformation".
  - The quote "The financial difficulties of digital transformation are behind us" verifies `exact`, and `find_pages` finds "digital transformation".
  - The same case on an in-memory page also runs where Georgia is not installed.
- **₹ and Indian numbers.** "Rs. 123,456 Cr", "INR 123456 crores" and "₹1,23,456 crore" all match a page reading "₹ 1,23,456 crore". Changed digits (123,465) and a changed unit (lakh) are rejected. A table cell with value `123,456` verifies against "₹ 1,23,456"; `110,201` is rejected.

**No existing verdicts changed:** all 134 existing cards across 6 runs (Trent, Company X and the eval packs) were re-verified with the new normalisation. Result: **0 changed** (verified flag and match status are identical).

**Real document check (read-only, Trent run not modified):**

| Source | Pages | Image-only | Share | low_text_quality | Ligatures in raw text |
|---|---|---|---|---|---|
| SRC-001 Integrated Annual Report FY2025-26 | 261 | 47 | 18% | no | ﬁ 1,817 · ﬂ 137 · soft hyphens 0 |
| SRC-002 Investor Presentation Q2 FY27 | 36 | 3 | 8% | no | 0 |

The image-only pages in the annual report are photo and design spreads (p19: "View More" ×4; p20: "Urban Fresh"), not scans. It sits just under the line; see Q36.

**Regression:** full suite 108 passed (was 100; +8). Evals 6 pass, 0 fail, 1 pending; Eval 1 still rejects 20/20 fakes. Fixture, showcase and both dashboards were rebuilt.

New spec gaps: Q35–Q37.

## Start page — `dashboard.html` asks "Which company today?" (user request, between changes 4 and 5)

**What changed**
- `scripts/build_home.py` and `templates/home.html.j2` (new) write `<project>/dashboard.html`. It has:
  - a "Which company today?" box (required), plus optional sector, size, ownership and website;
  - a Start button, which checks the inputs and writes `run DigiFit on <company> (sector: …; size: …; ownership: …; website: …)`, copied to the clipboard;
  - a list of previous runs with their status, result and a link to each run's dashboard.

  The page makes no network requests. A page opened from disk cannot start the AI assistant or the scripts, so the run still happens in the chat, with CP1 and CP2.
- `new_run.py` and `build_dashboard.py` rebuild the start page, but only for runs in `runs/`, so test runs in temp folders don't touch it. Each run's dashboard has a "← New company" link back to the start page.
- digifit-run SKILL.md Step 0: if only the name is given, the AI assistant proposes sector, size, ownership and website with reasons, and stops until the user confirms them. It never creates a run on guessed values.

**Proof — `tests/test_home.py`**
```
tests/test_home.py::test_start_page_asks_for_company PASSED
tests/test_home.py::test_start_page_lists_runs_with_dashboard_links PASSED
tests/test_home.py::test_start_page_makes_no_network_requests PASSED
tests/test_home.py::test_request_builder PASSED            (page's own JS run under node)
tests/test_home.py::test_run_dashboard_links_back_to_start_page PASSED
5 passed
```
`test_request_builder` checks these inputs:

| Input | Result |
|---|---|
| `"  Trent   Limited "` | `run DigiFit on Trent Limited` |
| All fields filled in (`https://www.trentlimited.com/en/investors`) | `… (sector: retail; size: large; ownership: private; website: trentlimited.com)` |
| Empty name | "Type the company name." |
| Size "huge" | Refused |
| A bad domain | Refused |
| Backticks or newlines in the name | Removed |

**Browser check:** opened in the in-app browser, typed "Trent Limited", clicked Start. The page showed `run DigiFit on Trent Limited` with "copied to the clipboard" and listed both previous runs with dashboard links.

**Regression:** 113 passed (was 108; +5). Evals 6 pass, 0 fail, 1 pending.

## Start page: live progress, clickable links, approval panels (2026-12-05)

Asked for: progress shown on `dashboard.html` while a run works; "Open dashboard" links that click; approvals taken on the page.

What changed
- `scripts/common.py`: every `Run.save` / `Run.append_jsonl` on a run under `runs/` rebuilds the start page (at most once a second; a pending rebuild runs at exit). Runs outside `runs/` (tests) never touch it; `DIGIFIT_NO_HOME=1` turns it off.
- `scripts/build_home.py`: per active run, an 8-stage progress list (done / working / waiting for you / to do) with live counts, the last 8 events from `run.json` history, `audit.jsonl` and `ai_log.jsonl`, and approval panels for downloads, CP1 and CP2. Written atomically.
- `scripts/propose_downloads.py` (new): records proposed URLs in `download_proposals.json` so the page can list them. No network, approves nothing.
- `templates/home.html.j2`: progress cards, tick-box / approve-reject / accept-reject-retag panels, "Build my reply" (copies text such as `CP2 for RUN-x: accept EV-001; retag EV-003 anchor=mid: "note"`), reload every 10 s while a run is active (paused as soon as you type or choose).
- Approvals still count only as chat messages: the page builds the text, you paste it. A file or page can never approve a download or checkpoint.
- Links: the cause was that the app's browser pane shows a local file as a snapshot, where relative links have no base. Absolute `file://` links did not help: clicked from the http preview they were blocked (tested; nothing happened). Final: relative links (work from disk and at http://localhost:8765/dashboard.html via the `digifit-static` preview), switched to the absolute `file://` address only when the page is a data:/about: snapshot.
- `.claude/skills/digifit-run/SKILL.md`: calls `propose_downloads.py`, mentions the page panels, and repeats that approvals come only from chat.

Tests (`tests/test_home.py`, 11 passed)
- `test_start_page_lists_runs_with_dashboard_links`: relative href and absolute fallback.
- `test_progress_stages_and_activity`: stage states for CP1 / downloads / CP2 / finished runs; activity order.
- `test_approval_panels_show_only_what_waits`: download states fetched / pending / manual; CP1 scanned-PDF warning; unverified and already-reviewed cards not offered; text from files is HTML-escaped.
- `test_page_never_approves_by_itself`: no outside URLs, no fetch/XHR/beacon, one form only.
- `test_reply_builders` (node): reply text for downloads, CP1, CP2; a reject or retag without a note is refused.
- `test_propose_downloads_validates_and_needs_presourcing`: no duplicates; non-http and unknown doc types refused; refused after SOURCING.
- `test_pipeline_writes_refresh_start_page`: rebuild on write, never for runs outside `runs/`, throttled.

Browser check (in-app pane, http://localhost:8765)
- A demo page with three fake runs: CP2 retag with no note gave "Add a note to say why EV-001 is retagged."; after adding a note: `CP2 for RUN-cp2: accept none; retag EV-001 anchor=mid: "weak claim"`; CP1: `CP1 for RUN-cp1: approve SRC-001; reject SRC-002: "scanned"`; downloads: `Downloads for RUN-dl: approve #2`; auto-refresh showed "paused" after the first choice.
- Real start page: clicking "Open dashboard" on Eternal opened `runs/RUN-eternal-20261205-1/dashboard.html#report`, which has the "← New company" link back.

Full suite: `119 passed`. Evals: `{'pass': 6, 'fail': 0, 'pending': 1}` (unchanged).

## Start page redesign (2026-12-05)

Asked for: a more interactive, better-looking start page, Airbnb-inspired.

What changed
- `templates/home.html.j2`: sticky top bar with a live indicator; a large pill-shaped search bar (Company · Sector · Size · Ownership · Website · Start) and clickable sector chips; a 4-step "how it works" strip; each active run is a card with an avatar, a % progress bar, the current step, and tabs (Your approval with a count badge · Progress · Activity), and the open tab is remembered across auto-reloads; approval rows use Approve/Reject (Accept/Reject/Retag) toggles, on/off switches for downloads, and "Approve all" / "Accept all"; "All runs" is a card grid with a coloured cover, status, progress, posture and readiness, plus filter pills and a company search; a "copied" toast; `/` focuses the company box; works at phone width.
- `scripts/build_home.py`: adds display fields (initials, colour, % done, current step, posture, readiness, verdict, fired rules). Nothing else changed.
- Unchanged: no network requests, no external fonts or images; the page still only builds reply text; approvals count only in the chat. The reply builders are the same functions, still tested with node.
- `tests/test_home.py::test_start_page_asks_for_company` now builds an empty page to check autofocus (the box deliberately does not grab focus while a run is active, and the Reliance run was active, so the old check depended on the contents of `runs/`).

Full suite after rebuilding the showcase: 119 passed.

Browser check (http://localhost:8765): desktop and phone width. Demo with fake runs: retag without a note → "Add a note to say why EV-001 is retagged."; then `CP2 for RUN-cp2: accept none; retag EV-001 anchor=mid: "weak claim"`; CP1 reject with a note → `CP1 for RUN-cp1: approve SRC-001; reject SRC-002: "scanned"`; Approve all → `CP1 for RUN-cp1: approve SRC-001, SRC-002`; switching off download #2 → `Downloads for RUN-dl: approve none; do not download #2`; filter Ready and search "cp1" show the right cards; auto-refresh shows "Paused while you fill this in" after the first click.

## Fix: "Uncaught (in promise) #<Object>" on run dashboards (2026-12-05)

Symptom: every load of a run dashboard (e.g. `runs/RUN-eternal-20261205-1/dashboard.html`) logged `Uncaught (in promise) #<Object>`; the start page and `showcase.html` on their own did not.
Found by elimination in the browser: both Mermaid diagrams parse and render; a copy of the dashboard with the Mermaid CDN script removed still logged the error; a copy with the "Under the hood" `<iframe srcdoc>` removed did not (two reloads, including the diagram tab). The dashboard loaded the whole showcase page (with its own Mermaid and highlight.js) into a hidden 0×0 iframe on every page load.
Fix:
- `templates/dashboard.html.j2`: the iframe holds the showcase in `data-srcdoc` and gets `srcdoc` only when the Under the hood tab is first opened (`loadShowcase()`); the dashboard also loads faster.
- `templates/dashboard.html.j2`, `templates/showcase.html.j2`: `mermaid.run()` returns a promise, so the old `try { … } catch` never caught a failure; it now has `.catch()` that logs a plain warning and leaves the diagram source visible.
Test: `tests/test_dashboard.py::test_showcase_iframe_loads_only_when_opened`. Browser after rebuild: no new console error on load (#report, #flow); opening Under the hood loads the showcase with its 3 diagrams drawn and no error. Dashboards for Eternal, Trent and Company X rebuilt.

## App mode: local web app + OpenRouter free model (2026-12-05)
- Files: `scripts/llm_client.py`, `scripts/ai_extract.py`, `scripts/ai_explain.py`, `scripts/serve.py`, `config/llm.yaml`;
  changed `scripts/build_home.py`, `templates/home.html.j2`, `scripts/select_options.py` (save_explanation()),
  `scripts/propose_downloads.py` (skip), `tests/test_guards.py`, `.claude/launch.json`.
- Tests `tests/test_app.py` (11): JSON parsing and key rules, host lock, 429 retry, no-key stop, extraction with a fake
  model (true quote verified, invented quote rejected, quote from a page not sent refused), pause on rate limit and resume,
  batching budget, explanations validated, server locks (Host, token, Origin, run id, static paths, token never on disk),
  upload name cleaning, decision validation. Guards: `test_llm_client_talks_only_to_openrouter`,
  `test_serve_binds_localhost_and_needs_token`. Full suite: **133 passed**. Evals: 6 pass, 1 pending.
- Live check in the browser pane (two throwaway synthetic runs, then moved to Trash): created a run from the page,
  imported a synthetic PDF, CP1 from the page, extraction blocked until a key is set, live free-model list from
  openrouter.ai, CP2 from the page, scoring/diagnosis ran; run_checks correctly refused because required documents were
  neither present nor recorded missing → added the Required-documents checklist and "Done → CP1" now refuses gaps.
- Not verified: a real extraction call with a key (no key available to me).

## Rollback of app mode; background company brief (2026-12-05)
- Removed: `scripts/serve.py`, `scripts/ai_extract.py`, `scripts/ai_explain.py`, app parts of `templates/home.html.j2` and
  `scripts/build_home.py`, `propose_downloads.skip`, the `digifit-app` launch entry, tests/test_app.py. Kept:
  `scripts/llm_client.py` (with free-model fallbacks), `select_options.save_explanation()` (pure refactor, same checks).
- Added: `scripts/company_brief.py`, `config/llm.yaml` (brief only), "While you wait" tab on run cards, tests/test_brief.py
  (8 tests: client JSON/key/host/429/fallbacks/no-key; brief from sources cites pages and leaves status + cards untouched;
  general-knowledge mode; failure is recorded, no exception; no pipeline script reads the brief).
- Full suite: **129 passed**. Evals: 5 pass, 1 pending, 1 fail = Eval 7 on RUN-swiggy (SRC-007 BRSR has no source URL;
  a data issue for the consultant, not code). Recorded www.swiggy.com as the run's official domain via `--add-domain`.
- Brief fix: free models returned empty/cut-off text in JSON mode, and reasoning tokens used up the 1500-token budget.
  The brief now asks for markdown "## Title" sections (JSON still accepted), `max_output_tokens` 4000, and a reply with
  fewer than 3 sections is recorded as failed. Swiggy brief: written by nvidia/nemotron-3-ultra-550b-a55b:free from
  SRC-005 p6/p34/p36, 4 sections, shown in the "While you wait" tab (checked in the browser). Full suite: **131 passed**.
