"""Sourcing: tier map, sha256, MISSING records, duplicate refusal."""
import hashlib

import common as C
import new_run
from conftest import ROOT
from fixture_utils import run_script

PDF = ROOT / "fixtures/company_x_synthetic/pdfs/company_x_annual_report_fy26.pdf"


def test_log_extract_missing(tmp_path):
    run = new_run.create("Test Co", "retail", "large", "private", runs_dir=tmp_path)
    p = run_script("log_source.py", "--run", run.dir, "--file", PDF, "--title", "AR", "--doc-type", "annual_report", "--fy", "FY2025-26", "--url", "https://www.nseindia.com/x.pdf")
    assert p.returncode == 0, p.stderr
    s = C.Run(run.dir).sources()[0]
    assert s["tier"] == 1 and s["page_count"] == 4 and s["sha256"] == hashlib.sha256(PDF.read_bytes()).hexdigest()
    assert run_script("log_source.py", "--run", run.dir, "--file", PDF, "--title", "AR again", "--doc-type", "annual_report").returncode != 0
    assert run_script("log_source.py", "--run", run.dir, "--missing", "earnings_call", "--note", "not on NSE").returncode == 0
    s2 = C.Run(run.dir).sources()[1]
    assert s2["status"] == "MISSING" and s2["tier"] == 2
    assert run_script("extract_pages.py", "--run", run.dir, "--all").returncode == 0
    pages = C.Run(run.dir).pages("SRC-001")
    assert sorted(pages) == [1, 2, 3, 4] and "Chair" in pages[1]
    assert C.tier_for("employee_reviews") == 4 and C.tier_for("news") == 3


def test_add_domain_needs_evidence_and_is_audited(fresh_copy):
    from fixture_utils import run_script
    p = run_script("new_run.py", "--add-domain", str(fresh_copy), "--domain", "x-docs.example", "--reason", "short")
    assert p.returncode != 0 and "REFUSED" in (p.stdout + p.stderr)
    p = run_script("new_run.py", "--add-domain", str(fresh_copy), "--domain", "x-docs.example",
                   "--reason", "company letter to the exchange names this host for the annual report")
    assert p.returncode == 0, p.stderr
    import common as C
    run = C.Run(fresh_copy)
    assert run.meta["extra_domains"] == ["x-docs.example"]
    a = run.read_jsonl("audit.jsonl")[-1]
    assert a["what"] == "ADD_DOMAIN" and "exchange" in a["note"]
