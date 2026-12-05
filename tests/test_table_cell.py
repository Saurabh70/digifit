"""Change 2 — table-cell evidence (quote_match.match_cell, add_card evidence_kind=table_cell)."""
import json

import pytest

import common as C
import quote_match as Q
from conftest import ROOT, golden
from fixture_utils import run_script

PDF = ROOT / "fixtures" / "table_cell" / "brsr_table_synthetic.pdf"


@pytest.fixture(scope="module")
def pdf_pages():
    import make_table_pdf  # noqa: F401  (path added below)
    if not PDF.exists():
        make_table_pdf.build()
    import pymupdf
    doc = pymupdf.open(str(PDF))
    return {i + 1: p.get_text() for i, p in enumerate(doc)}


import sys  # noqa: E402
sys.path.insert(0, str(ROOT / "fixtures" / "table_cell"))

CELL = {"evidence_kind": "table_cell", "table_label": "Turnover rate for permanent employees and workers",
        "row_label": "Permanent Employees", "column_label": "FY 2025-26", "value": "59.28%"}


def _m(pages, page=2, pdf=PDF, **over):
    return Q.match_cell({**CELL, **over}, pages, page, pdf)


def test_correct_cell_verifies_by_table_parser(pdf_pages):
    m = _m(pdf_pages)
    golden("table_cell correct", CELL, "verified by table_parser", f"{m['verified']} {m['verified_by']}")
    assert m["verified"] and m["verified_by"] == "table_parser" and m["status"] == "exact"
    assert "59.28%" in m["match_window"] and "permanent employees" in m["match_window"]
    assert m["table_row"].startswith("permanent employees | 59.28%")


def test_wrong_value_rejected(pdf_pages):
    m = _m(pdf_pages, value="59.82%")
    golden("table_cell wrong value 59.82%", {**CELL, "value": "59.82%"}, "rejected", m["reason"])
    assert not m["verified"] and "'59.28%', not '59.82%'" in m["reason"]
    m = _m(pdf_pages, value="59.82%", pdf=None)        # proximity path too
    assert not m["verified"] and "not on the page" in m["reason"]


def test_right_value_wrong_row_label_rejected(pdf_pages):
    m = _m(pdf_pages, row_label="Permanent Workers")    # a real row of the same table, different value
    golden("table_cell right value, wrong row", {**CELL, "row_label": "Permanent Workers"}, "rejected", m["reason"])
    assert not m["verified"] and m["verified_by"] is None and "'12.40%', not '59.28%'" in m["reason"]
    m = _m(pdf_pages, row_label="Contract Employees")   # a row that does not exist
    assert not m["verified"]
    m = _m(pdf_pages, row_label="Contract Employees", pdf=None)
    assert not m["verified"] and "row label" in m["reason"]


def test_proximity_fallback_and_its_limit(pdf_pages):
    m = _m(pdf_pages, pdf=None)
    assert m["verified"] and m["verified_by"] == "proximity" and "59.28%" in m["match_window"]
    # Documented limit (OPEN_QUESTIONS Q29): without the parser, a neighbouring row of the same table is
    # within 400 characters, so proximity alone cannot tell 'Permanent Workers' from 'Permanent Employees'.
    m = _m(pdf_pages, row_label="Permanent Workers", pdf=None)
    assert m["verified"] and m["verified_by"] == "proximity"


def test_value_inside_longer_number_not_matched():
    pages = {1: "Permanent Employees turnover 159.28% this year"}
    assert not Q.match_cell({**CELL, "value": "59.28%"}, pages, 1, None)["verified"]


def test_page_correction_and_missing_fields(pdf_pages):
    m = _m(pdf_pages, page=1)
    assert m["verified"] and m["page_no"] == 2 and m["page_corrected_from"] == 1 and m["status"] == "page_corrected"
    m = Q.match_cell({**CELL, "row_label": ""}, pdf_pages, 2, PDF)
    assert not m["verified"] and "missing" in m["reason"]


def test_text_cards_unchanged(pdf_pages):
    m = Q.verify_card({"quote": "Turnover rate for permanent employees and workers (in percentage)"}, pdf_pages, 2)
    assert m["verified"] and m["status"] == "exact"


