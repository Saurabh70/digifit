# Source pack checklist (Appendix C)

| Priority | Source | doc_type | Count | Tier |
|---|---|---|---|---|
| Required | Latest annual report | annual_report | 1 | 1 |
| Required | Corporate governance report | governance_report | 1 | 1 |
| Required | BRSR | brsr | 1 | 1 |
| Required | Last four earnings call transcripts | earnings_call | 4 | 2 |
| Required | Latest investor presentation | investor_deck | 1 | 2 |
| Recommended | 20–30 recent job postings (CSV → `import_jobs.py`, one page per posting; IN-13 needs ≥ 15) | job_postings | 1 pack | 3 |
| Recommended | Leadership / top management page (official site) | leadership_page | 1 | 2 |
| Recommended | Press releases on digital launches or a digital unit | press_release | 1–3 | 2 |
| Recommended | 3–6 news articles from credible publishers (restructuring, leadership, digital, technology, workforce) | news | 3–6 | 3 |
| Optional, low confidence | Employee review summary | employee_reviews | 1 | 4 (always) |

## Search order
1. Official: NSE (nseindia.com) and BSE (bseindia.com) corporate filings; the company's investor-relations pages.
   Run `fetch_source.py --discover <listing page>` on each IR / governance / management listing page to find every document link.
2. News from credible publishers (`credible_domains_tier_3`) on restructuring, leadership changes, digital and technology, workforce (no paywalled articles; other sites need `--credible-reason`).
3. Job postings (careers page first, then public job boards); save a dated text file with 20–30 postings.

## Rules
- Use the official copy of each document; note FY, URL and retrieval date.
- No paywalled or confidential sources.
- In India the corporate governance report is usually a chapter of the annual report. If so, log the same PDF a second time as `governance_report` only if it is a separate file; otherwise record it as MISSING with the note "inside annual report pages x–y" and map governance indicators to the annual report.
- Missing required source → `log_source.py --missing <doc_type>`.
