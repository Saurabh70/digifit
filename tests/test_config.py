"""Phase 1 acceptance: config and skill files are complete and consistent."""
import re

import pytest

from conftest import ROOT, golden
import common

HEADINGS = ["Purpose", "Inputs", "Outputs (file + schema)", "Indicator IDs owned", "Rubric anchors",
            "Script to call", "Confidence rule", "Failure behaviour", "Test cases"]
SKILLS = ["digifit-run", "skill-1-sourcing", "skill-2-evidence-mapping", "skill-3-miles-snow", "skill-4-thompson",
          "skill-5-structure", "skill-6-ambidexterity", "skill-7-kotter", "skill-8-lewin", "skill-9-diagnosis"]


def test_26_indicators():
    ind = common.indicators()
    assert list(ind) == [f"IN-{i:02d}" for i in range(1, 27)]
    for r in ind.values():
        assert r["anchor_high"] and r["anchor_mid"] and r["anchor_low"]
        for dt in r["main_sources"]:
            assert dt in common.rules()["doc_types"], (r["id"], dt)
    golden("Config: 26 indicators", "config/indicator_library.csv", 26, len(ind))


def test_claimed_vs_enacted():
    ind = common.indicators()
    claimed = [i for i, r in ind.items() if r["enacted_or_claimed"] == "claimed"]
    assert claimed == common.rules()["claimed_indicators"] == ["IN-01", "IN-02", "IN-03", "IN-04"]
    fw = common.rules()["frameworks"]
    for key, f in fw.items():
        for iid in f["indicators"]:
            if key == "miles_snow":
                assert iid in claimed
            else:
                assert iid not in claimed, f"claimed {iid} feeds {key}"
            assert int(ind[iid]["framework_skill"]) == f["skill"]


def test_8_options():
    opts = common.options_library()
    assert list(opts) == [f"OP-0{i}" for i in range(1, 9)]
    golden("Config: 8 options", "config/options_library.csv", 8, len(opts))
    rule_ids = set(common.rules()["rules"])
    for o in opts.values():
        assert o["triggered_by"] and set(o["triggered_by"]) <= rule_ids
        assert o["id"] in common.rules()["options"]["fits_when"]


def test_rules_reference_valid_ids():
    r = common.rules()
    ind = set(common.indicators())
    text = (ROOT / "config/rules.yaml").read_text()
    for iid in set(re.findall(r"IN-\d\d", text)):
        assert iid in ind, iid
    for k in ["R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8"]:
        assert k in r["rules"] and r["rules"][k]["verdict"]
    stages = r["frameworks"]["kotter"]["stages"]
    for s in r["rules"]["R4"]["early_stages"] + r["rules"]["R4"]["late_stages"]:
        assert s in stages
    # every indicator is owned by exactly one framework
    owned = [i for f in r["frameworks"].values() for i in f["indicators"]]
    assert sorted(owned) == sorted(ind)


@pytest.mark.parametrize("skill", SKILLS)
def test_skill_md_headings_in_order(skill):
    text = (ROOT / ".claude/skills" / skill / "SKILL.md").read_text()
    found = [h for h in re.findall(r"^## (.+)$", text, flags=re.M) if h in HEADINGS]
    assert found == HEADINGS, f"{skill}: {found}"
    if skill.startswith("skill-") and skill[6] in "3456789":
        assert "Do not compute" in text or "Scripts only" in text or "scripts only" in text.lower()


def test_26_prompts():
    p = ROOT / ".claude/skills/skill-2-evidence-mapping/prompts"
    for i in range(1, 27):
        t = (p / f"IN-{i:02d}.md").read_text()
        assert f"id: IN-{i:02d}" in t and "version:" in t and "Output format (exact)" in t


def test_claude_md():
    t = (ROOT / "CLAUDE.md").read_text()
    assert "load `.claude/skills/digifit-run/SKILL.md` and follow it exactly" in t
    assert "Never compute scores yourself. Stop at CP1 and CP2 and wait for the user." in t
