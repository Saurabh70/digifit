"""Turn a CSV of job postings in runs/<id>/inbox/ into ONE source: a "job postings pack"
(doc_type job_postings, tier from the doc-type map = 3), one page per posting, so quote_match works on it.

    python scripts/import_jobs.py <run_id> --csv runs/<id>/inbox/jobs.csv --confirmed-by "<name>" \
        [--also-company Westside --also-company Zudio]

CSV columns (header required): title, company, date (YYYY-MM-DD), url, description.
Rows are excluded (and listed) if title or description is empty, or if the company is not the run's
company (or an --also-company name, e.g. a brand). Each page reads:

    Job posting 3 of 20
    Title: Product Manager - Omnichannel
    Company: ...  Date: ...  URL: ...
    <description>

The postings list (page, title, company, date, url) is stored on the source in sources.json; IN-13 is
scored from it by script (common.job_sample_score), needing a sample of at least 15.
"""
import argparse
import csv
import datetime
import pathlib
import re

import common as C
import extract_pages
import log_source

REQUIRED = ["title", "company", "date", "url", "description"]


def _norm(s: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", (s or "").lower()).split())


def _company_ok(company: str, run_company: str, also: list[str]) -> bool:
    stop = {"limited", "ltd", "the", "pvt", "private", "india", "co", "company", "inc", "plc", "synthetic"}
    c = _norm(company)
    names = [run_company] + also
    for n in names:
        key = [w for w in _norm(n).split() if w not in stop]
        if key and all(w in c.split() for w in key[:1]):    # first significant word, e.g. 'trent'
            return True
    return False


def fy_of(d: datetime.date) -> str:
    y = d.year if d.month >= 4 else d.year - 1
    return f"FY{y}-{str(y + 1)[-2:]}"


def build_pack(rows: list[dict], run_company: str, also: list[str]):
    kept, excluded = [], []
    for i, r in enumerate(rows, 1):
        r = {k: (r.get(k) or "").strip() for k in REQUIRED}
        if not r["title"] or not r["description"]:
            excluded.append({"row": i, "title": r["title"], "reason": "empty title or description"})
            continue
        if not _company_ok(r["company"], run_company, also):
            excluded.append({"row": i, "title": r["title"], "reason": f"company '{r['company']}' is not {run_company}"})
            continue
        try:
            r["_date"] = datetime.date.fromisoformat(r["date"])
        except ValueError:
            r["_date"] = None
        kept.append(r)
    n = len(kept)
    pages, postings = [], []
    for i, r in enumerate(kept, 1):
        pages.append(f"Job posting {i} of {n}\nTitle: {r['title']}\nCompany: {r['company']}\n"
                     f"Date: {r['date'] or 'unknown'}\nURL: {r['url'] or 'unknown'}\n\n{r['description']}\n")
        postings.append({"page": i, "title": r["title"], "company": r["company"], "date": r["date"], "url": r["url"]})
    return "\f".join(pages), postings, excluded, [r["_date"] for r in kept if r["_date"]]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_id")
    ap.add_argument("--csv", required=True)
    ap.add_argument("--confirmed-by", required=True)
    ap.add_argument("--also-company", action="append", default=[])
    a = ap.parse_args()
    run = C.Run(a.run_id)
    C.require_status(run, ["CREATED", "SOURCING"], "import_jobs.py")
    src = pathlib.Path(a.csv)
    if not src.exists():
        raise SystemExit(f"File not found: {src}")
    rows = list(csv.DictReader(open(src, newline="", encoding="utf-8-sig")))
    missing = [c for c in REQUIRED if c not in (rows[0].keys() if rows else [])]
    if missing:
        raise SystemExit(f"REFUSED: CSV must have columns {REQUIRED}; missing {missing}")
    text, postings, excluded, dates = build_pack(rows, run.meta["company"], a.also_company)
    if not postings:
        raise SystemExit("REFUSED: no usable postings in the CSV")
    inbox = run.dir / "inbox"
    inbox.mkdir(exist_ok=True)
    pack = inbox / "job_postings_pack.txt"
    pack.write_text(text)
    fy = fy_of(max(dates)) if dates else ""
    span = f"{min(dates)} to {max(dates)}" if dates else "dates unknown"
    rec = log_source.log(run, pack, f"Job postings pack ({len(postings)} postings, {span})", "job_postings", fy,
                         "", None, f"built by import_jobs.py from {src.name}; confirmed by {a.confirmed_by}; "
                         f"{len(excluded)} row(s) excluded")
    pack.unlink()
    csv_copy = run.dir / "sources" / f"{rec['id']}.postings.csv"
    csv_copy.write_bytes(src.read_bytes())
    if src.resolve().parent == inbox.resolve():
        src.unlink()
    srcs = run.sources()
    for s in srcs:
        if s["id"] == rec["id"]:
            s.update(origin="manual_inbox", postings=postings, excluded_rows=excluded, postings_csv=f"sources/{csv_copy.name}")
    run.save("sources.json", srcs)
    pages = extract_pages.extract(run, rec["id"])
    C.audit(run, a.confirmed_by, "IMPORT_JOBS", rec["id"], None, src.name, f"{len(postings)} postings, {len(excluded)} excluded")
    print(f"IMPORTED {src.name} → {rec['id']} job postings pack: {len(postings)} postings = {len(pages)} pages "
          f"(tier {rec['tier']}, {fy or 'FY unknown'})")
    for e in excluded:
        print(f"  excluded row {e['row']} '{e['title']}': {e['reason']}")


if __name__ == "__main__":
    main()
