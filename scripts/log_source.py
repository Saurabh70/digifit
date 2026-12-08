"""Log a source file (sha256, tier from the doc-type map), or record a MISSING source.

    python scripts/log_source.py --run runs/<id> --file path.pdf --title "Annual Report FY2025-26" --doc-type annual_report --fy FY2025-26 --url https://...
    python scripts/log_source.py --run runs/<id> --missing earnings_call --note "Q1 FY26 transcript not on NSE or IR site"
"""
import hashlib
import pathlib
import shutil

import common as C

TEXT_EXT = {".txt", ".md", ".html", ".htm"}


def page_count(p: pathlib.Path) -> int:
    if p.suffix.lower() == ".pdf":
        import pymupdf
        with pymupdf.open(p) as doc:
            return doc.page_count
    text = p.read_text(errors="replace")
    return text.count("\f") + 1


def log(run: C.Run, file=None, title="", doc_type="", fy="", url="", retrieved_at=None, note="", missing=None) -> dict:
    C.require_status(run, ["CREATED", "SOURCING"], "log_source.py")
    sources = run.sources()
    sid = C.next_id("SRC", [s["id"] for s in sources])
    if missing:
        rec = {"id": sid, "title": f"MISSING — {missing}", "doc_type": missing, "tier": C.tier_for(missing),
               "fiscal_year": fy or None, "url": url or None, "retrieved_at": None, "sha256": None, "page_count": 0,
               "file": None, "status": "MISSING", "cp1": "n/a", "cp1_note": "", "note": note}
    else:
        src = pathlib.Path(file)
        if not src.exists():
            raise SystemExit(f"File not found: {src}")
        ext = src.suffix.lower()
        if ext != ".pdf" and ext not in TEXT_EXT:
            raise SystemExit(f"Unsupported file type {ext}; use PDF or text")
        dest = run.dir / "sources" / f"{sid}{'.pdf' if ext == '.pdf' else '.txt'}"
        if ext in (".html", ".htm"):
            import webtext                 # article body only: no menus, scripts, headers or footers
            art = webtext.article_text(src.read_text(errors="replace"))
            head = "\n".join(x for x in (art["title"], f"Published: {art['published']}" if art["published"] else "") if x)
            dest.write_text((head + "\n\n" if head else "") + art["text"] + "\n")
        else:
            shutil.copyfile(src, dest)
        sha = hashlib.sha256(dest.read_bytes()).hexdigest()
        dup = [s["id"] for s in sources if s.get("sha256") == sha]
        if dup:
            dest.unlink()
            raise SystemExit(f"REFUSED: same file already logged as {dup[0]}")
        rec = {"id": sid, "title": title, "doc_type": doc_type, "tier": C.tier_for(doc_type), "fiscal_year": fy,
               "url": url, "retrieved_at": retrieved_at or C.now(), "sha256": sha, "page_count": page_count(dest),
               "file": f"sources/{dest.name}", "original_name": src.name, "status": "PRESENT", "cp1": "pending",
               "cp1_note": "", "note": note}
    sources.append(rec)
    run.save("sources.json", sources)
    C.set_status(run, "SOURCING", "log_source.py")
    return rec


def main():
    def extra(ap):
        ap.add_argument("--file")
        ap.add_argument("--title", default="")
        ap.add_argument("--doc-type", default="")
        ap.add_argument("--fy", default="")
        ap.add_argument("--url", default="")
        ap.add_argument("--retrieved-at")
        ap.add_argument("--note", default="")
        ap.add_argument("--missing", metavar="DOC_TYPE")
    run, a = C.run_arg(__doc__, extra)
    if not a.missing and not (a.file and a.doc_type):
        raise SystemExit("--file and --doc-type are required (or --missing <doc_type>)")
    rec = log(run, a.file, a.title, a.doc_type, a.fy, a.url, a.retrieved_at, a.note, a.missing)
    if rec["status"] == "MISSING":
        print(f"{rec['id']} MISSING {rec['doc_type']} (tier {rec['tier']}): {rec['note']}")
    else:
        print(f"{rec['id']} {rec['title']} | {rec['doc_type']} tier {rec['tier']} | {rec['fiscal_year']} | "
              f"{rec['page_count']} pages | sha256 {rec['sha256'][:12]}…")


if __name__ == "__main__":
    main()
