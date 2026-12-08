"""Phase 6b: showcase.html contains everything that runs, read from the real files.
If a file is added to the repo but missing from the showcase (stale build), this test fails."""
import json
import re

import pytest

from conftest import ROOT
import brand                                   # the page shows neutral names and wording (no assistant/vendor names)

SC = ROOT / "showcase.html"


@pytest.fixture(scope="module")
def page():
    if not SC.exists():
        pytest.fail("showcase.html not built — run scripts/build_showcase.py")
    html = SC.read_text()
    m = re.search(r'<script type="application/json" id="data">(.*?)</script>', html, re.S)
    return html, json.loads(m.group(1).replace("<\\/", "</"))


def test_all_prompts(page):
    html, d = page
    ids = {p["id"] for p in d["prompts"]}
    for i in range(1, 27):
        assert f"IN-{i:02d}" in ids and f"openPrompt('IN-{i:02d}')" in html
    assert "OPTION-EXPLANATION" in ids and "SOURCING" in ids


def test_all_skill_md(page):
    html, d = page
    skills = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / ".claude/skills").glob("*/SKILL.md"))
    assert len(skills) == 10
    for s in skills:
        assert f'data-path="{brand.neutral(s)}"' in html
        assert brand.neutral(s) in {k["path"] for k in d["skills"]}


def test_every_script(page):
    html, d = page
    for p in (ROOT / "scripts").glob("*.py"):
        if p.name == "brand.py":
            continue                              # display-wording helper, intentionally not shown
        assert f'data-path="scripts/{p.name}"' in html, p.name
        assert p.name in d["scripts"]
        assert d["files"][f"scripts/{p.name}"]["text"] == brand.neutral(p.read_text()), f"{p.name} changed since the showcase was built"


def test_all_evals_and_invariants(page):
    html, d = page
    assert d["evals"] and sorted(r["id"] for r in d["evals"]["results"]) == [1, 2, 3, 4, 5, 6, 7]
    import run_checks
    assert [i["id"] for i in d["invariants"]] == [k for k, _ in run_checks.INVARIANTS]
    for i in d["invariants"]:
        assert i["code"].strip(), i["id"]


def test_three_mermaid_diagrams(page):
    html, _ = page
    assert len(re.findall(r'<pre class="mermaid"', html)) >= 3


def test_no_repo_file_missing(page):
    html, _ = page
    import build_showcase
    for rel in build_showcase.repo_files():
        assert f'data-path="{brand.neutral(rel)}"' in html, f"{rel} is in the repo but not in showcase.html — rebuild it"


def test_no_assistant_or_vendor_names_on_any_page():
    pages = [ROOT / "showcase.html", ROOT / "dashboard.html", ROOT / "how_it_works.html", *ROOT.glob("runs/*/dashboard.html")]
    for f in pages:
        if f.exists():
            assert not re.search(r"(?i)claude|anthropic", f.read_text()), f"{f.name} mentions an assistant or vendor name"
