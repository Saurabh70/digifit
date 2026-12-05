"""Golden tests: every worked example in the report (spec §5) with exact outputs."""
import common as C
import score_kotter
import score_lewin
import score_miles_snow
import score_structure
import score_thompson
import score_ambidexterity
import diagnose
from conftest import golden
from helpers import card, diagnose_values, rule, scores_from


def test_miles_snow_analyzer_4_1():
    v = {"IN-01": 2, "IN-02": 1, "IN-03": 1, "IN-04": 2}
    r = score_miles_snow.compute(v)
    golden("M&S §4.1", v, "sum 4 → Analyzer", f"sum {r['posture_sum']} → {r['result']}")
    assert r["posture_sum"] == 4 and r["result"] == "Analyzer"


def test_reactor():
    v = {"IN-01": 0, "IN-02": 2, "IN-03": 2, "IN-04": 0}
    r = score_miles_snow.compute(v)
    d, _, _ = diagnose_values(v)
    golden("Reactor", {"IN-01": 0, "IN-04": 0}, "Reactor, design not analysed",
           f"{r['result']}; verdict {d['overall_verdict']}; R1–R7 {sorted({x['status'] for x in d['rules'] if x['id'] != 'R8'})}")
    assert r["result"] == "Reactor"
    assert d["overall_verdict"] == "Strategy incoherence"
    for x in d["rules"]:
        if x["id"] != "R8":
            assert x["status"] == "not_evaluable" and "Reactor" in x["reason"]


def test_thompson_4_2_r2_fires():
    v = {"IN-05": 2, "IN-07": 1, "IN-06": 0, "IN-08": 0}
    r = score_thompson.compute(v)
    d, _, _ = diagnose_values(v)
    golden("Thompson §4.2", v, "required 3, actual 2, R2 fires",
           f"required {r['required']}, actual {r['actual']}, R2 {rule(d, 'R2')['status']}")
    assert (r["required"], r["actual"]) == (3, 2)
    assert rule(d, "R2")["status"] == "fired"


def test_thompson_missing_mechanism_is_not_absent():
    r = score_thompson.compute({"IN-05": 2, "IN-06": 1})
    assert r["actual"] is None and r["actual_lower_bound"] == 2
    d, _, _ = diagnose_values({"IN-05": 2, "IN-06": 1})
    assert rule(d, "R2")["status"] == "not_evaluable"


def test_structure_4_3():
    # mechanistic dims: centralisation 2, formalisation 3, hierarchy 2, role flexibility 2, digital proximity 2
    v = {"IN-10": 1, "IN-11": 0, "IN-12": 1, "IN-13": 1, "IN-09": 1}
    r = score_structure.compute(v, "Analyzer")
    golden("Structure §4.3", "dims 2, 3, 2, 2, 2 (Analyzer)", "2.2 mixed; formalisation flagged",
           f"{r['average']} {r['result']}; {r['furthest_dimension']} flagged")
    assert r["average"] == 2.2 and r["result"] == "mixed" and r["furthest_dimension"] == "formalisation"


def test_structure_too_few_dims():
    r = score_structure.compute({"IN-10": 1, "IN-11": 0}, "Analyzer")
    golden("Structure, too few dims", "2 dims", "INSUFFICIENT", r["result"])
    assert r["result"] == C.INSUFFICIENT


def test_structure_bands_and_rounding():
    assert C.round1(9 / 4) == 2.3  # half-up, not banker's
    assert score_structure.compute({"IN-10": 2, "IN-11": 2, "IN-12": 1}, None)["result"] == "organic"   # 1.3
    assert score_structure.compute({"IN-10": 0, "IN-11": 0, "IN-12": 1}, None)["result"] == "mechanistic"  # 2.7


