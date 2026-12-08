---
name: skill-2-evidence-mapping
description: DigiFit Skill 2. Extracts verbatim quotes from CP1-approved sources into evidence cards (one quote per card) using one prompt per indicator, then prepares the CP2 review sheet.
---

# Skill 2 — Evidence mapping

## Purpose
Turn approved sources into evidence cards: an exact quote, the page it is on, the indicator it informs, a proposed anchor and an evidence tag. Each card is checked against the page text by `quote_match.py`.

## Inputs
- `runs/<id>/sources.json` (only `cp1 = approved`)
- `runs/<id>/pages/SRC-00x.json`
- `prompts/IN-01.md … IN-26.md` (one extraction prompt per indicator), `tag_guide.md`
- Context fields to read: company, sector, ownership from `run.json`; `main_sources` from `config/indicator_library.csv`.

## Outputs (file + schema)
`runs/<id>/cards.json`:
```
{"cards": [{"id": "EV-001", "source_id": "SRC-001", "page_no": 12, "quote": "…", "indicator_id": "IN-01",
            "proposed_anchor": "high|mid|low", "tag": "FACT|COMPANY_CLAIM|THIRD_PARTY_CLAIM|INFERENCE",
            "why": "…", "match_score": 100.0, "match_status": "exact|fuzzy|page_corrected|rejected",
            "page_corrected_from": null, "verified": true, "cp2": "pending|accepted|rejected|retagged",
            "cp2_note": "", "final_tag": null, "final_anchor": null, "ai_log_id": "AI-0001"}],
 "not_found": [{"source_id": "SRC-001", "indicator_id": "IN-22", "ai_log_id": "AI-0009"}]}
```
Plus `runs/<id>/ai_log.jsonl` (one line per extraction) and `cp2_review.csv`.

**Table cells.** When the evidence is a number in a table (BRSR turnover, training coverage, remuneration tables),
do not paste the flattened table text as a quote. Write a table_cell card instead:
```
{"evidence_kind": "table_cell", "source_id": "SRC-001", "page_no": 142, "indicator_id": "IN-25",
 "table_label": "Turnover rate for permanent employees and workers", "row_label": "Permanent Employees",
 "column_label": "Total", "value": "59.28", "proposed_anchor": "high", "tag": "FACT", "why": "…"}
```
Copy `value` exactly as printed (with % if printed). `quote_match.py` checks the actual cell with pymupdf's table
parser (`verified_by: table_parser`), or, if no table is found, checks that the value sits within 400 characters
of the row label (`verified_by: proximity`). Use a column label that is unique in the header. If it is not unique
(e.g. "Total" under two years), the parser cannot pick the cell and only proximity is used.

## Indicator IDs owned
None (extracts for all 26; scoring belongs to Skills 3–8).

## Rubric anchors
See each `prompts/IN-xx.md`.

## Script to call
0. **Page targeting (MUST, before reading anything for an indicator):**
   `scripts/find_pages.py <run_id> <source_id> <indicator_id>` ranks the source's pages by the keywords in
   `config/indicator_keywords.yaml` and returns the top N (default 12) with hit counts and a 200-character snippet.
   - Read ONLY the pages it returns. They are recorded as read in `run.json → page_targeting / pages_read`.
   - Zero hits → the script records `not_found` for that pair itself. Do not read the source for that indicator.
   - To read any other page, first say in chat which page(s) and why, then run
     `scripts/log_extra_pages.py --run <dir> --source SRC-00x --indicator IN-xx --pages 140,141 --reason "<why>"`
     (logged as `extra_pages` in `ai_log.jsonl`).
   - `add_card.py` refuses a card whose page was neither returned by `find_pages.py` nor logged as an extra page.
   - After each source, report "pages read: X of Y total" (from `find_pages.py` output) in chat.
1. For each approved source × indicator whose `main_sources` contains the source's doc type, follow `prompts/IN-xx.md` on the targeted pages.
   Do not stop at one card: take up to 3 distinct passages per pair and look for the same point in other
   document types (prompts v1.1, "Corroboration"). Confidence (`common.confidence`) needs agreeing cards or a FACT;
   a single company-claim card always scores Low.
2. Write the cards to a JSON list and run `scripts/add_card.py --run <dir> --batch <file.json> --log`. Each item is either a card or `{"not_found": true, "source_id": …, "indicator_id": …}`.
3. `add_card.py` calls `quote_match.py` at once. Rejected cards stay in `cards.json` with `verified: false`.
4. `scripts/apply_review.py --run <dir> --make-cp2`, then STOP for CP2.

## Confidence rule
You propose the tag; the consultant confirms it at CP2; `common.py` turns accepted tags into confidence. An INFERENCE card is never scored on its own.

## Failure behaviour
- NOT FOUND rule: if nothing relevant is on the pages, record `not_found` — never invent or paraphrase a quote.
- Quote rejected by `quote_match.py` → leave it rejected. Do not re-add an edited version (`add_card.py` refuses near-duplicates of rejected quotes).
- Quotes must be copied character-for-character from the page text (the script normalises whitespace, curly quotes, hyphenation, ligatures such as "ﬁ", soft hyphens, ₹ / Rs. / INR, digit grouping 1,23,456 = 123,456, and crore/cr., lakh/lakhs on both the quote and the page; the digits themselves must still match).

## Test cases
`tests/test_quote_match.py`, `evals/eval_1_quote_fidelity.py`, `evals/eval_2_tagging.py`.
