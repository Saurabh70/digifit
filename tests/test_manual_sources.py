"""Follow-up change 3: manual source drop, fetch failure handling, job postings pack and IN-13 sample scoring.

The fetch tests start a local http.server on 127.0.0.1 (fake URLs, no internet) and run fetch_source.py
as a subprocess, so the network guard (only fetch_source.py does network I/O) still holds.
"""
import csv
import http.server
import json
import sys
import threading
import time

import pytest

from conftest import ROOT
from fixture_utils import run_script as R

sys.path.insert(0, str(ROOT / "scripts"))
import common as C  # noqa: E402
import trace_check  # noqa: E402

HITS: dict[str, int] = {}


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        HITS[self.path] = HITS.get(self.path, 0) + 1
        n = HITS[self.path]
        if self.path == "/forbidden.pdf":
            return self.send_error(403)
        if self.path == "/ratelimit.pdf":
            return self.send_error(429)
        if self.path == "/slow.pdf":
            time.sleep(3)
        if self.path == "/flaky.pdf" and n == 1:
            return self.send_error(500)
        body = b"%PDF-1.4 fake body for " + self.path.encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        HITS[self.path + "#ua"] = self.headers.get("User-Agent", "")


@pytest.fixture(scope="module")
def server():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def new_run(tmp_path, rid="RUN-manual-test", company="Jobco (synthetic)"):
    p = R("new_run.py", "--company", company, "--sector", "retail", "--size", "large", "--ownership", "private",
          "--synthetic", "--runs-dir", tmp_path, "--run-id", rid)
    assert p.returncode == 0, p.stdout + p.stderr
    return tmp_path / rid


def manual(d):
    p = d / "manual_download_needed.csv"
    return list(csv.DictReader(open(p))) if p.exists() else []


# ---------- fetch_source.py ----------

def test_403_lands_in_manual_download_csv_without_retry(tmp_path, server):
    d = new_run(tmp_path)
    url = server + "/forbidden.pdf"
    p = R("fetch_source.py", "--run", d, "--url", url, "--approved")
    assert p.returncode == 3, p.stdout + p.stderr
    assert "MANUAL DOWNLOAD NEEDED" in p.stdout
    assert HITS["/forbidden.pdf"] == 1                       # no retry loop
    rows = manual(d)
    assert [(r["url"], r["suggested_name"], r["reason"], r["attempts"]) for r in rows] == \
        [(url, "forbidden.pdf", "HTTP 403", "1")]
    assert not (d / "inbox" / "forbidden.pdf").exists()


def test_429_and_timeout_not_retried(tmp_path, server):
    d = new_run(tmp_path)
    assert R("fetch_source.py", "--run", d, "--url", server + "/ratelimit.pdf", "--approved").returncode == 3
    t = time.time()
    p = R("fetch_source.py", "--run", d, "--url", server + "/slow.pdf", "--approved", "--timeout", "1")
    assert p.returncode == 3 and time.time() - t < 6, p.stdout
    reasons = {r["suggested_name"]: (r["reason"], r["attempts"]) for r in manual(d)}
    assert reasons == {"ratelimit.pdf": ("HTTP 429", "1"), "slow.pdf": ("timeout after 1.0s", "1")}
    assert HITS["/ratelimit.pdf"] == 1


def test_server_error_retried_once_then_saved_with_browser_headers(tmp_path, server):
    d = new_run(tmp_path)
    p = R("fetch_source.py", "--run", d, "--url", server + "/flaky.pdf", "--approved")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "attempts 2" in p.stdout and HITS["/flaky.pdf"] == 2
    assert (d / "inbox" / "flaky.pdf").read_bytes().startswith(b"%PDF")
    assert HITS["/flaky.pdf#ua"].startswith("Mozilla/5.0") and "Chrome/" in HITS["/flaky.pdf#ua"]
    assert manual(d) == []


def test_fetch_refused_without_approval(tmp_path, server):
    d = new_run(tmp_path)
    p = R("fetch_source.py", "--run", d, "--url", server + "/ok.pdf")
    assert p.returncode != 0 and "REFUSED" in (p.stdout + p.stderr)


# ---------- import_sources.py ----------

