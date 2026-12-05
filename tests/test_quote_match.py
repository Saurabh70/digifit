"""quote_match.py: exact, normalised, fuzzy-with-guards, page correction, rejection."""
import json

import common as C
import quote_match as Q
from fixture_utils import run_script

PAGES = {
    1: "Intro page. Nothing here.",
    2: "The Bank’s digital lending journey brings together the credit, risk, tech-\nnology and product functions.\n"
       "Digital channels sourced 18% of retail loans in FY2025-26. The CTO is not a member of the Executive Committee.",
    3: "Parts of the core banking system date from 2009.",
    5: "Far away page with the sentence: we launched one platform this year.",
}


def m(q, p):
    return Q.match(q, PAGES, p)


def test_exact_and_normalisation():
    assert m("Digital channels sourced 18% of retail loans in FY2025-26.", 2)["status"] == "exact"
    # curly quote, hyphenation across a line break, extra whitespace
    r = m("The Bank's digital lending journey brings   together the credit, risk, technology and product functions.", 2)
    assert r["verified"] and r["status"] == "exact"


def test_fuzzy_small_difference_passes():
    r = m("Digital channels sourced 18% of retail loans in FY2025-26 .", 2)   # stray space before the full stop
    assert r["verified"]


def test_changed_number_rejected():
    r = m("Digital channels sourced 28% of retail loans in FY2025-26.", 2)
    assert not r["verified"] and r["status"] == "rejected"


def test_removed_negation_rejected():
    r = m("The CTO is a member of the Executive Committee.", 2)
    assert not r["verified"]


def test_changed_word_rejected():
    r = m("Digital channels sourced 18% of retail deposits in FY2025-26.", 2)
    assert not r["verified"]


def test_page_correction_plus_minus_one():
    r = m("Parts of the core banking system date from 2009.", 2)
    assert r["verified"] and r["status"] == "page_corrected" and r["page_no"] == 3 and r["page_corrected_from"] == 2


def test_wrong_page_beyond_one_rejected():
    r = m("we launched one platform this year.", 2)
    assert not r["verified"]


def test_short_and_missing_page():
    assert not m("18%", 2)["verified"]
    assert "does not exist" in m("Parts of the core banking system date from 2009.", 9)["reason"]


def test_fixture_planted_fake_rejected_and_kept(fixture_run):
    run = C.Run(fixture_run)
    keys = json.loads((fixture_run / "fixture_keys.json").read_text())
    fake = next(c for c in run.cards() if c["id"] == keys["K26"])
    assert fake["verified"] is False and fake["cp2"] == "rejected"
    corrected = next(c for c in run.cards() if c["id"] == keys["K24"])
    assert corrected["match_status"] == "page_corrected" and corrected["page_no"] == 2


def test_edited_rejected_quote_refused(fresh_copy):
    run = C.Run(fresh_copy)
    meta = run.meta
    meta["status"] = "EXTRACTING"
    run.save_meta(meta)
    item = {"source_id": "SRC-001", "page_no": 3, "indicator_id": "IN-06", "proposed_anchor": "high", "tag": "FACT",
            "why": "retry", "quote": "The Bank has staffed eleven cross-functional digital squads with 140 engineers."}
    import add_card
    r = add_card.add(run, item, "test")
    assert r["status"] == "refused" and "rejected quote" in r["reason"]


def test_cli_recheck(fixture_run):
    p = run_script("quote_match.py", "--run", fixture_run, "--all")
    assert p.returncode == 0 and "REJECTED" in p.stdout and "VERIFIED" in p.stdout
