"""Follow-up change 4: text extraction quality guard and normalisation (ligatures, soft hyphens, ₹, Indian numbers)."""
import csv
import json
import pathlib
import sys

import pymupdf
import pytest

from conftest import ROOT
from fixture_utils import run_script as R

sys.path.insert(0, str(ROOT / "scripts"))
import common as C  # noqa: E402
import extract_pages  # noqa: E402
import quote_match  # noqa: E402

GEORGIA = pathlib.Path("/System/Library/Fonts/Supplemental/Georgia.ttf")   # has the ﬁ / ﬃ ligature glyphs
LONG = ("SYNTHETIC page. The company continued its digital transformation programme across stores, "
        "supply chain and the customer app during the year under review.")


def new_run(tmp_path, rid):
    p = R("new_run.py", "--company", "Quality Co (synthetic)", "--sector", "retail", "--size", "large",
          "--ownership", "private", "--synthetic", "--runs-dir", tmp_path, "--run-id", rid)
    assert p.returncode == 0, p.stdout + p.stderr
    return tmp_path / rid


def log_and_extract(d, pdf, title="Annual report (SYNTHETIC)"):
    p = R("log_source.py", "--run", d, "--file", pdf, "--title", title, "--doc-type", "annual_report",
          "--fy", "FY2025-26", "--url", "synthetic://quality-co/ar.pdf")
    assert p.returncode == 0, p.stdout + p.stderr
    p = R("extract_pages.py", "--run", d, "--all")
    assert p.returncode == 0, p.stdout + p.stderr
    return p.stdout


def image_page(doc):
    page = doc.new_page()
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 40), 0)
    pix.clear_with(200)
    page.insert_image(pymupdf.Rect(72, 72, 520, 760), pixmap=pix)
    return page


def build_pdf(path, kinds):
    """kinds: 'text' | 'image' (image only, no text) | 'image+text' | 'blank' | 'image+short'."""
    doc = pymupdf.open()
    for k in kinds:
        if k == "text":
            doc.new_page().insert_textbox(pymupdf.Rect(72, 72, 520, 400), LONG, fontname="helv")
        elif k == "image":
            image_page(doc)
        elif k == "image+text":
            image_page(doc).insert_textbox(pymupdf.Rect(72, 40, 520, 300), LONG, fontname="helv")
        elif k == "image+short":
            image_page(doc).insert_text((72, 60), "Figure 3", fontname="helv")
        elif k == "blank":
            doc.new_page()
    doc.save(path)
    return path


# ---------------------------------------------------------------- image-only pages

def test_image_only_page_flagged(tmp_path):
    pdf = build_pdf(tmp_path / "scan.pdf", ["text", "image", "image+short", "image+text", "blank"])
    d = new_run(tmp_path, "RUN-tq-scan")
    out = log_and_extract(d, pdf)
    (s,) = json.loads((d / "sources.json").read_text())
    tq = s["text_quality"]
    # p2 image only, p3 image + 8 chars → flagged; p4 image + long text → not; p5 blank with no image → not
    assert tq["flagged_pages"] == [2, 3] and tq["pages"] == 5 and tq["share"] == 0.4
    assert s["low_text_quality"] is True
    assert "WARNING low_text_quality: scanned/image PDF – evidence may be missed (2 of 5 pages image-only: 2, 3)" in out
    p = R("apply_review.py", "--run", d, "--make-cp1")
    assert "WARNING SRC-001: scanned/image PDF – evidence may be missed (2 of 5 pages image-only: 2, 3)" in p.stdout
    (row,) = list(csv.DictReader(open(d / "cp1_review.csv")))
    assert row["text_quality_warning"].startswith("scanned/image PDF – evidence may be missed")


def test_threshold_is_more_than_20_percent(tmp_path):
    pdf = build_pdf(tmp_path / "ok.pdf", ["text", "image", "text", "image+text", "text"])   # 1 of 5 = 20%
    d = new_run(tmp_path, "RUN-tq-ok")
    out = log_and_extract(d, pdf)
    (s,) = json.loads((d / "sources.json").read_text())
    assert s["text_quality"]["flagged_pages"] == [2] and s["low_text_quality"] is False
    assert "WARNING" not in out and "1 image-only page(s) (2; below the 20% source threshold)" in out
    p = R("apply_review.py", "--run", d, "--make-cp1")
    assert "WARNING" not in p.stdout
    (row,) = list(csv.DictReader(open(d / "cp1_review.csv")))
    assert row["text_quality_warning"] == ""