def test_inbox_import_produces_valid_sources(tmp_path, server):
    d = new_run(tmp_path)
    assert R("fetch_source.py", "--run", d, "--url", server + "/forbidden.pdf", "--approved").returncode == 3
    inbox = d / "inbox"
    inbox.mkdir(exist_ok=True)
    pdf = ROOT / "fixtures" / "table_cell" / "brsr_table_synthetic.pdf"
    (inbox / "forbidden.pdf").write_bytes(pdf.read_bytes())       # the user downloaded it by hand
    (inbox / "press.html").write_text("<html><body><h1>Jobco launches app</h1><p>Synthetic press note.</p></body></html>")
    (inbox / "notes.txt").write_text("page one\fpage two")
    p = R("import_sources.py", d, "--make-manifest")
    assert p.returncode == 0, p.stdout + p.stderr
    rows = list(csv.DictReader(open(d / "inbox_manifest.csv")))
    by = {r["file"]: r for r in rows}
    assert set(by) == {"forbidden.pdf", "press.html", "notes.txt"}
    assert by["forbidden.pdf"]["url_if_known"] == server + "/forbidden.pdf"     # pre-filled from the manual list
    by["forbidden.pdf"].update(title="BRSR FY2025-26 (SYNTHETIC)", doc_type="brsr", fiscal_year="FY2025-26", confirmed="yes")
    by["press.html"].update(title="Press note (SYNTHETIC)", doc_type="press_release", fiscal_year="FY2025-26", confirmed="yes")
    by["notes.txt"].update(title="Notes", doc_type="brsr", fiscal_year="2025", confirmed="")   # bad FY, unconfirmed
    with open(d / "inbox_manifest.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(by.values())
    p = R("import_sources.py", d, "--manifest", d / "inbox_manifest.csv", "--confirmed-by", "test")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "SKIPPED  notes.txt" in p.stdout and "must look like FY2025-26" in p.stdout and "not confirmed" in p.stdout
    srcs = json.loads((d / "sources.json").read_text())
    assert [s["id"] for s in srcs] == ["SRC-001", "SRC-002"]
    s1, s2 = srcs
    assert (s1["doc_type"], s1["tier"], s1["fiscal_year"], s1["page_count"], s1["origin"]) == ("brsr", 1, "FY2025-26", 3, "manual_inbox")
    assert s1["url"] == server + "/forbidden.pdf" and len(s1["sha256"]) == 64 and s1["status"] == "PRESENT"
    assert (d / s1["file"]).exists() and (d / "pages" / "SRC-001.json").exists()
    assert s2["doc_type"] == "press_release" and s2["file"].endswith(".txt") and "Jobco launches app" in C.Run(d).pages("SRC-002")[1]
    assert sorted(p.name for p in inbox.iterdir()) == ["notes.txt"]          # imported files left the inbox
    audit = [a["what"] for a in C.Run(d).read_jsonl("audit.jsonl")]
    assert audit.count("IMPORT_SOURCE") == 2
    # re-importing the same bytes is refused as a duplicate, not added twice
    (inbox / "again.pdf").write_bytes(pdf.read_bytes())
    p = R("import_sources.py", d, "--file", inbox / "again.pdf", "--doc-type", "brsr", "--fy", "FY2025-26",
          "--title", "dup", "--confirmed-by", "test")
    assert "SKIPPED  again.pdf" in p.stdout and len(json.loads((d / "sources.json").read_text())) == 2
    # CP1 still works on imported sources
    assert R("apply_review.py", "--run", d, "--make-cp1").returncode == 0


def test_import_refused_after_cp1(tmp_path):
    d = new_run(tmp_path)
    (d / "inbox").mkdir(exist_ok=True)
    (d / "inbox" / "a.txt").write_text("x")
    run = C.Run(d)
    C.set_status(run, "SOURCING", "test")
    C.set_status(run, "CP1_PENDING", "test")
    p = R("import_sources.py", d, "--file", d / "inbox" / "a.txt", "--doc-type", "brsr", "--fy", "FY2025-26",
          "--title", "t", "--confirmed-by", "test")
    assert p.returncode != 0 and "REFUSED" in (p.stdout + p.stderr)


# ---------- import_jobs.py + IN-13 ----------

TITLES = ["Product Manager - App", "Store Manager", "Scrum Master", "Cashier", "Data Scientist", "Visual Merchandiser",
          "Product Owner, Loyalty", "Warehouse Associate", "Senior Software Engineer", "Customer Care Executive",
          "Agile Coach", "Area Manager", "Fashion Designer", "UX Designer", "Accountant", "Buyer - Menswear",
          "HR Executive", "Security Guard", "Store Associate", "Logistics Coordinator"]   # 7 product/agile titles


def jobs_csv(path, n, extra_rows=()):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["title", "company", "date", "url", "description"])
        w.writeheader()
        for i, t in enumerate(TITLES[:n]):
            w.writerow({"title": t, "company": "Jobco (synthetic)", "date": f"2026-0{1 + i % 9}-15",
                        "url": f"synthetic://jobs/{i}", "description": f"SYNTHETIC posting {i}: {t} role."})
        for r in extra_rows:
            w.writerow(r)


