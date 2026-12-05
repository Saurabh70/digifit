---
id: OPTION-EXPLANATION
version: "1.0"
indicator: n/a
framework: Skill 9 — Diagnosis (explanations)
---

# Option explanation prompt

## Task
For one option that `select_options.py` already selected for one fired rule, write 2–3 plain-English sentences a consultant can read to a client.

## Use only
- The rule's inputs listed under that rule in `options.json` (`rule_inputs`).
- The accepted evidence cards listed under it (`accepted_cards`), quoted or cited by EV id.
- The option's benefit, risk and assumptions from `config/options_library.csv`.

## Do not
- Do not add facts, numbers or sources that are not in those inputs.
- Do not restate or change the verdict, severity or option choice; the scripts decided them.

## Output format (exact)
Run: `scripts/select_options.py --run <dir> --add-explanation --rule <R#> --option <OP-##> --text "<2-3 sentences, citing EV ids>"`