def test_text_quality_rule_unit():
    tq = extract_pages.text_quality([(1, "x" * 49, 1), (2, "x" * 50, 1), (3, "", 0), (4, "   ", 2)])
    assert tq["flagged_pages"] == [1, 4] and tq["share"] == 0.5 and tq["low_text_quality"]
    assert extract_pages.text_quality([(1, "", 0)] * 10)["flagged"] == 0     # no image → not flagged (text sources)


# ---------------------------------------------------------------- normalisation

def test_ligature_and_soft_hyphen_quote_verifies():
    page = {4: "The ﬁnancial diﬃculties of digital trans­\nformation are behind us."}
    m = quote_match.match("The financial difficulties of digital transformation", page, 4)
    assert m["verified"] and m["status"] == "exact", m
    # a quote typed with the ligature glyph also verifies against plain text
    m = quote_match.match("The ﬁnancial diﬃculties of digital", {1: "The financial difficulties of digital x"}, 1)
    assert m["verified"] and m["status"] == "exact", m


@pytest.mark.skipif(not GEORGIA.exists(), reason="needs a font with ligature glyphs to build the PDF")
def test_ligature_quote_verifies_on_real_pdf_page(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_font(fontname="F0", fontfile=str(GEORGIA))
    page.insert_text((72, 72), "SYNTHETIC. The ﬁnancial diﬃculties of digital trans­\nformation are behind us.",
                     fontname="F0")
    doc.new_page().insert_textbox(pymupdf.Rect(72, 72, 520, 400), LONG, fontname="helv")
    doc.save(tmp_path / "lig.pdf")
    raw = pymupdf.open(tmp_path / "lig.pdf")[0].get_text()
    assert "ﬁ" in raw and "ﬃ" in raw and "­" in raw          # the PDF really carries them
    d = new_run(tmp_path, "RUN-tq-lig")
    log_and_extract(d, tmp_path / "lig.pdf")
    stored = C.Run(d).pages("SRC-001")[1]
    assert "financial difficulties of digital transformation" in stored        # cleaned page text
    m = quote_match.match("The financial difficulties of digital transformation are behind us", C.Run(d).pages("SRC-001"), 1)
    assert m["verified"] and m["status"] == "exact"
    # page targeting sees the joined word too
    import find_pages
    assert find_pages.keyword_regex("digital transformation").search(find_pages.search_text(raw))


def test_rupee_and_indian_number_formats():
    page = {7: "Revenue from operations stood at ₹ 1,23,456 crore, up 12% on last year."}
    for q in ("Revenue from operations stood at Rs. 123,456 Cr",
              "Revenue from operations stood at INR 123456 crores",
              "revenue from operations stood at ₹1,23,456 crore"):
        m = quote_match.match(q, page, 7)
        assert m["verified"] and m["status"] == "exact", (q, m)
    for q in ("Revenue from operations stood at Rs. 123,465 crore",      # digits changed
              "Revenue from operations stood at Rs. 1,23,456 lakh"):     # unit changed
        assert not quote_match.match(q, page, 7)["verified"], q
    assert quote_match.normalise("5 lakhs, 3 lacs") == "5 lakh, 3 lakh"


def test_list_commas_and_words_are_not_merged():
    assert quote_match.normalise("phases 2,3 and 4") == "phases 2,3 and 4"
    assert quote_match.normalise("RSVP to Mrs. Rao; cr7") == "rsvp to mrs. rao; cr7"
    assert not quote_match.match("we completed phases 23 and 4 this year", {1: "we completed phases 2,3 and 4 this year"}, 1)["verified"]


def test_table_cell_value_in_indian_format():
    card = {"evidence_kind": "table_cell", "table_label": "Financial highlights", "row_label": "Revenue from operations",
            "column_label": "FY 2025-26", "value": "123,456"}
    m = quote_match.match_cell(card, {3: "Financial highlights\nRevenue from operations  ₹ 1,23,456  1,10,200"}, 3)
    assert m["verified"] and m["verified_by"] == "proximity", m
    assert not quote_match.match_cell({**card, "value": "110,201"},
                                      {3: "Financial highlights\nRevenue from operations  ₹ 1,23,456  1,10,200"}, 3)["verified"]
