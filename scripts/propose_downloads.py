"""Record the downloads the AI assistant proposes, so the start page can show them for approval.

    python scripts/propose_downloads.py <run_id> --url <url> --doc-type annual_report --title "…" [--fy FY2025-26] [--note "…"]
    python scripts/propose_downloads.py <run_id> --list

Writes runs/<id>/download_proposals.json. This script makes NO network request and approves nothing:
the user approves in the chat (the start page only builds the reply text for them to paste), and only then
does the AI assistant run fetch_source.py --approved for each approved URL.
"""
import argparse
import urllib.parse

import common as C

FILE = "download_proposals.json"


def proposals(run: C.Run) -> list[dict]:
    return run.load(FILE, [])


def _on(host: str, domains) -> bool:
    return any(host == d or host.endswith("." + d) for d in domains)


def credibility(run: C.Run, url: str, doc_type: str, credible_reason: str = "") -> str:
    """Tier 1–2 documents must come from an official host; Tier 3 web sources from a credible publisher
    (rules.yaml source_validity.credible_domains_tier_3) or with a stated reason. Returns the label stored."""
    sv = C.rules()["source_validity"]
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    meta = run.meta
    official = list(sv["allowed_domains_tier_1_2"]) + [d for d in [meta.get("domain")] + list(meta.get("extra_domains", [])) if d]
    tier = C.tier_for(doc_type)
    if tier <= 2:
        if not _on(host, official):
            raise SystemExit(f"REFUSED: a Tier {tier} {doc_type} must come from an official host ({', '.join(official)}); "
                             f"{host} is not one. Add the company's own domain with new_run.py --add-domain if it is.")
        return "official"
    if doc_type in sv.get("tier_3_web_doc_types", []):
        if _on(host, sv.get("credible_domains_tier_3", [])):
            return "credible publisher"
        if not credible_reason.strip():
            raise SystemExit(f"REFUSED: {host} is not on the credible-publisher list (rules.yaml credible_domains_tier_3). "
                             f"Pick a listed publisher, or pass --credible-reason \"<why this source is reliable>\".")
        return "reason: " + credible_reason.strip()
    return "other"


def add(run: C.Run, url: str, doc_type: str, title: str, fy: str = "", note: str = "", credible_reason: str = "") -> dict:
    if urllib.parse.urlparse(url).scheme not in ("http", "https"):
        raise SystemExit(f"REFUSED: not an http(s) URL: {url}")
    if doc_type not in C.rules()["doc_types"]:
        raise SystemExit(f"REFUSED: doc_type '{doc_type}' not in {sorted(C.rules()['doc_types'])}")
    cred = credibility(run, url, doc_type, credible_reason)
    rows = proposals(run)
    for r in rows:
        if r["url"] == url:
            return r
    r = {"n": len(rows) + 1, "url": url, "doc_type": doc_type, "tier": C.tier_for(doc_type), "title": title,
         "fy": fy, "note": note, "host": urllib.parse.urlparse(url).hostname, "credibility": cred, "proposed_at": C.now()}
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
    ap.add_argument("--credible-reason", default="", help="why a Tier 3 web source not on the credible list is reliable")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    run = C.Run(a.run_id)
    if not a.list:
        C.require_status(run, ["CREATED", "SOURCING"], "propose_downloads.py")
        if not (a.url and a.doc_type and a.title):
            raise SystemExit("give --url, --doc-type and --title (or --list)")
        r = add(run, a.url, a.doc_type, a.title, a.fy, a.note, a.credible_reason)
        print(f"proposed #{r['n']}: {r['title']} ({r['doc_type']}, tier {r['tier']}) {r['url']}")
    for r in proposals(run):
        print(f"  #{r['n']:<2} {state(run, r):<8} {r['doc_type']:<15} {r['title']}  {r['url']}")


if __name__ == "__main__":
    main()
