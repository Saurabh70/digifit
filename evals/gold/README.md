# Gold data for the evals

These files must be filled in by **two group members working independently**. The build does not
fill them in: typed-in "human" codes would be fake gold. Until they are coded, Evals 2 and 3 (member
part) and the manual-pack part of Eval 7 report **PENDING** instead of a number.

| File | Used by | What to fill |
|---|---|---|
| `tags_gold.csv` | Eval 2 | `member_a_tag`, `member_b_tag` (FACT / COMPANY_CLAIM / THIRD_PARTY_CLAIM / INFERENCE) for each card. Ships with a 10-card sample; extend it to ~50 cards from live runs (add rows with run_id + card_id). |
| `scores_gold.csv` | Eval 3 | `member_a_score`, `member_b_score` (0/1/2 or INSUFFICIENT), each scored from the same accepted cards. |
| `source_pack_manual_<run_id>.json` | Eval 7 | `{"run_id": "...", "doc_types": ["annual_report", ...], "made_by": "name", "date": "..."}`, a source pack built by hand for that company. See `source_pack_manual_TEMPLATE.json`. |
| `planted_fakes.json` | Eval 1 | 20 fake quotes against the synthetic PDFs (done; no human coding needed). |
| `course_case_expected.json` | Eval 4 | Optional: the expected diagnosis for the course case once the group has agreed it, in the same format as `fixtures/company_x_synthetic/expected_diagnosis.json`, plus `"run_id"`. |
