"""Re-read a web source (HTML → text) with the current text cleaner, before Checkpoint 1.

    .venv/bin/python scripts/refresh_web_source.py --run runs/<id> SRC-010 --file runs/<id>/inbox/<page>.html

Use it when a news or web page was imported with poor text (site menus, or an empty article because the site keeps
the body in its schema.org data). Get the page again first with `fetch_source.py --url <the same approved URL>
--approved`; this script reads that saved HTML, rewrites sources/SRC-0xx.txt, updates sha256, page count and
retrieval date, re-extracts the pages, writes an audit entry (before/after sha) and removes the HTML from the inbox.
Refused after Checkpoint 1, for PDFs, and when the URL differs from the one the source was logged with.
"""
from __future__ import annotations

import hashlib
import pathlib

import common as C
import extract_pages
import webtext


def refresh(run: C.Run, sid: str, html_file: pathlib.Path, url: str = "") -> dict:
    C.require_status(run, ["CREATED", "SOURCING"], "refresh_web_source.py")
    sources = run.sources()
    rec = next((s for s in sources if s["id"] == sid), None)
    if not rec or rec.get("status") != "PRESENT":
        raise SystemExit(f"REFUSED: {sid} is not a present source")
    if not str(rec.get("file") or "").endswith(".txt") or not str(rec.get("original_name", "")).lower().endswith((".html", ".htm")):
        raise SystemExit(f"REFUSED: {sid} was not imported from a web page")
    if url and rec.get("url") and url != rec["url"]:
        raise SystemExit(f"REFUSED: {sid} was logged from {rec['url']}, not {url}")
    art = webtext.article_text(html_file.read_text(errors="replace"))
    head = "\n".join(x for x in (art["title"], f"Published: {art['published']}" if art["published"] else "") if x)
    dest = run.dir / rec["file"]
    before = rec["sha256"]
    dest.write_text((head + "\n\n" if head else "") + art["text"] + "\n")
    sha = hashlib.sha256(dest.read_bytes()).hexdigest()
    rec.update(sha256=sha, retrieved_at=C.now(), page_count=1)
    run.save("sources.json", sources)
    extract_pages.extract(run, sid)
    C.audit(run, "refresh_web_source.py", "SOURCE_TEXT_REFRESHED", sid, before, sha,
            note=f"re-read {html_file.name} with the current text cleaner ({len(art['text'])} characters)")
    if html_file.parent == run.dir / "inbox":
        html_file.unlink()
    return {"id": sid, "chars": len(art["text"]), "title": art["title"]}


def main():
    def extra(ap):
        ap.add_argument("source_id")
        ap.add_argument("--file", required=True)
        ap.add_argument("--url", default="")
    run, a = C.run_arg(__doc__, extra)
    r = refresh(run, a.source_id, pathlib.Path(a.file), a.url)
    print(f"REFRESHED {r['id']}: {r['chars']} characters of article text — {r['title']}")


if __name__ == "__main__":
    main()
