"""Skill 9 — apply rules R1..R8, severity modifiers and the overall verdict.

    python scripts/diagnose.py --run runs/<run_id>

Every threshold is read from config/rules.yaml and config/context_modifiers.yaml.
If any input of a rule is INSUFFICIENT the rule is 'not_evaluable' (never 'not_fired').
"""
import common as C

FRAMEWORKS = ["miles_snow", "thompson", "structure", "ambidexterity", "kotter", "lewin"]


def _ins(v):
    return v is None or v == C.INSUFFICIENT


def _fw_input(fr, key, field, label=None, ids=None):
    f = fr.get(key) or {}
    v = f.get(field)
    return {"ref": f"{key}.{field}", "label": label or f"{key}.{field}", "value": None if _ins(v) else v,
            "framework": key, "indicator_ids": ids if ids is not None else list(f.get("indicators_used", [])),
            "confidence": f.get("confidence", "Insufficient")}


def _ind_input(scores, iid):
    s = scores.get(iid) or {"score": C.INSUFFICIENT, "confidence": "Insufficient"}
    return {"ref": iid, "label": f"{iid} {C.indicators()[iid]['name']}", "value": None if _ins(s["score"]) else s["score"],
            "framework": None, "indicator_ids": [iid], "confidence": s["confidence"]}


def turbulence(sector: str) -> str:
    st = C.context_modifiers()["sector_turbulence"]
    s = (sector or "").lower()
    if s in st.get("high", []):
        return "high"
    if s in st.get("low", []):
        return "low"
    return "medium"


def severity(meta: dict, inputs: list) -> tuple[str, str]:
    sv = C.rules()["severity"]
    adj_cfg = C.context_modifiers()["severity_adjustment"]
    levels = sv["levels"]
    idx = levels.index(sv["base"])
    parts = [f"base {sv['base']}"]
    turb = turbulence(meta.get("sector"))
    for name, key in (("sector_turbulence", turb), ("size", meta.get("size")), ("ownership", meta.get("ownership"))):
        a = int(adj_cfg.get(name, {}).get(key, 0) or 0)
        if a:
            idx += a
            label = f"{turb}-turbulence sector ({meta.get('sector')})" if name == "sector_turbulence" else f"{name} {key}"
            parts.append(f"{a:+d} {label}")
    idx = max(0, min(idx, len(levels) - 1))
    sev = levels[idx]
    parts.append(f"→ {sev}")
    weakest = C.weakest([i["confidence"] for i in inputs])
    cap = sv["cap_if_weakest_confidence"].get(weakest)
    if cap and levels.index(sev) > levels.index(cap):
        sev = cap
        parts.append(f"; weakest input confidence {weakest} → capped at {cap}")
    else:
        parts.append(f"; weakest input confidence {weakest} (no cap)")
    return sev, " ".join(parts)


