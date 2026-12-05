"""Test helpers: build indicator scores / framework results from plain values
using the real scoring code paths (score_*.build, diagnose.evaluate)."""
import common as C
import diagnose
import score_ambidexterity
import score_kotter
import score_lewin
import score_miles_snow
import score_structure
import score_thompson


def scores_from(values: dict, conf: str = "Medium", conflicts: tuple = ()) -> dict:
    """values: {IN-xx: 0|1|2}; every other indicator is INSUFFICIENT."""
    out = {}
    for iid in C.indicators():
        if iid in values and values[iid] is not None:
            out[iid] = {"indicator_id": iid, "score": values[iid], "anchor": {2: "high", 1: "mid", 0: "low"}[values[iid]],
                        "confidence": conf, "conflict": iid in conflicts, "evidence_ids": [f"EV-T{iid[-2:]}"],
                        "scoring_ids": [f"EV-T{iid[-2:]}"], "sources": ["SRC-001"], "working": "test"}
        else:
            out[iid] = {"indicator_id": iid, "score": C.INSUFFICIENT, "anchor": None, "confidence": "Insufficient",
                        "conflict": False, "evidence_ids": [], "scoring_ids": [], "sources": [], "working": "test"}
    return out


def frameworks_from(scores: dict, forces=None) -> dict:
    fr = {}
    fr["miles_snow"] = score_miles_snow.build(scores)
    fr["thompson"] = score_thompson.build(scores)
    fr["structure"] = score_structure.build(scores, fr)
    fr["ambidexterity"] = score_ambidexterity.build(scores)
    fr["kotter"] = score_kotter.build(scores)
    fr["lewin"] = score_lewin.build(scores, forces=forces)
    return fr


def diagnose_values(values: dict, meta=None, conf="Medium", conflicts=(), forces=None):
    scores = scores_from(values, conf, conflicts)
    fr = frameworks_from(scores, forces)
    meta = meta or {"sector": "manufacturing", "size": "large", "ownership": "private"}
    return diagnose.evaluate(fr, scores, meta), fr, scores


def rule(d, rid):
    return next(r for r in d["rules"] if r["id"] == rid)


def card(cid, iid, anchor, tag="FACT", src="SRC-001", quote="quote text with 12 numbers"):
    return {"id": cid, "indicator_id": iid, "proposed_anchor": anchor, "tag": tag, "source_id": src,
            "quote": quote, "verified": True, "cp2": "accepted", "final_tag": None, "final_anchor": None}