def approve_all(d):
    assert R("apply_review.py", "--run", d, "--make-cp1").returncode == 0
    ids = [s["id"] for s in json.loads((d / "sources.json").read_text())]
    p = R("apply_review.py", "--run", d, "--cp1", "--reviewer", "test", "--decide", *[f"{i}=approve" for i in ids])
    assert p.returncode == 0, p.stdout + p.stderr


def test_jobs_csv_20_rows_becomes_20_page_tier3_source(tmp_path):
    d = new_run(tmp_path)
    (d / "inbox").mkdir(exist_ok=True)
    jobs_csv(d / "inbox" / "jobs.csv", 20, extra_rows=[
        {"title": "Product Manager", "company": "OtherCo Ltd", "date": "2026-02-01", "url": "x", "description": "d"},
        {"title": "", "company": "Jobco (synthetic)", "date": "2026-02-01", "url": "x", "description": "d"}])
    p = R("import_jobs.py", d, "--csv", d / "inbox" / "jobs.csv", "--confirmed-by", "test")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "20 postings = 20 pages (tier 3" in p.stdout
    assert "company 'OtherCo Ltd' is not Jobco (synthetic)" in p.stdout and "empty title or description" in p.stdout
    (s,) = json.loads((d / "sources.json").read_text())
    assert (s["doc_type"], s["tier"], s["page_count"], len(s["postings"]), len(s["excluded_rows"])) == ("job_postings", 3, 20, 20, 2)
    # latest posting 2026-09-15 → FY2026-27 (Apr–Mar year)
    assert s["fiscal_year"] == "FY2026-27" and s["origin"] == "manual_inbox"
    pages = C.Run(d).pages(s["id"])
    assert len(pages) == 20 and pages[3].startswith("Job posting 3 of 20\nTitle: Scrum Master\n")
    assert (d / s["postings_csv"]).exists() and not (d / "inbox" / "jobs.csv").exists()


def _score_in13(tmp_path, n, rid):
    d = new_run(tmp_path, rid)
    (d / "inbox").mkdir(exist_ok=True)
    jobs_csv(d / "inbox" / "jobs.csv", n)
    assert R("import_jobs.py", d, "--csv", d / "inbox" / "jobs.csv", "--confirmed-by", "test").returncode == 0
    approve_all(d)
    run = C.Run(d)
    return d, run, C.score_and_store(run, ["IN-13"])["IN-13"]


def test_in13_scored_from_job_sample(tmp_path):
    d, run, s = _score_in13(tmp_path, 20, "RUN-in13-20")
    assert (s["method"], s["score"], s["anchor"], s["confidence"]) == ("job_sample", 2, "high", "Low")
    assert s["sample"]["n"] == 20 and s["sample"]["matched"] == 7
    assert s["working"].startswith("7 of 20 postings (35%) have a product/agile role title → Common")
    assert {m["title"] for m in s["sample"]["matches"]} == {
        "Product Manager - App", "Scrum Master", "Data Scientist", "Product Owner, Loyalty",
        "Senior Software Engineer", "Agile Coach", "UX Designer"}
    # trace: every matched title is on its page; tampering with a page breaks it
    node = {"children": []}
    assert trace_check.check_sample(run, "IN-13", s, {x["id"]: x for x in run.sources()}, {}, node) == []
    assert len(node["children"]) == 7 and all(c["ok"] for c in node["children"])
    pages = {s["sample"]["source_ids"][0]: {**run.pages("SRC-001"), 1: "Title: Cashier"}}
    probs = trace_check.check_sample(run, "IN-13", s, {x["id"]: x for x in run.sources()}, pages, {"children": []})
    assert probs == ["IN-13: posting title 'Product Manager - App' not on SRC-001 page 1"]


def test_in13_sample_too_small_is_insufficient(tmp_path):
    _, _, s = _score_in13(tmp_path, 10, "RUN-in13-10")
    assert s["score"] == C.INSUFFICIENT and s["confidence"] == "Insufficient"
    assert s["working"].startswith("sample too small (n=10)")


def test_in13_unapproved_pack_not_used(tmp_path):
    d = new_run(tmp_path, "RUN-in13-rej")
    (d / "inbox").mkdir(exist_ok=True)
    jobs_csv(d / "inbox" / "jobs.csv", 20)
    assert R("import_jobs.py", d, "--csv", d / "inbox" / "jobs.csv", "--confirmed-by", "test").returncode == 0
    assert R("apply_review.py", "--run", d, "--make-cp1").returncode == 0
    p = R("apply_review.py", "--run", d, "--cp1", "--reviewer", "test", "--decide", "SRC-001=reject:not this company")
    assert p.returncode == 0, p.stdout + p.stderr
    s = C.score_and_store(C.Run(d), ["IN-13"])["IN-13"]
    assert s.get("method") != "job_sample" and s["score"] == C.INSUFFICIENT     # falls back to cards: none
