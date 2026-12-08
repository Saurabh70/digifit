# Open questions — spec gaps and the defaults used

Each gap below has a default in `config/rules.yaml` (or the named script) so the pipeline runs. The group should confirm or change each one.

## From the build spec §9 (known gaps)

| # | Gap | Default used | Where |
|---|---|---|---|
| Q1 | Kotter stages 5 (empowerment) and 7 (consolidation) have no indicator | INSUFFICIENT always; phase and R4 averages leave them out | `rules.yaml → frameworks.kotter.stages` |
| Q2 | The IN-09..13 → structure-dimension mapping is not stated | centralisation = IN-10, formalisation = IN-11, hierarchy = IN-12, role flexibility = IN-13, digital proximity = IN-09 | `frameworks.structure.dimensions` |
| Q3 | "Contextual" ambidexterity has no indicator | IN-22 (digital KPIs in KMP pay) ≥ 1 stands in for incentives | `frameworks.ambidexterity.contextual_indicator` |
| Q4 | R6 and R7 thresholds are not numeric in the report | R6: posture ∈ {Prospector, Analyzer} AND (IN-15 = 2 OR IN-02 = 2) AND structure ∈ {mixed, mechanistic} AND IN-06 ≤ 1 AND IN-07 ≤ 1. R7: posture_sum ≥ 4 AND mean of scored (IN-06, 07, 08, 21, 22) < 1.0 | `rules.R6`, `rules.R7` |
| Q5 | Severity modifiers are not quantified | Base Medium; high-turbulence sector +1; size and ownership 0; capped at Medium when the weakest input confidence is Low | `rules.severity`, `context_modifiers.yaml` |
| Q6 | Overall verdict aggregation | Fit = none; Broad fit = only Low/Medium, ≤ 2; Partial misfit = 3+ or exactly one High; Misfit = 2+ High; Reactor → Strategy incoherence. Checked in that order: Misfit, Partial, Broad | `rules.overall_verdict` |
| Q7 | Tutor comment: merge Kotter and Lewin into one change construct | `merge_change: false`. Set it to `true` and Skills 7–8 also write one "Change readiness" result; rules unchanged | `rules.merge_change` |

## Found while building (new defaults)

