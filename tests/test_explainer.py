"""'Why it works' page (scripts/build_explainer.py → explainer.html): linked from every top bar, shows every indicator,
rule and option with its plain name, prints the formulas from config (not typed by hand), never writes to a run,
and re-computes the worked example from its stored quotes."""
import json
import re

import build_explainer as X
import common as C
from conftest import ROOT


def _page(tmp_path=None):
    return X.render(X.data())


def test_every_indicator_rule_and_option_is_explained():
    page = _page()
    for iid, row in C.indicators().items():
        assert iid in page and row["anchor_high"].replace("&", "&amp;") in page
    for rid in [f"R{n}" for n in range(1, 9)]:
        assert rid in page
    for oid, o in C.options_library().items():
        assert f'id="{oid}"' in page and o["name"] in page
    for k in X.FW_ORDER:
        assert f'id="fw-{k}"' in page
    for sec in ["measures", "rationale", "outcome", "options", "example", "dataset", "qa"]:
        assert f'id="{sec}"' in page


def test_formulas_come_from_config():
    R = C.rules()
    page = _page()
    for b in R["frameworks"]["miles_snow"]["bands"]:
        assert f"{b['min']}–{b['max']} → <b>{b['posture']}</b>" in page
    st = R["frameworks"]["structure"]["bands"]
    assert f"average ≤ <b>{st['organic_max']}</b>" in page and f"≥ <b>{st['mechanistic_min']}</b> → mechanistic" in page
    assert f"net ≤ <b>{R['frameworks']['lewin']['bands']['low_max']}</b>" in page
    assert f"start   = <b>{R['severity']['base']}</b>" in page
    for oid, expr in R["options"]["fits_when"].items():
        assert expr.replace("'", "&#39;") in page
    cond = X.rule_conditions(R)
    assert cond["R5"] == f"Lewin net (drivers − restraints) ≤ {R['rules']['R5']['net_max']}"


def test_rule_indicator_map_matches_diagnose_inputs():
    m = X.rule_indicator_map(C.rules())
    assert {"IN-10", "IN-11"} <= set(m["R1"]) and "IN-12" not in m["R1"]
    assert m["R2"] == ["IN-05", "IN-06", "IN-07", "IN-08"]
    assert m["R5"] == ["IN-23", "IN-24", "IN-25", "IN-26"]
    assert "IN-20" not in m["R4"] and {"IN-17", "IN-18", "IN-19", "IN-21", "IN-22"} == set(m["R4"])


def test_worked_example_reproduces_and_writes_nothing():
    runs = X.finished_runs()
    if not runs:
        return
    ex = X.pick_example(runs, None)
    before = {p: p.stat().st_mtime_ns for p in ex.dir.rglob("*") if p.is_file()}
    rc = X.recompute(ex)
    after = {p: p.stat().st_mtime_ns for p in ex.dir.rglob("*") if p.is_file()}
    assert before == after, "build_explainer must never write to a run folder"
    assert rc["verdict"] == ex.load("diagnosis.json")["overall_verdict"]
    assert rc["diffs"] == [], rc["diffs"]


def test_linked_from_every_top_bar_and_neutral():
    for t in ["home.html.j2", "how_it_works.html.j2", "explainer.html.j2"]:
        assert 'href="explainer.html"' in (ROOT / "templates" / t).read_text(), t
    assert "replace('dashboard.html', 'explainer.html')" in (ROOT / "templates" / "dashboard.html.j2").read_text()
    page = _page()
    assert not re.search(r"(?i)c[l]aude|a[n]thropic", page)
    if (ROOT / "explainer.html").exists():
        assert not re.search(r"(?i)c[l]aude|a[n]thropic", (ROOT / "explainer.html").read_text())


def test_no_bare_codes_in_tables():
    """Every indicator code in the indicator, rule and score tables sits next to its plain name."""
    page = _page()
    plain = {i: v["plain"] for i, v in X.config_data()["indicators"].items()}
    for i, name in plain.items():
        name_html = name.replace("'", "&#39;")
        assert f"<b>{name_html}</b> <span class=\"code\">{i}</span>" in page, i
