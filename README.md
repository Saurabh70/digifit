# DigiFit — AI-assisted organisation-design diagnostic (no-backend prototype)

DigiFit asks one question about an Indian listed company: **can its organisation design deliver the digital strategy it has committed to, and where does it fall short?** The full design is the group report in `spec/SecB_Group10.docx`.

**Architecture in one line:** The AI assistant is the master agent. There is no server, no database, no API key and no build step. The project is a folder of AI assistant skills, plain Python scripts and JSON files. The AI assistant finds sources, extracts verbatim quotes and writes option explanations. **Every score, posture, rule firing, severity, verdict and option selection comes from a Python script.** Two human checkpoints (CP1 sources, CP2 evidence cards) are the only way forward.

## Quick start

```bash
./setup.sh                                                        # .venv with Python 3.11
.venv/bin/python -m pytest -q                                     # all tests incl. golden tests
.venv/bin/python fixtures/company_x_synthetic/make_fixture_run.py # full synthetic run, no AI
.venv/bin/python evals/run_all_evals.py                           # 7 evals → evals/results_latest.json
.venv/bin/python scripts/build_one_pager.py                       # docs/ONE_PAGER.md
.venv/bin/python scripts/build_showcase.py                        # showcase.html ("Under the hood")
.venv/bin/python scripts/build_dashboard.py --run runs/RUN-companyx-synthetic
open runs/RUN-companyx-synthetic/dashboard.html                   # double-click works too
```

A live run: in the assistant chat, say **"run DigiFit on Trent Limited"**. The AI assistant follows `.claude/skills/digifit-run/SKILL.md` and stops at CP1 and CP2 for you.

## What needs the internet

- `dashboard.html` and `showcase.html` open from disk and work offline. Only the **Mermaid diagrams** (and syntax colouring in the showcase) load from `cdn.jsdelivr.net`. Offline, the page says so and shows the diagram source; every count is also in a table.
- `scripts/fetch_source.py` downloads one URL the user approved. With `--discover <page>` it reads one official listing page and lists the document links on it (`discovered_links.json`); news and other web pages are turned into clean text by `scripts/webtext.py`, and `propose_downloads.py` refuses news from a site that is not on the credible-publisher list unless a reason is given. No other script touches the network (`tests/test_guards.py` enforces this). No script imports an AI vendor SDK.

## The run folder (`runs/<run_id>/` — the "database")

| File | Written by | Contents |
|---|---|---|
| run.json | new_run.py, then every step | company, context modifiers, status (state machine), history |
| sources/SRC-00x.pdf, sources.json | log_source.py | tier, FY, URL, sha256, page count, CP1 decision; MISSING records |
| pages/SRC-00x.json | extract_pages.py | page text, 1-based page numbers |
| cards.json | add_card.py, apply_review.py | evidence cards (quote, page, indicator, anchor, tag, quote-check result, CP2 decision), not_found list |
| cp1_review.csv, cp2_review.csv | apply_review.py --make-cp1/--make-cp2 | review sheets |
| indicator_scores.json, framework_results.json | score_*.py | scores, confidence, conflicts, the calculation written out |
| diagnosis.json, options.json | diagnose.py, select_options.py | rule firings, severity working, verdict; options and AI-written explanations |
| trace.json, checks.json | trace_check.py, run_checks.py | verdict → page chains; flow invariants |
| ai_log.jsonl, audit.jsonl | add_card.py / select_options.py; apply_review.py | AI Use Log (report §7.2); every checkpoint decision |
| dashboard.html | build_dashboard.py | the output |

State machine: `CREATED → SOURCING → CP1_PENDING → EXTRACTING → CP2_PENDING → SCORING → DIAGNOSING → REPORT_READY` (+ FAILED). Each script checks the status and refuses when it is wrong.

## Honest limits

- **Eval 2 (tagging) is not perfectly reproducible.** Tags are proposed by the AI assistant in a chat session, so the same document can get slightly different tags on another run. That is exactly why every card passes the human CP2. The gold tags must be coded by two group members (`evals/gold/README.md`); until then Eval 2 reports PENDING.
- "Company X" is **synthetic**: every page that shows it carries a "SYNTHETIC — illustration only" banner.
- Spec gaps and the defaults chosen are listed in `docs/OPEN_QUESTIONS.md`; deviations from the report in `docs/SPEC_DIFFS.md`; proof for each build phase in `docs/VERIFY.md`.

## Background brief (free OpenRouter model, reading material only)

While a run is in progress, the start page shows a **While you wait** tab on its card: a short, plain-English brief
about the company and its digital transformation, written by a free OpenRouter model.
```
.venv/bin/python scripts/company_brief.py <run_id>                 # at the start: from the model's general knowledge
.venv/bin/python scripts/company_brief.py <run_id> --from-sources  # after sourcing: from the run's own documents (cites pages)
```
Key: `OPENROUTER_API_KEY=sk-or-…` in `.env` (mode 600). Model: `config/llm.yaml` (`auto-free` + two fallbacks).
The brief is **not evidence**: no pipeline script reads `company_brief.json` (tests/test_brief.py), it never changes the
run's status, and a failure (rate limit, no key) only means the tab says it could not be written. Evidence extraction,
option explanations and all approvals stay with the AI assistant in the chat.