def test_table_cell_end_to_end_run(tmp_path, pdf_pages):
    """new_run → log → extract → CP1 → find_pages → add_card (table_cell) → CP2 → scoring → trace → dashboard."""
    R = lambda *a: run_script(*a)  # noqa: E731
    p = R("new_run.py", "--company", "Table Co (synthetic)", "--sector", "retail", "--size", "large", "--ownership",
          "private", "--synthetic", "--runs-dir", tmp_path, "--run-id", "RUN-tablecell-test")
    assert p.returncode == 0, p.stderr
    d = tmp_path / "RUN-tablecell-test"
    assert R("log_source.py", "--run", d, "--file", PDF, "--title", "BRSR FY2025-26 (SYNTHETIC)", "--doc-type", "brsr",
             "--fy", "FY2025-26", "--url", "synthetic://table-co/brsr.pdf").returncode == 0
    assert R("extract_pages.py", "--run", d, "--all").returncode == 0
    assert R("apply_review.py", "--run", d, "--make-cp1").returncode == 0
    p = R("apply_review.py", "--run", d, "--cp1", "--reviewer", "test", "--decide", "SRC-001=approve")
    assert p.returncode == 0, p.stdout + p.stderr
    assert R("find_pages.py", d, "SRC-001", "IN-25").returncode == 0
    batch = [{**CELL, "source_id": "SRC-001", "page_no": 2, "indicator_id": "IN-25", "proposed_anchor": "high",
              "tag": "FACT", "why": "BRSR turnover 59.28% (high attrition)"},
             {**CELL, "source_id": "SRC-001", "page_no": 2, "indicator_id": "IN-25", "value": "59.82%",
              "proposed_anchor": "high", "tag": "FACT", "why": "wrong value — must be rejected"}]
    (tmp_path / "b.json").write_text(json.dumps(batch))
    p = R("add_card.py", "--run", d, "--batch", tmp_path / "b.json")
    assert p.returncode == 0, p.stdout + p.stderr
    cards = C.Run(d).cards()
    assert [c["verified"] for c in cards] == [True, False]
    assert cards[0]["evidence_kind"] == "table_cell" and cards[0]["verified_by"] == "table_parser"
    assert cards[0]["quote"] == "Table: Turnover rate for permanent employees and workers → Permanent Employees / FY 2025-26 = 59.28%"
    assert R("apply_review.py", "--run", d, "--make-cp2").returncode == 0
    p = R("apply_review.py", "--run", d, "--cp2", "--reviewer", "test", "--decide", "EV-001=accept")
    assert p.returncode == 0, p.stdout + p.stderr
    for s in ("score_miles_snow", "score_thompson", "score_structure", "score_ambidexterity", "score_kotter",
              "score_lewin", "diagnose", "select_options", "trace_check", "run_checks"):
        assert R(f"{s}.py", "--run", d).returncode in (0, 1), s
    ch = {i["id"]: i for i in json.loads((d / "checks.json").read_text())["invariants"]}
    # this mini-run deliberately skips the other required sources, so only the card/trace invariants apply
    assert not ch["required_sources"]["pass"]
    for k, inv in ch.items():
        if k != "required_sources":
            assert inv["pass"], inv
    p = R("quote_match.py", "--run", d, "--all")
    assert "EV-001 SRC-001 p2: VERIFIED" in p.stdout and "EV-002 SRC-001 p2: REJECTED" in p.stdout
    assert R("build_dashboard.py", "--run", d).returncode == 0
    html = (d / "dashboard.html").read_text()
    assert '"evidence_kind": "table_cell"' in html and '"verified_by": "table_parser"' in html
    assert "isCell" in html and "matched table text highlighted" in html
    import re
    banner = re.search(r'<div class="banner">(.*?)</div>', html).group(1)
    assert "Table Co (synthetic) is not a real company" in banner and "Company X" not in banner


def test_ambiguous_column_header_falls_back_to_proximity(pdf_pages):
    """'Total' sits under FY 2025-26 and FY 2024-25: the parser must not guess a column."""
    c = {**CELL, "table_label": "Return to work rate", "column_label": "Total", "value": "97.10%"}
    m = Q.match_cell(c, pdf_pages, 3, PDF)
    assert m["verified"] and m["verified_by"] == "proximity"
    # and the limit that follows (Q30): proximity cannot tell the year, so FY 2024-25's 96.40% also passes
    m = Q.match_cell({**c, "value": "96.40%"}, pdf_pages, 3, PDF)
    assert m["verified"] and m["verified_by"] == "proximity"
