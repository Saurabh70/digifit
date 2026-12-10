"""Pitch deck (scripts/build_pitch.py → pitch.html): five slides, linked from every top bar, numbers read from
the eval results, skills and finished runs (not typed by hand), and no assistant names on the page."""
import json
import re

import build_pitch as P
from conftest import ROOT


def _page():
    return P.render(P.data())


def test_five_slides_with_nancy():
    page = _page()
    assert page.count('<section class="slide') == 5
    assert 'aria-label="Miss Nancy' in page and 'id="say"' in page


def test_lists_every_skill_framework_and_eval():
    d = P.data()
    page = P.render(d)
    skills = sorted(p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md"))
    assert sorted(s["dir"] for s in d["skills"]) == skills
    for f in P.FRAMEWORKS:
        assert f[1].replace("&", "&amp;") in page
    ev = json.loads((ROOT / "evals" / "results_latest.json").read_text())
    for e in ev["results"]:
        assert f"{e['id']}. {e['name']}" in page
    assert f"{ev['summary'].get('pass', 0)} pass" in page


def test_example_numbers_come_from_the_run():
    d = P.data()
    ex = d["example"]
    if not ex:
        return
    fr = json.loads((ROOT / "runs" / ex["run_id"] / "framework_results.json").read_text())
    assert ex["fws"]["miles_snow"]["result"] == fr["miles_snow"]["result"]
    assert ex["lw"]["net"] == fr["lewin"]["net"]


def test_linked_from_every_top_bar_and_neutral():
    for t in ["home.html.j2", "how_it_works.html.j2", "explainer.html.j2", "dashboard.html.j2", "pitch.html.j2"]:
        assert "pitch.html" in (ROOT / "templates" / t).read_text(), t
    assert not re.search(r"(?i)c[l]aude|a[n]thropic", _page())
