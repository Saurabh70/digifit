"""Download ONE URL the user approved into runs/<id>/inbox/ (then import it with import_sources.py).

    python scripts/fetch_source.py --run runs/<run_id> --url <url> --approved [--name file.pdf] [--timeout 20]

This is the only DigiFit script allowed to touch the network (tests/test_guards.py).
It sends a normal browser User-Agent and Accept headers and the URL only — no user data.

Failure handling (config/rules.yaml → fetch):
- 401 / 403 / 404 / 429 / timeout → NO retry. The URL goes to runs/<id>/manual_download_needed.csv and the
  script exits with code 3 ("MANUAL DOWNLOAD NEEDED") so the caller moves on.
- other errors (5xx, connection reset) → one retry; if that fails too → manual_download_needed.csv, exit 3.
Never loops.

Discovery (follow-up 2026-12-05, docs/OPEN_QUESTIONS.md Q-src-1):

    python scripts/fetch_source.py --run runs/<run_id> --discover <listing page url>

Reads ONE listing page (e.g. the investor-relations "annual reports" or "transcripts" page) and prints the document
links on it with a suggested doc_type and FY. Only hosts that are already official for this run are allowed: the
run's company domains (run.json domain + extra_domains) and the exchanges (rules.yaml allowed_domains_tier_1_2).
It saves no file into the run except discovered_links.json (the list), downloads no document and approves nothing:
each link still goes through propose_downloads.py → the user's approval in chat → fetch_source.py --approved.
"""
import csv
import hashlib
import pathlib
import re
import socket
import urllib.error
import urllib.parse
import urllib.request

import common as C
import webtext

BROWSER_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/126.0.0.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/pdf,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}
MANUAL_CSV = "manual_download_needed.csv"
MANUAL_FIELDS = ["url", "suggested_name", "reason", "attempts", "at"]


def _cfg() -> dict:
    return C.rules().get("fetch", {"timeout_s": 20, "max_retries": 1, "no_retry_status": [401, 403, 404, 429]})


KNOWN_EXT = (".pdf", ".html", ".htm", ".txt", ".csv")


def safe_name(url: str, name: str | None) -> str:
    """File name for a download. Document portals often end the URL with an id (…/Annual+Report.pdf/0f16-…), so the
    last path segment that has a known extension wins over a bare id."""
    if not name:
        segs = [urllib.parse.unquote(s) for s in urllib.parse.urlparse(url).path.split("/") if s]
        name = next((s for s in reversed(segs) if s.lower().endswith(KNOWN_EXT)), segs[-1] if segs else "download")
    return re.sub(r"[^A-Za-z0-9._-]", "_", name)


def with_ext(name: str, data: bytes) -> str:
    """Add .pdf or .html when the name has no known extension, judged from the file's first bytes."""
    if name.lower().endswith(KNOWN_EXT):
        return name
    head = data[:2048].lstrip().lower()
    if data[:5] == b"%PDF-":
        return name + ".pdf"
    if head.startswith((b"<!doctype html", b"<html")) or b"<html" in head:
        return name + ".html"
    return name


def record_manual(run: C.Run, url: str, name: str, reason: str, attempts: int) -> None:
    p = run.path(MANUAL_CSV)
    rows = list(csv.DictReader(open(p))) if p.exists() else []
    rows = [r for r in rows if r["url"] != url]
    rows.append({"url": url, "suggested_name": name, "reason": reason, "attempts": attempts, "at": C.now()})
    with open(p, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=MANUAL_FIELDS)
        w.writeheader()
        w.writerows(rows)


def manual_rows(run: C.Run) -> list[dict]:
    p = run.path(MANUAL_CSV)
    return list(csv.DictReader(open(p))) if p.exists() else []