| # | Gap | Default used | Where / why |
|---|---|---|---|
| Q8 | Which sectors are "high turbulence"? | banking, fintech, financial_services, telecom, it_services, media, retail, ecommerce = high; utilities, cement, metals, mining, oil_gas, power = low; rest medium. Retail is on the high list, which matters for Trent. | `context_modifiers.yaml` |
| Q9 | Plain fuzzy matching (partial_ratio ≥ 95) accepted 8 of 20 planted fakes (changed numbers, dropped negations, swapped words) | The fuzzy path also needs every number, every negation word and every word of 4+ letters in the quote to appear in the matched text. Exact matches are unaffected. | `rules.quote_match`, `quote_match.py`; see VERIFY.md Phase 3 |
| Q10 | When cards conflict, does confidence still count the losing cards? | Confidence is computed only on cards that agree with the anchor used, then lowered one step for the conflict (never below Low). Without this, contradicting evidence *raised* confidence, because a second source counted as "independent". | `common.score_indicator` |
| Q11 | Conflict inside the top tier (two Tier 1 cards disagree) | The lower anchor is used (conservative) and conflict = true | `common.score_indicator` |
| Q12 | Miles & Snow when IN-04 is INSUFFICIENT but IN-01 > 0 | The posture is still scored (IN-04 only matters for the Reactor test). If IN-01 = 0 and IN-04 is INSUFFICIENT, the Reactor test cannot be decided → INSUFFICIENT. This is narrower than "any input INSUFFICIENT → INSUFFICIENT". | `score_miles_snow.py` |
| Q13 | Thompson "actual" when some of IN-06/07/08 are missing | 3 if any scored one = 2 (missing ones cannot lower that); otherwise INSUFFICIENT if any is missing (the lower bound is printed). So a firm with no evidence for squads/integrators/KPIs gets R2 "not evaluable", not "fired". | `score_thompson.py` |
| Q14 | Ambidexterity when one input is missing | Three-valued logic: if the missing input could change the class, the result is INSUFFICIENT | `score_ambidexterity.py` |
| Q15 | Lewin: is a low-anchor card a force? (e.g. IN-25 "low attrition, high training" is not a restraint) | Spec rule followed: strength 1. Switch with `lewin.count_low_anchor_as_force: false`. Lewin is INSUFFICIENT if there is no accepted card for drivers or for any restraint. | `rules.frameworks.lewin` |
| Q16 | R4 needs averages over stages that include S7 (always INSUFFICIENT) | The averages leave out INSUFFICIENT stages; a group average is INSUFFICIENT only if all its stages are | `score_kotter.py` |
| Q17 | R6 has an OR inside it. Is it "not evaluable" if only one side of the OR is missing? | Yes. This follows the spec literally: any INSUFFICIENT input makes the rule not evaluable | `diagnose.py` |
| Q18 | `fits_when` needs more than posture/structure/ownership ("coordination misfit only") | Expressions may also use `sector` and `misfit_count`. OP-05 fits when `misfit_count == 1` | `rules.options.fits_when` |
| Q19 | Fewer than 2 options fit a rule | Every option for that rule is returned; the ones whose condition failed are marked "fit not confirmed" (R4, R5 and R7 have only one option in the library) | `select_options.py` |
| Q20 | Options library has no "assumptions" column, but the report promises them | An `assumptions` column was added, drafted by the AI assistant from the "fits when" text. Please review. | `config/options_library.csv` |
| Q21 | The governance report is usually a chapter of the annual report in India | Log the separate file if one exists; otherwise MISSING with a note giving the page range, and read governance indicators from the annual report (they are flagged `off_source`) | `source_checklist.md` |
| Q22 | Structure: report lists "horizontal connections" as a dimension; the build spec lists "digital proximity" (IN-09) | Build spec followed; see SPEC_DIFFS.md | `rules.frameworks.structure` |
| Q23 | Golden test "Structure §4.3" needs a posture to flag the furthest dimension | Analyzer (target 2) is used, as in the report example | `tests/test_golden.py` |
| Q24 | Eval gold data (tags, member scores, manual source packs) must come from two group members | Templates are shipped with the member columns left blank. Evals 2 and 3 (member part) and the manual-pack part of Eval 7 say PENDING until those columns are filled. | `evals/gold/README.md` |
| Q25 | Found in the Trent run: for a *restraint* indicator (IN-24..IN-26), "lower anchor wins" inside the top tier (Q11) is not conservative. It hid a 59.28% attrition FACT (EV-023) behind a training claim (EV-025), so IN-25 scored 0. | Unchanged for now (Q11 applies to every indicator). Proposed: for restraint indicators use the higher anchor, or let a FACT card beat a COMPANY_CLAIM card in the same tier. The group should decide. | `common.score_indicator`; VERIFY.md Phase 7 |
| Q26 | find_pages.py: the spec says "rank pages by keyword hits" but not how to count them | Pages are ranked by the number of **different** keywords hit, then total hits, then page number, so a page that repeats one word ("digital" ×20) does not outrank a page that hits several distinct terms. On the Trent report both rules give the same misses (VERIFY.md, follow-up change 1). | `scripts/find_pages.py`, `config/indicator_keywords.yaml` |
| Q27 | top_n = 12 is small for a 261-page integrated annual report | Kept at 12 as specified. Held-out check: only **20 of 26** pages behind Trent's accepted cards rank in the top 12. The six misses include EV-023, the BRSR attrition table (rank 13), which is the largest Lewin restraint. Options for the group: scale top_n with document length (e.g. max(12, 5% of pages)), set it per doc type, or keep 12 and rely on `log_extra_pages.py`. Not tuned to Trent. | `indicator_keywords.yaml → settings.top_n` |
| Q28 | Zero keyword hits now records not_found automatically, so evidence phrased in other words is never read | Spec followed. In the robustness packs this dropped two hand-written cards: B01 (deck, IN-01, "AI-first, platform-led bank where digital…") and N02 (news, IN-05, "the digital lending team works only with the technology team"). Eval 5 still passes (buzzword: 7 rules not evaluable, was 6). Missing ≠ absent still holds: these pairs become INSUFFICIENT, never 0. | `find_pages.py`; `evals/_pack_runs/*/fixture_skipped.json` |
| Q29 | Table cells checked only by proximity (no parsable table) cannot tell neighbouring rows apart | Spec rule kept (value within 400 characters of the row label). In a small table every row is within 400 characters, so the right value with a neighbouring row label passes by proximity. The table parser catches this (test `test_right_value_wrong_row_label_rejected`), proximity alone does not (pinned in `test_proximity_fallback_and_its_limit`). Option: tighten to "value after the row label and before the next row label". The dashboard shows `verified_by`, so CP2 can see which check was used. | `quote_match.match_cell` |
| Q30 | Two-level table headers (e.g. "Total" under FY 2025-26 and FY 2024-25) | If the column label matches more than one column equally, the parser does not guess a column; it falls back to proximity, which cannot tell the years apart (`test_ambiguous_column_header_falls_back_to_proximity`). Found on Trent's real BRSR page, where "Total" happened to be unique. Option: allow "FY 2025-26 / Total" column paths. | `quote_match._table_parser` |
| Q31 | Job postings tier. Report Appendix C puts job postings at Tier 2; the follow-up build says the job postings pack is tier 3 | Follow-up spec used: `job_postings: 3`. This makes IN-13 from postings lose a tier conflict against annual-report cards. | `rules.yaml → doc_types` |
| Q32 | IN-13 from the job sample: the follow-up gives n ≥ 15 but no share thresholds for "Common / Some / Rare" | DEFAULT: share of postings with a product/agile title ≥ 30% → high, ≥ 10% → mid, else low. Confidence fixed at Low (one Tier 3 source, no FACT on the §6.3 ladder). The role-title list (14 titles) is also a default; titles are matched on the posting title only. When an approved pack exists, IN-13 is scored from it, not from cards. Sample scoring has no per-card CP2 step: CP1 approval of the pack is the human check, and trace_check verifies every matched title is still on its page. | `rules.frameworks.structure.in13_job_sample`, `common.job_sample_score` |
| Q33 | fetch_source.py: the spec lists 401/403/429/timeout as "do not retry" | 404 is added to the no-retry list (a retry cannot fix a missing file). Other errors (5xx, connection reset) get the one retry. | `rules.yaml → fetch.no_retry_status` |
| Q34 | import_jobs.py: which postings belong to "the company"? | A row is kept if the first significant word of the run's company name (or of an `--also-company` brand such as Zudio/Westside) is a word in the posting's company field; other rows are excluded and listed, never silently dropped. Group should confirm brands count. | `scripts/import_jobs.py` |
| Q35 | Text quality guard: exact edges of the rule | A page is flagged only if it has < 50 characters of text **and** at least one image (a blank page with no image is not flagged; text/HTML sources are never flagged). "More than 20%" is strict: exactly 20% is not low. The warning is a CP1 flag only; nothing is blocked and no OCR is run. | `rules.text_quality`, `extract_pages.text_quality` |
| Q36 | The guard cannot tell a scanned page from a designed photo page | On Trent's real annual report, 47 of 261 pages (18%) are image-only, almost all photo and design spreads (e.g. p20 text is only "Urban Fresh"), so the source sits just under the 20% line. A glossy report with a few more photo pages would get the "scanned/image PDF" warning without being scanned. Option: also require that the image covers most of the page, or that the text layer is empty across consecutive pages. Not tuned to Trent. | `extract_pages.py` |
| Q37 | Number normalisation scope | Matching (not stored page text) removes a comma between digits only when 2–3 digits follow, so 1,23,456 = 123,456 = 123456 while "phases 2,3" stays. ₹ / Rs. / INR → rs; crore/crores/cr./Cr → crore; lakh/lakhs/lac/lacs → lakh. Crore is **not** converted to lakh or million (a quote must use the page's unit). Stored page text is only cleaned losslessly (ligatures, soft hyphens); existing runs were not re-extracted, and all 134 existing cards re-verify with the same result. | `quote_match.normalise`, `quote_match.clean_text` |
| Q38 | Found in the Eternal run: a PDF can have text but no numbers. The BRSR filed on NSE (RUN-eternal-20261205-1 SRC-002, 77 pages) extracts its tables as labels with every figure missing, so table-cell evidence is impossible from it. | Not caught by the change-4 guard, which only flags pages with < 50 characters and an image. Worked around by reading the identical BRSR inside the annual report (pages logged with `log_extra_pages.py`, cards flagged off-source). Option: also flag a BRSR/financial source whose table pages contain almost no digits. | `extract_pages.py`; run SRC-002 |
| Q39 | Found in the Eternal run: a quote copied across a line-break hyphen ("in-" ⏎ "house") is rejected, because `normalise` joins the page's broken word ("inhouse") but not the quote's "in- house". | Left as is (EV-008 stays rejected; not re-added). The fix belongs in how quotes are copied (keep the page's line breaks, or copy the joined form), not in loosening the match. | `quote_match.normalise` |
| Q40 | The indicator set assumes an incumbent going digital. For a digital-native company (Eternal), "digital revenue", "digital unit" and "digital budget" mean the whole business, so IN-01, IN-14, IN-15 and IN-16 are read loosely (store targets, Blinkit subsidiary, technology share of QIP proceeds). | Scored as the rubric reads; the cards' "why" fields say how each was read, and the consultant accepted them at CP2. The group should decide whether digital-native firms need a different reading of these indicators. | `config/indicator_library.csv` |

## Background brief (2026-12-05; replaces the withdrawn "app mode" entries)
- App mode (local web app + free-model extraction) was built and then rolled back at the user's request: the free
  models were too slow under rate limits (one Trent test call waited ~4 min and failed; a retry with fallbacks managed
  19 cards, 17 verified, before it was stopped). Extraction, explanations and approvals are the AI assistant/chat-only again.
- **Q-brief-1 Network rule exception.** `llm_client.py` may call https://openrouter.ai only, and only for
  `company_brief.py` (guarded in tests/test_guards.py). Default taken: allow. Confirm.
- **Q-brief-2 Brief content.** Free-model text about the company is shown to the consultant but is not evidence and is not
  checked by quote_match. Default: label it on the page, cite pages when written from the run's documents, never let a
  pipeline script read it (tests/test_brief.py). Confirm whether it should also appear in the final dashboard (now: no).

## Confidence is Low on every run (2026-12-05)
Posture and readiness confidence are Low on all four runs (Company X synthetic, Trent, Eternal, Swiggy), including the
synthetic run with 15 FACT cards, so the cause is mostly the rule, not the extraction. Prompts moved to v1.1 (take up to
3 distinct cards per pair and look for corroboration in other document types). The rule questions below are open;
`scripts/common.py` is unchanged.
- **Q-conf-1 Framework confidence = weakest indicator.** `framework_conf` takes the minimum over the indicators it used, so
  one single-card indicator caps the whole framework at Low. Claimed indicators (IN-01..IN-04) are company claims by
  nature: they reach Medium only with 2+ agreeing claims and can never reach High (High needs a FACT). Swiggy: IN-04
  Medium, IN-01..IN-03 Low → posture Low. Options: (a) keep weakest-link (current DEFAULT); (b) the median or the
  majority of the indicators used; (c) a separate ladder for claimed indicators (e.g. 2+ agreeing claims from 2 document
  types = High). Decide.
- **Q-conf-2 Set-level anchors read as conflicts.** IN-03 "Mixed", IN-20 "Every call / Some" and IN-23 "Several,
  specific" describe a pattern across quotes, but cards are anchored one quote at a time. A company that really frames
  digital both ways gets high and low cards, which `score_indicator` treats as a conflict: it uses the lower anchor of
  the top tier, lowers confidence one step and fires R8. Swiggy: IN-03 (6 cards) and IN-23 (2 cards). DEFAULT kept:
  conflict rule. Option: score these three indicators from the mix of card anchors (e.g. IN-03 both high and low cards
  → mid, not a conflict; IN-23 count of distinct forces across cards) in a script. Decide.
- Related: Q39 (a line-break hyphen rejects a correct quote) cost Swiggy its only IN-22 card (EV-021, "performance-
  linked"), which left ambidexterity INSUFFICIENT.

## More sources: discovery and news (2026-12-05)
- **Q-src-1 Discovery reads listing pages without per-URL approval.** `fetch_source.py --discover` reads one page on an
  official host (run domain, extra_domains, NSE/BSE) to list document links. It downloads no document; each document
  still needs the user's approval in chat. DEFAULT: allow on official hosts only. Confirm.
- **Q-src-2 Credible-publisher list.** `rules.yaml source_validity.credible_domains_tier_3` (38 publishers: wire services,
  business papers, regulators, consultancies, business schools). Other Tier 3 web sources need a stated reason, checked
  by Eval 7. DEFAULT list taken; edit as needed.
- **Q-src-3 News as a secondary source.** News added to main_sources of IN-02, IN-04, IN-14, IN-23 and IN-26 (IN-24
  already had it); press releases to IN-02 and IN-14; the leadership page to IN-04. News stays Tier 3, so it never wins
  a conflict over a filing. Prompts moved to v1.2. Confirm.