def test_kotter_4_5():
    stages = {"S1": 2, "S2": 2, "S3": 2, "S4": 2, "S5": 1, "S6": 2, "S7": 1, "S8": 0}
    r = score_kotter.compute(stages)
    fr = {"miles_snow": {"result": "Analyzer", "confidence": "Medium", "indicators_used": []}, "kotter": {**r, "confidence": "Medium", "indicators_used": []}}
    d = diagnose.evaluate(fr, scores_from({}), {"sector": "x"})
    golden("Kotter §4.5", "S1–4 = 2, S5–7 avg 1.3, S8 = 0", "phase = change; R4 not fired; anchoring missing",
           f"phase = {r['result']}; change avg {r['phase_averages']['change']}; R4 {rule(d, 'R4')['status']}; missing {r['missing']}")
    assert r["result"] == "change"
    assert r["phase_averages"]["change"] == 1.3
    assert rule(d, "R4")["status"] == "not_fired"
    assert r["missing"] == ["S8"]


def test_kotter_s5_s7_default_insufficient():
    d, fr, _ = diagnose_values({"IN-17": 2, "IN-18": 2, "IN-19": 2, "IN-20": 2, "IN-21": 0, "IN-22": 0})
    assert fr["kotter"]["not_evidenced"] == ["S5", "S7"]
    assert rule(d, "R4")["status"] == "fired"


def test_lewin_4_6():
    r = score_lewin.from_sums(7, 6)
    golden("Lewin §4.6", "drivers 7, restraints 6", "+1 Moderate", f"{r['net']:+d} {r['result']}")
    assert r["net"] == 1 and r["result"] == "Moderate"
    assert score_lewin.from_sums(4, 6)["result"] == "Low"
    assert score_lewin.from_sums(8, 6)["result"] == "High"
    assert score_lewin.strength("high", 1, "turnover of 59.28%") == 3
    assert score_lewin.strength("high", 2, "turnover of 59.28%") == 2
    assert score_lewin.strength("mid", 1, "x") == 2
    assert score_lewin.strength("low", 1, "x") == 1


def test_inference_only():
    s = C.score_indicator("IN-06", [card("EV-001", "IN-06", "high", tag="INFERENCE")], {"SRC-001": {"tier": 1, "doc_type": "annual_report"}})
    golden("Inference only", "1 INFERENCE card", "INSUFFICIENT", s["score"])
    assert s["score"] == C.INSUFFICIENT and s["confidence"] == "Insufficient"


def test_missing_not_absent_in22():
    v = {"IN-01": 2, "IN-02": 1, "IN-03": 1, "IN-04": 2, "IN-14": 1, "IN-15": 1, "IN-16": 1}
    d, fr, scores = diagnose_values(v)
    golden("Missing ≠ absent", "no IN-22 cards", "INSUFFICIENT; rules using it not evaluable",
           f"IN-22 {scores['IN-22']['score']}; ambidexterity {fr['ambidexterity']['result']}; R3 {rule(d, 'R3')['status']}")
    assert scores["IN-22"]["score"] == C.INSUFFICIENT
    assert fr["ambidexterity"]["result"] == C.INSUFFICIENT
    assert rule(d, "R3")["status"] == "not_evaluable"
    assert "S8" in fr["kotter"]["not_evidenced"] and "S8" not in fr["kotter"]["missing"]


def test_conflict_tier1_wins_r8_fires():
    sidx = {"SRC-001": {"tier": 1, "doc_type": "annual_report"}, "SRC-009": {"tier": 3, "doc_type": "news"}}
    cards = [card("EV-001", "IN-14", "high", src="SRC-001"), card("EV-002", "IN-14", "low", tag="THIRD_PARTY_CLAIM", src="SRC-009")]
    s = C.score_indicator("IN-14", cards, sidx)
    scores = scores_from({"IN-14": 2})
    scores["IN-14"] = s
    d, _, _ = diagnose_values({"IN-14": 2}, conflicts=("IN-14",))
    golden("Conflict", "Tier 1 high vs Tier 3 low", "Tier 1 used, R8 fires",
           f"score {s['score']} (conflict={s['conflict']}); R8 {rule(d, 'R8')['status']}")
    assert s["score"] == 2 and s["conflict"] is True
    assert rule(d, "R8")["status"] == "fired" and rule(d, "R8")["counted_in_verdict"] is False


