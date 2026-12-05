"""Skill 8 — Lewin force field (IN-23..IN-26): drivers − restraints = readiness.

    python scripts/score_lewin.py --run runs/<run_id>
"""
import re

import common as C
from score_kotter import merge_change

FW = "lewin"


def strength(anchor: str, tier: int, quote: str) -> int:
    if anchor == "high" and int(tier) == 1 and re.search(r"\d", quote):
        return 3
    if anchor in ("high", "mid"):
        return 2
    return 1


def from_sums(drivers: int, restraints: int) -> dict:
    b = C.rules()["frameworks"][FW]["bands"]
    net = drivers - restraints
    band = "High" if net >= b["high_min"] else ("Low" if net <= b["low_max"] else "Moderate")
    return {"result": band, "drivers_total": drivers, "restraints_total": restraints, "net": net,
            "calculation": f"drivers {drivers} − restraints {restraints} = {net:+d} → {band}"}


def forces_from_cards(cards: list, sidx: dict) -> list:
    cfg = C.rules()["frameworks"][FW]
    out = []
    for iid in cfg["drivers"] + cfg["restraints"]:
        for c in C.usable_cards(cards, iid):
            if C.effective_tag(c) == "INFERENCE":
                continue
            a = C.effective_anchor(c)
            if a == "low" and not cfg["count_low_anchor_as_force"]:
                continue
            tier = int(sidx.get(c["source_id"], {}).get("tier", 9))
            out.append({"card_id": c["id"], "indicator_id": iid,
                        "side": "driver" if iid in cfg["drivers"] else "restraint",
                        "anchor": a, "tier": tier, "has_number": bool(re.search(r"\d", c["quote"])),
                        "strength": strength(a, tier, c["quote"]), "quote": c["quote"]})
    return out


def compute(forces: list, scores: dict) -> dict:
    cfg = C.rules()["frameworks"][FW]
    drv = [f for f in forces if f["side"] == "driver"]
    rst = [f for f in forces if f["side"] == "restraint"]
    drivers_ok = any(C.val(scores, i) is not None for i in cfg["drivers"])
    restraints_ok = any(C.val(scores, i) is not None for i in cfg["restraints"])
    fl = lambda fs: " + ".join(f"{f['card_id']}({f['indicator_id']})={f['strength']}" for f in fs) or "0"
    if not drivers_ok or not restraints_ok:
        side = "drivers (IN-23)" if not drivers_ok else "restraints (IN-24..26)"
        return {"result": C.INSUFFICIENT, "net": None, "forces": forces, "largest_restraint": None,
                "drivers_total": None, "restraints_total": None,
                "calculation": f"no accepted evidence for {side} → INSUFFICIENT (missing is not absent)"}
    res = from_sums(sum(f["strength"] for f in drv), sum(f["strength"] for f in rst))
    largest = sorted(rst, key=lambda f: (-f["strength"], f["tier"], f["card_id"]))[0] if rst else None
    res["calculation"] = f"drivers [{fl(drv)}] = {res['drivers_total']}; restraints [{fl(rst)}] = {res['restraints_total']}; " + res["calculation"]
    res.update({"forces": forces, "largest_restraint": largest})
    return res


def build(scores: dict, fr: dict | None = None, forces: list | None = None) -> dict:
    ids = C.rules()["frameworks"][FW]["indicators"]
    res = compute(forces or [], scores)
    res["indicators_used"] = [i for i in ids if C.val(scores, i) is not None]
    res["inputs"] = {i: scores.get(i, {}).get("score", C.INSUFFICIENT) for i in ids}
    res["confidence"] = C.framework_conf(scores, res["indicators_used"]) if res["result"] != C.INSUFFICIENT else "Insufficient"
    return res


def main():
    run, _ = C.run_arg(__doc__)
    C.require_status(run, ["SCORING"], "score_lewin.py")
    cfg = C.rules()["frameworks"][FW]
    ids = cfg["indicators"]
    scores = C.score_and_store(run, ids)
    forces = forces_from_cards(run.cards(), C.source_index(run))
    res = build(scores, forces=forces)
    C.save_framework(run, FW, res)
    print(f"[Skill 8] Lewin — {run.id}")
    C.print_indicators(scores, ids)
    for f in forces:
        print(f"    {f['side']:<9} {f['card_id']} {f['indicator_id']} anchor={f['anchor']} tier={f['tier']} number={f['has_number']} → strength {f['strength']}")
    C.print_result(FW, res)
    if res.get("largest_restraint"):
        lr = res["largest_restraint"]
        print(f"  largest restraint: {lr['card_id']} ({lr['indicator_id']}, strength {lr['strength']})")
    merge_change(run)


if __name__ == "__main__":
    main()
