"""Phase 4: the whole deterministic pipeline on SYNTHETIC Company X matches expected_diagnosis.json."""
import json

from conftest import ROOT, golden

EXP = json.loads((ROOT / "fixtures/company_x_synthetic/expected_diagnosis.json").read_text())


def _load(d, name):
    return json.loads((d / name).read_text())


def test_end_to_end_matches_expected(fixture_run):
    d = _load(fixture_run, "diagnosis.json")
    fr = _load(fixture_run, "framework_results.json")
    status = {r["id"]: r["status"] for r in d["rules"]}
    golden("Company X end-to-end", "fixtures/company_x_synthetic (3 PDFs, 27 hand-written cards)",
           f"{EXP['posture']}; fired {EXP['fired']}; {EXP['readiness']}; {EXP['overall_verdict']}",
           f"{d['posture']}; fired {d['fired']}; {d['readiness']}; {d['overall_verdict']}")
    assert d["posture"] == EXP["posture"]
    assert fr["miles_snow"]["posture_sum"] == EXP["posture_sum"]
    assert sorted(d["fired"]) == EXP["fired"]
    assert sorted(k for k, v in status.items() if v == "not_fired") == EXP["not_fired"]
    assert sorted(k for k, v in status.items() if v == "not_evaluable") == EXP["not_evaluable"]
    assert d["readiness"] == EXP["readiness"] and d["overall_verdict"] == EXP["overall_verdict"]
    for rid, sev in EXP["severity"].items():
        assert next(r for r in d["rules"] if r["id"] == rid)["severity"] == sev
    assert {"required": fr["thompson"]["required"], "actual": fr["thompson"]["actual"]} == EXP["thompson"]
    assert fr["structure"]["result"] == EXP["structure"]["result"]
    assert fr["structure"]["average"] == EXP["structure"]["average"]
    assert fr["structure"]["furthest_dimension"] == EXP["structure"]["furthest_dimension"]
    assert fr["ambidexterity"]["result"] == EXP["ambidexterity"]
    assert fr["kotter"]["result"] == EXP["kotter_phase"]
    lw = fr["lewin"]
    assert (lw["result"], lw["drivers_total"], lw["restraints_total"], lw["net"]) == (
        EXP["lewin"]["result"], EXP["lewin"]["drivers_total"], EXP["lewin"]["restraints_total"], EXP["lewin"]["net"])
    assert lw["largest_restraint"]["indicator_id"] == EXP["lewin"]["largest_restraint_indicator"]


def test_options_and_insufficient(fixture_run):
    o = _load(fixture_run, "options.json")
    assert {g["rule"]: [x["id"] for x in g["options"]] for g in o["by_rule"]} == EXP["options"]
    sc = _load(fixture_run, "indicator_scores.json")
    assert sorted(i for i, s in sc.items() if s["score"] == "INSUFFICIENT") == EXP["insufficient_indicators"]


def test_quote_check_expectations(fixture_run):
    keys = _load(fixture_run, "fixture_keys.json")
    cards = {c["id"]: c for c in _load(fixture_run, "cards.json")["cards"]}
    assert sorted(k for k, ev in keys.items() if not cards[ev]["verified"]) == EXP["quote_check"]["rejected_keys"]
    assert sorted(k for k, ev in keys.items() if cards[ev]["match_status"] == "page_corrected") == EXP["quote_check"]["page_corrected_keys"]


def test_checks_all_pass_and_logs(fixture_run):
    ch = _load(fixture_run, "checks.json")
    assert ch["all_pass"], [i for i in ch["invariants"] if not i["pass"]]
    audit = [json.loads(l) for l in (fixture_run / "audit.jsonl").read_text().splitlines()]
    assert {a["what"] for a in audit} >= {"CP1", "CP2", "CP1_COMPLETE", "CP2_COMPLETE"}
    log = [json.loads(l) for l in (fixture_run / "ai_log.jsonl").read_text().splitlines()]
    assert {l["step"] for l in log} <= {"fixture", "find_pages"}
    # find_pages.py only ever writes not_found entries, for pairs with 0 keyword hits (no page read)
    fp = [l for l in log if l["step"] == "find_pages"]
    assert fp and all(l["quote_match"] is None and l["pages_read"] == [] for l in fp)
    decided = [l for l in log if l.get("consultant_decision")]
    assert len(decided) == 27  # every card's log line got the CP2 (or quote-check) decision


def test_rerun_is_deterministic(fixture_run, tmp_path):
    import make_fixture_run
    d2 = make_fixture_run.build("main", runs_dir=tmp_path, quiet=True, dashboard=False)
    for f in ("indicator_scores.json", "diagnosis.json", "options.json"):
        a, b = _load(fixture_run, f), _load(d2, f)
        for x in (a, b):
            x.pop("computed_at", None)
        if f == "diagnosis.json":
            assert {k: v for k, v in a.items() if k != "computed_at"} == {k: v for k, v in b.items() if k != "computed_at"}
        else:
            assert a == b