def test_confidence_ladder():
    sidx = {"A": {"tier": 1, "doc_type": "annual_report"}, "B": {"tier": 2, "doc_type": "investor_deck"},
            "C": {"tier": 1, "doc_type": "annual_report"}}
    assert C.confidence([card("1", "IN-01", "high", "FACT", "A"), card("2", "IN-01", "high", "COMPANY_CLAIM", "B")], sidx) == "High"
    assert C.confidence([card("1", "IN-01", "high", "FACT", "A"), card("2", "IN-01", "high", "FACT", "C")], sidx) == "Medium"  # same doc type
    assert C.confidence([card("1", "IN-01", "high", "FACT", "A")], sidx) == "Medium"
    assert C.confidence([card("1", "IN-01", "high", "COMPANY_CLAIM", "A"), card("2", "IN-01", "high", "COMPANY_CLAIM", "B")], sidx) == "Medium"
    assert C.confidence([card("1", "IN-01", "high", "COMPANY_CLAIM", "A")], sidx) == "Low"
    assert C.confidence([card("1", "IN-01", "high", "THIRD_PARTY_CLAIM", "A")], sidx) == "Low"


def test_ambidexterity_classes():
    assert score_ambidexterity.compute({"IN-14": 2, "IN-15": 1})["result"] == "Structural"
    assert score_ambidexterity.compute({"IN-14": 1, "IN-16": 2})["result"] == "Integrated"
    assert score_ambidexterity.compute({"IN-14": 0, "IN-16": 1, "IN-15": 0, "IN-22": 1})["result"] == "Contextual"
    assert score_ambidexterity.compute({"IN-14": 0, "IN-16": 0, "IN-15": 0, "IN-22": 0})["result"] == "None"
    assert score_ambidexterity.compute({"IN-15": 2})["result"] == C.INSUFFICIENT


def test_r1_r5_r6_r7_and_severity():
    v = {"IN-01": 2, "IN-02": 2, "IN-03": 2, "IN-04": 2,          # Prospector, sum 6
         "IN-09": 0, "IN-10": 0, "IN-11": 0, "IN-12": 0,           # mechanistic, cent=3 form=3
         "IN-06": 0, "IN-07": 0, "IN-08": 0, "IN-21": 0, "IN-22": 0, "IN-15": 2}
    forces = [{"card_id": "EV-1", "indicator_id": "IN-23", "side": "driver", "strength": 1, "tier": 1},
              {"card_id": "EV-2", "indicator_id": "IN-25", "side": "restraint", "strength": 3, "tier": 1}]
    v.update({"IN-23": 1, "IN-25": 2})
    d, fr, _ = diagnose_values(v, meta={"sector": "banking", "size": "large", "ownership": "private"}, forces=forces)
    for rid in ("R1", "R5", "R6", "R7"):
        assert rule(d, rid)["status"] == "fired", rid
    r1 = rule(d, "R1")
    assert r1["severity"] == "High" and "+1 high-turbulence sector" in r1["severity_working"]
    assert d["overall_verdict"] == "Misfit"
    # weakest confidence Low caps severity at Medium
    d2, _, _ = diagnose_values(v, meta={"sector": "banking"}, conf="Low", forces=forces)
    assert rule(d2, "R1")["severity"] == "Medium"
    assert d2["overall_verdict"] == "Partial misfit"  # 4 misfits, none High


def test_overall_verdict_bands():
    base = {"IN-01": 2, "IN-02": 1, "IN-03": 1, "IN-04": 2}     # Analyzer
    d, _, _ = diagnose_values(base)
    assert d["overall_verdict"] == "Fit" and d["fired"] == []
    d, _, _ = diagnose_values({**base, "IN-05": 2, "IN-06": 0, "IN-07": 1, "IN-08": 0, "IN-21": 2, "IN-22": 2})   # R2 Medium
    assert d["fired"] == ["R2"] and d["overall_verdict"] == "Broad fit"
    d, _, _ = diagnose_values({**base, "IN-05": 2, "IN-06": 0, "IN-07": 1, "IN-08": 0, "IN-21": 2, "IN-22": 2},
                              meta={"sector": "banking"})                                 # R2 High
    assert d["overall_verdict"] == "Partial misfit"
