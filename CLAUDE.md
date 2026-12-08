# DigiFit — instructions for Claude Code

When the user says **run DigiFit on <company>**, load `.claude/skills/digifit-run/SKILL.md` and follow it exactly. Never compute scores yourself. Stop at CP1 and CP2 and wait for the user.

## Ground rules (from the build spec)

- You read and extract; scripts decide. You may only (a) find and download candidate sources, (b) extract verbatim quotes and propose an anchor plus an evidence tag, (c) write plain-English explanations of options the scripts already selected. Every score, posture, rule firing, severity, verdict and option selection comes from a script in `scripts/`.
- Never type a score or verdict into a run file. Never edit a quote to make it pass `quote_match.py`; never re-add an edited version of a rejected quote.
- Missing is not absent: no evidence means INSUFFICIENT, never 0.
- Every extraction or explanation you write is logged in `runs/<run_id>/ai_log.jsonl` (the scripts do this when you use `add_card.py` and `select_options.py --add-explanation`).
- Spec gaps: use the default in `config/rules.yaml` and log the gap in `docs/OPEN_QUESTIONS.md`.

## Environment

- Python: always `.venv/bin/python` (Python 3.11). Create it with `./setup.sh`.
- Tests: `.venv/bin/python -m pytest -q`
- Evals: `.venv/bin/python evals/run_all_evals.py`
- Synthetic end-to-end run (no AI): `.venv/bin/python fixtures/company_x_synthetic/make_fixture_run.py`
- Showcase: `.venv/bin/python scripts/build_showcase.py` → `showcase.html`
- Only `scripts/fetch_source.py` may touch the network, and only for a URL the user approved. Its `--discover <listing page>` mode may read one official listing page (run domain, extra_domains, NSE/BSE) without per-URL approval, to list document links; it downloads nothing. One exception: `scripts/llm_client.py` → openrouter.ai, used only by `scripts/company_brief.py` for the start page's background brief (not evidence).
