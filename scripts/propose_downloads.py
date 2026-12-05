"""Record the downloads Claude proposes, so the start page can show them for approval.

    python scripts/propose_downloads.py <run_id> --url <url> --doc-type annual_report --title "…" [--fy FY2025-26] [--note "…"]
    python scripts/propose_downloads.py <run_id> --list

Writes runs/<id>/download_proposals.json. This script makes NO network request and approves nothing:
the user approves in the chat (the start page only builds the reply text for them to paste), and only then
does Claude run fetch_source.py --approved for each approved URL.
"""
import argparse
import urllib.parse

import common as C

FILE = "download_proposals.json"


def proposals(run: C.Run) -> list[dict]:
    return run.load(FILE, [])


def add(run: C.Run, url: str, doc_type: str, title: str, fy: str = "", note: str = "") -> dict:
    if urllib.parse.urlparse(url).scheme not in ("http", "https"):
        raise SystemExit(f"REFUSED: not an http(s) URL: {url}")
    if doc_type not in C.rules()["doc_types"]:
        raise SystemExit(f"REFUSED: doc_type '{doc_type}' not in {sorted(C.rules()['doc_types'])}")
    rows = proposals(run)
    for r in rows:
        if r["url"] == url:
            return r
    r = {"n": len(rows) + 1, "url": url, "doc_type": doc_type, "tier": C.tier_for(doc_type), "title": title,
         "fy": fy, "note": note, "host": urllib.parse.urlparse(url).hostname, "proposed_at": C.now()}
    run.save(FILE, rows + [r])
    return r


def state(run: C.Run, r: dict) -> str:
    """fetched | manual (blocked, waiting for the user's own download) | pending (not yet approved/fetched)."""
    if any(s.get("url") == r["url"] for s in run.sources()):
        return "fetched"
    import csv
    mp = run.path("manual_download_needed.csv")
    if mp.exists() and any(m["url"] == r["url"] for m in csv.DictReader(open(mp))):
        return "manual"
    name = urllib.parse.unquote(urllib.parse.urlparse(r["url"]).path.rsplit("/", 1)[-1])
    if name and (run.dir / "inbox" / name).exists():
        return "fetched"
    return "pending"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_id")
    ap.add_argument("--url")
    ap.add_argument("--doc-type")
    ap.add_argument("--title", default="")
    ap.add_argument("--fy", default="")
    ap.add_argument("--note", default="")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    run = C.Run(a.run_id)
    if not a.list:
        C.require_status(run, ["CREATED", "SOURCING"], "propose_downloads.py")
        if not (a.url and a.doc_type and a.title):
            raise SystemExit("give --url, --doc-type and --title (or --list)")
        r = add(run, a.url, a.doc_type, a.title, a.fy, a.note)
        print(f"proposed #{r['n']}: {r['title']} ({r['doc_type']}, tier {r['tier']}) {r['url']}")
    for r in proposals(run):
        print(f"  #{r['n']:<2} {state(run, r):<8} {r['doc_type']:<15} {r['title']}  {r['url']}")


if __name__ == "__main__":
    main()
