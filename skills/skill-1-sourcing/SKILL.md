---
name: skill-1-sourcing
description: DigiFit Skill 1. Finds and logs the public source pack for one company (official filings first), records missing sources, and prepares the CP1 review sheet.
---

# Skill 1 — Sourcing

## Purpose
Build the source pack for one company from legal, public, non-paywalled documents, and log each one with a tier, fiscal year, URL, retrieval date and sha256.

## Inputs
- `runs/<id>/run.json` (company, domain, status CREATED or SOURCING)
- `source_checklist.md` (Appendix C) and `config/rules.yaml → required_sources, doc_types`

## Outputs (file + schema)
- `runs/<id>/sources/SRC-00x.<pdf|txt>` — raw files
- `runs/<id>/sources.json` — list of `{id, title, doc_type, tier, fiscal_year, url, retrieved_at, sha256, page_count, file, status: PRESENT|MISSING, cp1: pending|approved|rejected, cp1_note, note}`
- `runs/<id>/pages/SRC-00x.json` — `{"1": "page text", "2": …}` (1-based PDF page index)
- `runs/<id>/cp1_review.csv` — `source_id,title,doc_type,tier,fiscal_year,pages,url,decision,note`

## Indicator IDs owned
None.

## Rubric anchors
Not applicable. Tier comes from the doc-type map in `config/rules.yaml` (1 regulatory filings, 2 company communications, 3 third-party, 4 employee reviews).

## Script to call
1. Search order: (1) NSE/BSE filings and the company's investor-relations site, (2) news, (3) job postings.
   **Discovery (more official documents).** For each official listing page (annual reports, analyst presentations,
   earnings-call webcasts, corporate governance, board/top management) run
   `scripts/fetch_source.py --run <dir> --discover <listing page URL>`. It reads that one page (official hosts only:
   the run's domain, extra_domains, NSE/BSE), lists the document links it can classify (doc type + guessed FY,
   Hindi/audio/forms dropped) and saves them to `runs/<id>/discovered_links.json`. It downloads nothing. Propose the
   useful ones with `propose_downloads.py`.
   **News and other credible web sources (Tier 3).** Search for 3–6 recent articles on restructuring, leadership
   changes, the digital unit / apps, technology programmes and workforce (VRS, hiring, attrition). Prefer publishers in
   `config/rules.yaml → source_validity.credible_domains_tier_3` (Reuters, Economic Times, Mint, Business Standard,
   Hindu BusinessLine, Moneycontrol, RBI, PIB, SEBI, consultancies, IIMs …). Another site needs
   `propose_downloads.py … --credible-reason "<why reliable>"`; otherwise it is refused. No paywalled articles.
   Approved HTML articles are saved and turned into clean text (menus, ads and footers removed, publication date kept)
   by `webtext.py` when imported. News is Tier 3 (THIRD_PARTY_CLAIM unless it reports a dated fact) and counts for
   IN-02, IN-04, IN-14, IN-23, IN-24 and IN-26.
   After import, check the text of every web source (`pages/SRC-0xx.json`). If it is mostly menus or nearly empty, fetch the
   same approved URL again and run `scripts/refresh_web_source.py --run <dir> SRC-0xx --file <inbox html> --url <url>`
   (before CP1 only; audited).
2. `scripts/fetch_source.py --run <dir> --url <url> --approved [--name file.pdf]` — the only script allowed to use the network,
   only for a URL the user approved. It saves into `runs/<id>/inbox/`. On 401/403/404/429/timeout it does NOT retry:
   it adds the URL to `runs/<id>/manual_download_needed.csv`, prints `MANUAL DOWNLOAD NEEDED` and exits 3. Move on
   to the next URL; never loop or try another way to get the same file.
3. **Manual download list (MUST, at the end of sourcing).** If `manual_download_needed.csv` has rows, show them in chat:
   "Please download these and put them in `runs/<id>/inbox/`" with url and suggested file name. Then STOP and wait for
   the user to say the files are there. The user may also drop files they found themselves.
4. Import everything in the inbox:
   - `scripts/import_sources.py <run_id> --make-manifest` → `inbox_manifest.csv`. Pre-fill title, doc_type, fiscal_year,
     url_if_known for each file and show the rows to the user. Only the user's confirmation sets `confirmed=yes`.
   - `scripts/import_sources.py <run_id> --manifest runs/<id>/inbox_manifest.csv --confirmed-by "<name>"` → each
     confirmed file becomes SRC-00x (sha256, tier, pages extracted) and leaves the inbox.
   - Job postings: saved job pages (PDF/HTML) go through the manifest with doc_type `job_postings`; a CSV with columns
     title, company, date, url, description goes through
     `scripts/import_jobs.py <run_id> --csv runs/<id>/inbox/jobs.csv --confirmed-by "<name>" [--also-company <brand>]`
     → one "job postings pack" source (tier 3), one page per posting. IN-13 is scored by script from this sample and
     needs at least 15 postings (fewer → INSUFFICIENT "sample too small (n=X)").
5. `scripts/log_source.py --run <dir> --missing <doc_type> --note "<searched where>"` for every required source still not found
   (including URLs on the manual list the user could not get).
6. `scripts/apply_review.py --run <dir> --make-cp1`, then STOP for CP1. Show auto-fetched vs manual (`origin`) in the table.

Logging fields: id, title, doc_type, tier, fiscal_year, url, retrieved_at, sha256, page_count.

## Confidence rule
Tier feeds the confidence ladder and conflict resolution later (higher tier wins a conflict). Tier 4 (employee reviews) is always low confidence and flagged.

## Failure behaviour
- Required source not found → record it as MISSING with what was searched. Never skip silently.
- Paywalled, confidential or login-only documents are not used.
- Text quality guard: `extract_pages.py` flags pages with < 50 characters of text that contain an image. If more than 20% of a
  source's pages are flagged, the source gets `low_text_quality: true`, and `apply_review.py --make-cp1` prints
  `WARNING SRC-00x: scanned/image PDF – evidence may be missed (…)` and fills `text_quality_warning` in `cp1_review.csv`.
  Show that warning in the CP1 table. Do not run OCR unless the user asks; suggest a text version of the document instead.

## Test cases
`tests/test_sources.py` (tier map, sha256, MISSING records), `evals/eval_7_source_validity.py`.