def fetch(run: C.Run, url: str, name: str | None = None, timeout: float | None = None) -> dict:
    cfg = _cfg()
    timeout = timeout or cfg["timeout_s"]
    name = safe_name(url, name)
    out = run.dir / "inbox" / name
    out.parent.mkdir(exist_ok=True)
    attempts, reason = 0, ""
    while attempts <= cfg["max_retries"]:
        attempts += 1
        try:
            req = urllib.request.Request(url, headers=BROWSER_HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read()
            out = out.with_name(with_ext(out.name, data))
            out.write_bytes(data)
            # a download that succeeded removes any earlier manual-download row for this URL
            rows = [r for r in manual_rows(run) if r["url"] != url]
            if run.path(MANUAL_CSV).exists():
                with open(run.path(MANUAL_CSV), "w", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=MANUAL_FIELDS)
                    w.writeheader()
                    w.writerows(rows)
            return {"ok": True, "path": out, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                    "attempts": attempts}
        except urllib.error.HTTPError as e:
            reason = f"HTTP {e.code}"
            if e.code in cfg["no_retry_status"]:
                break
        except (socket.timeout, TimeoutError) as e:
            reason = f"timeout after {timeout}s"
            break
        except urllib.error.URLError as e:
            if isinstance(e.reason, (socket.timeout, TimeoutError)):
                reason = f"timeout after {timeout}s"
                break
            reason = f"network error: {e.reason}"
    record_manual(run, url, name, reason, attempts)
    return {"ok": False, "reason": reason, "attempts": attempts, "name": name}


def official_hosts(run: C.Run) -> list[str]:
    meta = run.meta
    hosts = list(C.rules()["source_validity"]["allowed_domains_tier_1_2"])
    hosts += [d for d in [meta.get("domain")] + list(meta.get("extra_domains", [])) if d]
    return hosts


def host_ok(url: str, hosts: list[str]) -> bool:
    h = (urllib.parse.urlparse(url).hostname or "").lower()
    return any(h == d or h.endswith("." + d) for d in hosts)


FY_RX = [(re.compile(r"(?<![A-Za-z])FY\s*(20)?(\d{2})\s*[-–]\s*(\d{2})\b", re.I), lambda m: int(m.group(3))),
         (re.compile(r"(?<![A-Za-z])Q[1-4]\s*FY\s*'?(\d{2})\b", re.I), lambda m: int(m.group(1))),
         (re.compile(r"(?<![A-Za-z])FY\s*'?(20)?(\d{2})\b", re.I), lambda m: int(m.group(2))),
         (re.compile(r"\b20(\d{2})\s*[-–/]\s*(20)?(\d{2})\b"), lambda m: int(m.group(3)))]


def guess_fy(text: str) -> str:
    for rx, end in FY_RX:
        m = rx.search(text)
        if m:
            y = end(m)
            return f"FY20{y - 1:02d}-{y:02d}"
    return ""


def classify(text: str, url: str) -> str:
    hay = (text + " " + urllib.parse.unquote(url)).lower()
    for doc_type, words in C.rules()["discovery"]["doc_type_keywords"]:
        if any(w in hay for w in words):
            return doc_type
    return ""


def doc_links(page_html: str, page_url: str) -> list[dict]:
    cfg = C.rules()["discovery"]
    out = []
    for a in webtext.links(page_html, page_url):
        hay = (a["text"] + " " + urllib.parse.unquote(a["url"])).lower()
        if any(w in hay for w in cfg["skip_words"]):
            continue
        is_doc = any(h in a["url"].lower() for h in cfg["doc_link_hint"])
        dt = classify(a["text"], a["url"])
        if not dt or (not is_doc and dt != "leadership_page"):   # site menus (forms, charges, FAQs) are dropped
            continue
        out.append({"text": a["text"][:160], "url": a["url"], "doc_type": dt, "fiscal_year": guess_fy(a["text"] + " " + a["url"])})
    return out[: cfg["max_links"]]


def discover(run: C.Run, page_url: str, timeout: float | None = None) -> dict:
    if not host_ok(page_url, official_hosts(run)):
        raise SystemExit(f"REFUSED: {urllib.parse.urlparse(page_url).hostname} is not an official host for this run "
                         f"({', '.join(official_hosts(run))}). Add the company's own domain with new_run.py --add-domain first.")
    timeout = timeout or _cfg()["timeout_s"]
    try:
        req = urllib.request.Request(page_url, headers=BROWSER_HEADERS)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            page = r.read().decode(r.headers.get_content_charset() or "utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return {"ok": False, "reason": f"HTTP {e.code}"}
    except (socket.timeout, TimeoutError):
        return {"ok": False, "reason": f"timeout after {timeout}s"}
    except urllib.error.URLError as e:
        return {"ok": False, "reason": f"network error: {e.reason}"}
    found = doc_links(page, page_url)
    props = run.load("download_proposals.json", []) or []
    props = props.get("proposals", []) if isinstance(props, dict) else props
    proposed = {p.get("url") for p in props}
    for f in found:
        f["already_proposed"] = f["url"] in proposed
    log = run.load("discovered_links.json", {"pages": []}) or {"pages": []}
    log["pages"] = [x for x in log["pages"] if x["page"] != page_url] + [{"page": page_url, "at": C.now(), "links": found}]
    run.save("discovered_links.json", log)
    return {"ok": True, "links": found}


def main():
    def extra(ap):
        ap.add_argument("--url")
        ap.add_argument("--discover", metavar="LISTING_URL")
        ap.add_argument("--approved", action="store_true", help="confirms the user approved this URL in chat")
        ap.add_argument("--name")
        ap.add_argument("--timeout", type=float)
    run, a = C.run_arg(__doc__, extra)
    C.require_status(run, ["CREATED", "SOURCING"], "fetch_source.py")
    if a.discover:
        r = discover(run, a.discover, a.timeout)
        if not r["ok"]:
            print(f"COULD NOT READ {a.discover} — {r['reason']}. Open it in a browser and list the links by hand.")
            raise SystemExit(3)
        print(f"{len(r['links'])} document link(s) on {a.discover} (nothing downloaded; saved to discovered_links.json):")
        for i, f in enumerate(r["links"], 1):
            flag = "  [already proposed]" if f["already_proposed"] else ""
            print(f"  {i:>2}. {f['doc_type'] or '?':<17} {f['fiscal_year'] or '?':<10} {f['text'][:70]}{flag}\n      {f['url']}")
        return
    if not a.url:
        raise SystemExit("give --url (with --approved) or --discover")
    if not a.approved:
        raise SystemExit("REFUSED: pass --approved only for a URL the user approved")
    r = fetch(run, a.url, a.name, a.timeout)
    if r["ok"]:
        print(f"Saved {r['path']} ({r['bytes']:,} bytes, sha256 {r['sha256'][:16]}…, attempts {r['attempts']})")
        return
    print(f"MANUAL DOWNLOAD NEEDED: {a.url} — {r['reason']} (attempts {r['attempts']}). "
          f"Added to {MANUAL_CSV}; download it yourself into {run.dir / 'inbox'}/ as {r['name']}")
    raise SystemExit(3)


if __name__ == "__main__":
    main()