def evaluate(fr: dict, scores: dict, meta: dict) -> dict:
    R = C.rules()["rules"]
    ms = fr.get("miles_snow") or {}
    posture = ms.get("result")
    out = []

    def rule(rid, inputs, cond, cond_text):
        r = {"id": rid, "verdict": R[rid]["verdict"], "condition": cond_text, "inputs": inputs,
             "severity": None, "severity_working": None}
        missing = [i["label"] for i in inputs if i["value"] is None]
        if posture == "Reactor":
            r.update(status="not_evaluable", reason="Reactor posture: design not analysed")
        elif missing:
            r.update(status="not_evaluable", reason="INSUFFICIENT input(s): " + "; ".join(missing))
        else:
            fired = bool(cond(*[i["value"] for i in inputs]))
            r.update(status="fired" if fired else "not_fired",
                     reason=("condition met: " if fired else "condition not met: ")
                     + ", ".join(f"{i['label']}={i['value']}" for i in inputs))
            if fired:
                r["severity"], r["severity_working"] = severity(meta, inputs)
                r["weakest_confidence"] = C.weakest([i["confidence"] for i in inputs])
        out.append(r)

    st = fr.get("structure") or {}
    dims = st.get("dimensions") or {}
    dmap = C.rules()["frameworks"]["structure"]["dimensions"]

    def dim_input(name):
        iid = dmap[name]
        s = scores.get(iid) or {"confidence": "Insufficient"}
        return {"ref": f"structure.dimensions.{name}", "label": f"{name} ({iid})", "value": dims.get(name),
                "framework": "structure", "indicator_ids": [iid], "confidence": s.get("confidence", "Insufficient")}

    p_in = _fw_input(fr, "miles_snow", "result", "posture")
    # R1
    r1 = R["R1"]
    rule("R1", [p_in, dim_input("centralisation"), dim_input("formalisation")],
         lambda p, c, f: p == r1["posture"] and c == r1["centralisation"] and f == r1["formalisation"],
         "Prospector AND centralisation = 3 AND formalisation = 3")
    # R2
    r2 = R["R2"]
    th = fr.get("thompson") or {}
    req_in = _fw_input(fr, "thompson", "required", "required coordination", ["IN-05"])
    act_in = _fw_input(fr, "thompson", "actual", "actual coordination",
                       [i for i in th.get("indicators_used", []) if i != "IN-05"])
    req_in["confidence"] = (scores.get("IN-05") or {}).get("confidence", "Insufficient")
    act_in["confidence"] = C.framework_conf(scores, act_in["indicator_ids"])
    rule("R2", [req_in, act_in], lambda q, a: q == r2["required"] and a <= r2["actual_max"],
         "required coordination 3 AND actual ≤ 2")
    # R3
    r3 = R["R3"]
    rule("R3", [p_in, _fw_input(fr, "ambidexterity", "result", "ambidexterity")],
         lambda p, a: p == r3["posture"] and a in r3["ambidexterity_in"],
         "Analyzer AND ambidexterity ∈ {Contextual, None}")
    # R4
    r4 = R["R4"]
    kstages = C.rules()["frameworks"]["kotter"]["stages"]
    e_ids = [kstages[s] for s in r4["early_stages"] if kstages[s]]
    l_ids = [kstages[s] for s in r4["late_stages"] if kstages[s]]
    e_in = _fw_input(fr, "kotter", "avg_S1_S3", "avg(S1–S3)", [i for i in e_ids if C.val(scores, i) is not None])
    l_in = _fw_input(fr, "kotter", "avg_S6_S8", "avg(S6–S8)", [i for i in l_ids if C.val(scores, i) is not None])
    e_in["confidence"] = C.framework_conf(scores, e_in["indicator_ids"])
    l_in["confidence"] = C.framework_conf(scores, l_in["indicator_ids"])
    rule("R4", [e_in, l_in], lambda e, l: e >= r4["early_min"] and l < r4["late_below"],
         "avg(S1–S3) ≥ 1.5 AND avg(S6–S8) < 0.5")
    # R5
    r5 = R["R5"]
    rule("R5", [_fw_input(fr, "lewin", "net", "Lewin net")], lambda n: n <= r5["net_max"], "Lewin net ≤ −2")
    # R6
    r6 = R["R6"]
    sp = r6["spend_any_eq_2"]
    nsc = r6["no_structural_change_max"]
    r6_inputs = [p_in] + [_ind_input(scores, i) for i in sp] + [_fw_input(fr, "structure", "result", "structure class")] \
        + [_ind_input(scores, i) for i in nsc]
    rule("R6", r6_inputs,
         lambda p, *rest: (p in r6["postures"] and any(x == 2 for x in rest[:len(sp)])
                           and rest[len(sp)] in r6["structure_in"]
                           and all(x <= nsc[i] for x, i in zip(rest[len(sp) + 1:], nsc))),
         "posture ∈ {Prospector, Analyzer} AND (IN-15 = 2 OR IN-02 = 2) AND structure ∈ {mixed, mechanistic} AND IN-06 ≤ 1 AND IN-07 ≤ 1")
    # R7
    r7 = R["R7"]
    act_ids = [i for i in r7["action_indicators"] if C.val(scores, i) is not None]
    mean = C.round1(sum(C.val(scores, i) for i in act_ids) / len(act_ids)) if act_ids else None
    mean_in = {"ref": "R7.action_mean", "label": "mean of scored (" + ", ".join(r7["action_indicators"]) + ")",
               "value": mean, "framework": None, "indicator_ids": act_ids,
               "confidence": C.framework_conf(scores, act_ids),
               "working": " + ".join(f"{i}={C.val(scores, i)}" for i in act_ids) + (f" / {len(act_ids)} = {mean}" if act_ids else "")}
    ps_in = _fw_input(fr, "miles_snow", "posture_sum", "posture_sum",
                      C.rules()["frameworks"]["miles_snow"]["posture_sum"])
    rule("R7", [ps_in, mean_in], lambda s, m: s >= r7["posture_sum_min"] and m < r7["action_mean_below"],
         "posture_sum ≥ 4 AND mean of scored (IN-06, 07, 08, 21, 22) < 1.0")
    # R8 — tension, never counted in the verdict
    conflicts = [i for i, s in sorted(scores.items()) if s.get("conflict")]
    out.append({"id": "R8", "verdict": R["R8"]["verdict"], "condition": "any indicator with conflict = true",
                "status": "fired" if conflicts else "not_fired",
                "reason": ("conflicting cards on " + ", ".join(conflicts) + " → to the consultant") if conflicts else "no indicator has conflicting evidence",
                "inputs": [{"ref": i, "label": i, "value": scores[i]["working"], "framework": None,
                            "indicator_ids": [i], "confidence": scores[i]["confidence"]} for i in conflicts],
                "severity": None, "severity_working": "not counted in the verdict; goes to the consultant",
                "counted_in_verdict": False})

    # overall verdict
    ov = C.rules()["overall_verdict"]
    misfit_ids = C.rules()["misfit_rules"]
    misfits = [r for r in out if r["id"] in misfit_ids and r["status"] == "fired"]
    highs = [r for r in misfits if r["severity"] == "High"]
    if posture == "Reactor":
        verdict, working = ov["reactor"], "Reactor posture overrides all rules"
    elif not misfits:
        verdict, working = ov["none"], "no misfit rule fired"
    elif len(highs) >= ov["misfit_min_high"]:
        verdict, working = "Misfit", f"{len(highs)} High-severity misfits (≥ {ov['misfit_min_high']})"
    elif len(misfits) >= ov["partial_min_count"] or len(highs) == 1:
        verdict, working = "Partial misfit", f"{len(misfits)} misfit(s), {len(highs)} High"
    else:
        verdict, working = "Broad fit", f"{len(misfits)} Low/Medium misfit(s) (≤ {ov['broad_fit_max_count']}), no High"
    not_eval = [r["id"] for r in out if r["status"] == "not_evaluable"]
    working += f"; fired: {', '.join(r['id'] for r in misfits) or 'none'}"
    if not_eval:
        working += f"; not evaluable: {', '.join(not_eval)}"
    lew = fr.get("lewin") or {}
    return {"posture": posture, "posture_confidence": ms.get("confidence"),
            "readiness": lew.get("result"), "readiness_confidence": lew.get("confidence"),
            "context": {"sector": meta.get("sector"), "turbulence": turbulence(meta.get("sector")),
                        "size": meta.get("size"), "ownership": meta.get("ownership")},
            "overall_verdict": verdict, "overall_working": working,
            "fired": [r["id"] for r in misfits], "tensions": conflicts,
            "rules": out, "computed_at": C.now()}


def main():
    run, _ = C.run_arg(__doc__)
    C.require_status(run, ["SCORING", "DIAGNOSING"], "diagnose.py")
    fr = run.load("framework_results.json", {})
    missing = [k for k in FRAMEWORKS if k not in fr]
    if missing:
        print(f"REFUSED: diagnose.py needs all six framework results; missing: {', '.join(missing)}")
        raise SystemExit(2)
    d = evaluate(fr, run.load("indicator_scores.json", {}), run.meta)
    run.save("diagnosis.json", d)
    C.set_status(run, "DIAGNOSING", "diagnose.py")
    print(f"[Skill 9] Diagnosis — {run.id}")
    print(f"  posture: {d['posture']} ({d['posture_confidence']})   readiness: {d['readiness']} ({d['readiness_confidence']})")
    for r in d["rules"]:
        sev = f"  severity {r['severity']} [{r['severity_working']}]" if r.get("severity") else ""
        print(f"  {r['id']} {r['verdict']:<32} {r['status'].upper():<14} {r['reason']}{sev}")
    print(f"  OVERALL VERDICT: {d['overall_verdict']}  ({d['overall_working']})")


if __name__ == "__main__":
    main()
