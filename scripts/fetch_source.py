"""Download ONE URL the user approved into runs/<id>/inbox/ (then import it with import_sources.py).

    python scripts/fetch_source.py --run runs/<run_id> --url <url> --approved [--name file.pdf] [--timeout 20]

This is the only DigiFit script allowed to touch the network (tests/test_guards.py).
It sends a normal browser User-Agent and Accept headers and the URL only — no user data.

Failure handling (config/rules.yaml → fetch):
- 401 / 403 / 404 / 429 / timeout → NO retry. The URL goes to runs/<id>/manual_download_needed.csv and the
  script exits with code 3 ("MANUAL DOWNLOAD NEEDED") so the caller moves on.
- other errors (5xx, connection reset) → one retry; if that fails too → manual_download_needed.csv, exit 3.
Never loops.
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


def safe_name(url: str, name: str | None) -> str:
    n = name or pathlib.Path(urllib.parse.urlparse(url).path).name or "download"
    return re.sub(r"[^A-Za-z0-9._-]", "_", urllib.parse.unquote(n))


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


def main():
    def extra(ap):
        ap.add_argument("--url", required=True)
        ap.add_argument("--approved", action="store_true", help="confirms the user approved this URL in chat")
        ap.add_argument("--name")
        ap.add_argument("--timeout", type=float)
    run, a = C.run_arg(__doc__, extra)
    C.require_status(run, ["CREATED", "SOURCING"], "fetch_source.py")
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
