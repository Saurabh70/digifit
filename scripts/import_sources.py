"""Import files the user dropped into runs/<id>/inbox/ (manual download path) as sources.

    # 1. list the inbox into a manifest the AI assistant pre-fills (doc_type, fiscal_year, url_if_known, title)
    python scripts/import_sources.py <run_id> --make-manifest
    # 2. the user checks the manifest, sets confirmed=yes on each row, then:
    python scripts/import_sources.py <run_id> --manifest runs/<id>/inbox_manifest.csv --confirmed-by "<name>"
    # or one file directly:
    python scripts/import_sources.py <run_id> --file report.pdf --doc-type annual_report --fy FY2025-26 \
        --url https://... --title "..." --confirmed-by "<name>"

For each confirmed row: the file is copied into sources/ as SRC-00x (log_source.py: sha256, tier from the
doc-type map, duplicate refusal, HTML → text), removed from the inbox, and its pages are extracted.
PDF, HTML/HTM and TXT are accepted. A CSV of job postings goes through import_jobs.py instead.
Run status must be CREATED or SOURCING (before CP1).
"""
import argparse
import csv
import pathlib
import re

import common as C
import extract_pages
import log_source

FIELDS = ["file", "title", "doc_type", "fiscal_year", "url_if_known", "confirmed", "note"]
EXT = {".pdf", ".html", ".htm", ".txt"}
FY_RX = re.compile(r"^FY\d{4}-\d{2}$")


def inbox(run: C.Run) -> pathlib.Path:
    p = run.dir / "inbox"
    p.mkdir(exist_ok=True)
    return p


def make_manifest(run: C.Run) -> pathlib.Path:
    files = sorted(p for p in inbox(run).iterdir() if p.is_file() and not p.name.startswith("."))
    mp = run.path("manual_download_needed.csv")       # written by fetch_source.py (not imported: no network here)
    manual = {r["suggested_name"]: r["url"] for r in csv.DictReader(open(mp))} if mp.exists() else {}
    out = run.path("inbox_manifest.csv")
    old = {r["file"]: r for r in csv.DictReader(open(out))} if out.exists() else {}
    rows = []
    for f in files:
        if f.suffix.lower() == ".csv":
            note = "CSV: use import_jobs.py for job postings"
        elif f.suffix.lower() not in EXT:
            note = f"unsupported type {f.suffix}"
        else:
            note = ""
        r = old.get(f.name) or {"file": f.name, "title": "", "doc_type": "", "fiscal_year": "",
                                "url_if_known": manual.get(f.name, ""), "confirmed": "", "note": note}
        rows.append(r)
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    return out


def validate(row: dict) -> list[str]:
    probs = []
    dt = C.rules()["doc_types"]
    if row.get("doc_type") not in dt:
        probs.append(f"doc_type '{row.get('doc_type')}' not in {sorted(dt)}")
    if not FY_RX.match(row.get("fiscal_year", "")):
        probs.append(f"fiscal_year '{row.get('fiscal_year')}' must look like FY2025-26")
    if not row.get("title", "").strip():
        probs.append("title is empty")
    if row.get("confirmed", "").strip().lower() != "yes":
        probs.append("not confirmed by the user (confirmed != yes)")
    return probs


def import_row(run: C.Run, row: dict, confirmed_by: str) -> dict:
    f = inbox(run) / row["file"]
    if not f.exists():
        return {"file": row["file"], "status": "skipped", "reason": "file not in inbox"}
    if f.suffix.lower() not in EXT:
        return {"file": row["file"], "status": "skipped", "reason": f"unsupported type {f.suffix}"}
    probs = validate(row)
    if probs:
        return {"file": row["file"], "status": "skipped", "reason": "; ".join(probs)}
    try:
        rec = log_source.log(run, f, row["title"].strip(), row["doc_type"], row["fiscal_year"],
                             row.get("url_if_known", "").strip(), None,
                             f"manual inbox import, confirmed by {confirmed_by}" + (f"; {row['note']}" if row.get("note") else ""))
    except SystemExit as e:              # duplicate or unreadable file: report, keep going
        return {"file": row["file"], "status": "skipped", "reason": str(e)}
    srcs = run.sources()
    for s in srcs:
        if s["id"] == rec["id"]:
            s["origin"] = "manual_inbox"
    run.save("sources.json", srcs)
    f.unlink()                           # the canonical copy is now sources/SRC-00x
    pages = extract_pages.extract(run, rec["id"])
    C.audit(run, confirmed_by, "IMPORT_SOURCE", rec["id"], None, row["file"], f"{row['doc_type']} {row['fiscal_year']}")
    return {"file": row["file"], "status": "imported", "source_id": rec["id"], "tier": rec["tier"], "pages": len(pages)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_id")
    ap.add_argument("--make-manifest", action="store_true")
    ap.add_argument("--manifest")
    ap.add_argument("--file")
    ap.add_argument("--title", default="")
    ap.add_argument("--doc-type", default="")
    ap.add_argument("--fy", default="")
    ap.add_argument("--url", default="")
    ap.add_argument("--confirmed-by")
    a = ap.parse_args()
    run = C.Run(a.run_id)
    C.require_status(run, ["CREATED", "SOURCING"], "import_sources.py")
    if a.make_manifest:
        out = make_manifest(run)
        rows = list(csv.DictReader(open(out)))
        print(f"Wrote {out} with {len(rows)} file(s). Fill title, doc_type, fiscal_year, url_if_known; "
              f"the user sets confirmed=yes; then run --manifest … --confirmed-by …")
        for r in rows:
            print(f"  {r['file']}  {r['note']}")
        return
    if not a.confirmed_by:
        raise SystemExit("REFUSED: --confirmed-by <name> is required (the user confirms doc type and FY)")
    if a.manifest:
        rows = list(csv.DictReader(open(a.manifest)))
    elif a.file:
        rows = [{"file": pathlib.Path(a.file).name, "title": a.title, "doc_type": a.doc_type, "fiscal_year": a.fy,
                 "url_if_known": a.url, "confirmed": "yes", "note": ""}]
        src = pathlib.Path(a.file)
        if src.exists() and src.resolve().parent != inbox(run).resolve():
            raise SystemExit(f"REFUSED: put the file in {inbox(run)}/ first")
    else:
        raise SystemExit("give --make-manifest, --manifest or --file")
    res = [import_row(run, r, a.confirmed_by) for r in rows]
    for r in res:
        if r["status"] == "imported":
            print(f"IMPORTED {r['file']} → {r['source_id']} (tier {r['tier']}, {r['pages']} pages)")
        else:
            print(f"SKIPPED  {r['file']}: {r['reason']}")
    left = [p.name for p in inbox(run).iterdir() if p.is_file() and not p.name.startswith(".")]
    print(f"imported {sum(r['status'] == 'imported' for r in res)}, skipped {sum(r['status'] != 'imported' for r in res)}; "
          f"still in inbox: {left or 'none'}")


if __name__ == "__main__":
    main()
