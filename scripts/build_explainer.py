"""Build explainer.html ("Why it works") — the measures, the reasoning, the formulas, the options and a Q&A,
with a worked example from a finished report. Linked from the top bar next to "How it works".

    .venv/bin/python scripts/build_explainer.py                 # worked example: Trent if finished, else the newest report
    .venv/bin/python scripts/build_explainer.py --run RUN-swiggy-20261205-1

Display only. It reads config/ (rules.yaml, context_modifiers.yaml, indicator_library.csv, options_library.csv,
plain_english.yaml, explainer.yaml), the extraction prompts, evals/results_latest.json and finished run folders.
It never writes to a run folder: the worked example is re-computed in memory with the same functions the scoring
scripts use (common.score_indicator, score_*.build, diagnose.evaluate, select_options.select) and compared with what
the run stored, so the page shows whether the report can be reproduced from its accepted quotes.
"""
from __future__ import annotations

import argparse
import json
import re

import jinja2
import yaml

import brand
import common as C

OUT = C.ROOT / "explainer.html"
FW_ORDER = ["miles_snow", "thompson", "structure", "ambidexterity", "kotter", "lewin"]
FW_SHORT = {"miles_snow": "Strategy type", "thompson": "Teamwork", "structure": "Structure",
            "ambidexterity": "Home for digital", "kotter": "Progress of the change", "lewin": "Forces for and against"}
FW_THEORY = {"miles_snow": "Miles and Snow", "thompson": "Thompson", "structure": "Mechanistic vs organic",
             "ambidexterity": "Ambidexterity", "kotter": "Kotter", "lewin": "Lewin"}
DOC_NAMES = {"annual_report": "annual report", "governance_report": "corporate governance report",
             "brsr": "sustainability report (BRSR)", "remuneration_policy": "remuneration policy",
             "earnings_call": "earnings-call transcripts", "investor_deck": "investor presentation",
             "press_release": "press releases", "leadership_page": "leadership web page", "job_postings": "job postings",
             "news": "news from trusted publishers", "analyst_report": "analyst reports", "industry_report": "industry reports",
             "teaching_case": "teaching cases", "employee_reviews": "employee reviews"}
PREFERRED_EXAMPLE = "RUN-trent-20261204-1"


# ---------------------------------------------------------------------------------------------- config side

def _prompt_look_for(iid: str) -> str:
    p = C.ROOT / "skills" / "skill-2-evidence-mapping" / "prompts" / f"{iid}.md"
    if not p.exists():
        return ""
    m = re.search(r"## What to look for\n(.+?)\n\n", p.read_text(), re.S)
    return m.group(1).strip() if m else ""


def rule_indicator_map(R: dict) -> dict[str, list[str]]:
    """Which indicators feed each rule, read from rules.yaml the same way diagnose.py wires its inputs."""
    fw = R["frameworks"]
    posture = list(fw["miles_snow"]["indicators"])
    dims = fw["structure"]["dimensions"]
    kst = fw["kotter"]["stages"]
    r = R["rules"]
    amb = fw["ambidexterity"]["indicators"] + [fw["ambidexterity"]["contextual_indicator"]]
    out = {
        "R1": posture + [dims["centralisation"], dims["formalisation"]],
        "R2": [fw["thompson"]["required_from"]] + fw["thompson"]["actual_from"],
        "R3": posture + amb,
        "R4": [kst[s] for s in r["R4"]["early_stages"] + r["R4"]["late_stages"] if kst[s]],
        "R5": fw["lewin"]["indicators"],
        "R6": posture + r["R6"]["spend_any_eq_2"] + fw["structure"]["indicators"] + list(r["R6"]["no_structural_change_max"]),
        "R7": fw["miles_snow"]["posture_sum"] + r["R7"]["action_indicators"],
    }
    return {k: sorted(set(v), key=lambda i: int(i[3:])) for k, v in out.items()}


def rule_conditions(R: dict) -> dict[str, str]:
    """The condition each rule tests, written out from rules.yaml (same wording diagnose.py records)."""
    r = R["rules"]
    r6 = r["R6"]
    nsc = " AND ".join(f"{i} ≤ {v}" for i, v in r6["no_structural_change_max"].items())
    return {
        "R1": f"posture = {r['R1']['posture']} AND centralisation = {r['R1']['centralisation']} AND formalisation = {r['R1']['formalisation']} (on the 1–3 rigid scale)",
        "R2": f"required coordination = {r['R2']['required']} AND actual coordination ≤ {r['R2']['actual_max']}",
        "R3": f"posture = {r['R3']['posture']} AND home for digital ∈ {{{', '.join(r['R3']['ambidexterity_in'])}}}",
        "R4": f"average of steps {'–'.join([r['R4']['early_stages'][0], r['R4']['early_stages'][-1]])} ≥ {r['R4']['early_min']} AND average of steps {'–'.join([r['R4']['late_stages'][0], r['R4']['late_stages'][-1]])} < {r['R4']['late_below']}",
        "R5": f"Lewin net (drivers − restraints) ≤ {r['R5']['net_max']}",
        "R6": f"posture ∈ {{{', '.join(r6['postures'])}}} AND ({' = 2 OR '.join(r6['spend_any_eq_2'])} = 2) AND structure ∈ {{{', '.join(r6['structure_in'])}}} AND {nsc}",
        "R7": f"posture sum ≥ {r['R7']['posture_sum_min']} AND mean of the scored ones of ({', '.join(r['R7']['action_indicators'])}) < {r['R7']['action_mean_below']}",
        "R8": "any indicator whose quotes disagree (conflict = true)",
    }


def config_data() -> dict:
    R = C.rules()
    cm = C.context_modifiers()
    plain = yaml.safe_load((C.CONFIG / "plain_english.yaml").read_text())
    ex = yaml.safe_load((C.CONFIG / "explainer.yaml").read_text())
    lib = C.indicators()
    rmap = rule_indicator_map(R)
    conds = rule_conditions(R)
    fw = R["frameworks"]

    ind_fw = {}
    for k in FW_ORDER:
        for i in fw[k]["indicators"]:
            ind_fw.setdefault(i, []).append(k)
    ind_fw.setdefault(fw["ambidexterity"]["contextual_indicator"], []).append("ambidexterity")

    indicators = {}
    for iid, row in lib.items():
        indicators[iid] = {
            "id": iid, "name": row["name"], "plain": plain["indicators"][iid]["plain"],
            "what": plain["indicators"][iid]["what"], "scale": plain["indicators"][iid]["scale"],
            "high": row["anchor_high"], "mid": row["anchor_mid"], "low": row["anchor_low"],
            "sources": [DOC_NAMES.get(s, s.replace("_", " ")) for s in row["main_sources"]],
            "kind": row["enacted_or_claimed"], "look_for": _prompt_look_for(iid),
            "frameworks": ind_fw.get(iid, []), "rules": [r for r, ids in rmap.items() if iid in ids],
            **ex["indicators"].get(iid, {}),
        }

    frameworks = []
    for k in FW_ORDER:
        ids = list(fw[k]["indicators"])
        extra = [fw[k]["contextual_indicator"]] if k == "ambidexterity" else []
        frameworks.append({"key": k, "short": FW_SHORT[k], "theory_short": FW_THEORY[k], **ex["frameworks"][k],
                           "question": plain["frameworks"][k]["question"], "how": plain["frameworks"][k]["how"],
                           "skill": fw[k]["skill"], "ids": ids, "extra_ids": extra})

    rules = []
    opts = C.options_library()
    for rid in sorted(plain["rules"]):
        rules.append({"id": rid, "plain": plain["rules"][rid]["plain"], "what": plain["rules"][rid]["what"],
                      "verdict": R["rules"][rid]["verdict"], "condition": conds[rid], "indicators": rmap.get(rid, []),
                      "counted": rid in R["misfit_rules"],
                      "options": [o["id"] for o in opts.values() if rid in o["triggered_by"]]})

    options = []
    for oid, o in opts.items():
        options.append({**o, "fits_when_expr": R["options"]["fits_when"][oid], **ex["options"].get(oid, {})})

    turb = cm["sector_turbulence"]
    ctx = {
        "claimed": ", ".join(R["claimed_indicators"]),
        "mech_scale": ", ".join(f"{k} → {v}" for k, v in fw["structure"]["mechanistic_scale"].items()),
        "fuzzy": R["quote_match"]["fuzzy_threshold"],
        "ov": R["overall_verdict"], "sev": R["severity"],
        "turb_add": f"+{cm['severity_adjustment']['sector_turbulence']['high']} step",
        "omin": R["options"]["min"], "omax": R["options"]["max"],
        "unobservable": "; ".join(f"{u['variable'].lower()} ({u['check'].lower()})" for u in R["unobservable"]),
    }
    qa = [{"group": g["group"], "items": [{"q": it["q"], "a": jinja2.Template(it["a"]).render(**ctx)} for it in g["items"]]}
          for g in ex["qa"]]

    return {
        "R": R, "cm": cm, "turbulence": turb, "indicators": indicators, "frameworks": frameworks, "rules": rules,
        "options": options, "terms": plain["terms"], "stage_names": plain["stages"],
        "tiers": sorted({(t, dt) for dt, t in R["doc_types"].items()}), "doc_names": DOC_NAMES,
        "kotter_stage_ind": fw["kotter"]["stages"], "qa": qa, "evals": eval_rows(),
    }


def eval_rows() -> list[dict]:
    p = C.ROOT / "evals" / "results_latest.json"
    if not p.exists():
        return []
    d = json.loads(p.read_text())
    return [{"id": e.get("id"), "name": e.get("name"), "target": e.get("target"), "actual": e.get("actual"),
             "pass": e.get("pass")} for e in d.get("results", [])]


# ---------------------------------------------------------------------------------------------- run side

def finished_runs() -> list[C.Run]:
    out = []
    for p in sorted(C.RUNS.glob("*/run.json")):
        m = json.loads(p.read_text())
        if m.get("status") == "REPORT_READY" and not m.get("synthetic") and "synthetic" not in p.parent.name:
            out.append(C.Run(p.parent))
    return out


def pick_example(runs: list[C.Run], wanted: str | None) -> C.Run | None:
    if wanted:
        return next((r for r in runs if r.dir.name == wanted), None) or C.Run(wanted)
    by = {r.dir.name: r for r in runs}
    if PREFERRED_EXAMPLE in by:
        return by[PREFERRED_EXAMPLE]
    fired = [r for r in runs if (r.load("diagnosis.json") or {}).get("fired")]
    return (fired or runs or [None])[-1]


def recompute(run: C.Run) -> dict:
    """Re-run every formula in memory on the run's stored, accepted quotes. Writes nothing."""
    import diagnose
    import score_ambidexterity
    import score_kotter
    import score_lewin
    import score_miles_snow
    import score_structure
    import score_thompson
    import select_options

    cards, sidx = run.cards(), C.source_index(run)
    scores = {}
    for iid in C.indicators():
        js = C.job_sample_score(run) if iid == C.JOB_SAMPLE_INDICATOR else None
        scores[iid] = js or C.score_indicator(iid, cards, sidx)
    fr = {"miles_snow": score_miles_snow.build(scores)}
    fr["thompson"] = score_thompson.build(scores)
    fr["structure"] = score_structure.build(scores, fr)
    fr["ambidexterity"] = score_ambidexterity.build(scores)
    fr["kotter"] = score_kotter.build(scores)
    fr["lewin"] = score_lewin.build(scores, forces=score_lewin.forces_from_cards(cards, sidx))
    diag = diagnose.evaluate(fr, scores, run.meta)
    opts = select_options.select(diag, fr, scores, run.meta)

    st_scores = run.load("indicator_scores.json", {})
    st_fr = run.load("framework_results.json", {})
    st_diag = run.load("diagnosis.json", {})
    st_opts = run.load("options.json", {"by_rule": []})
    diffs = []
    for iid, s in scores.items():
        o = st_scores.get(iid) or {}
        for f in ("score", "confidence", "conflict"):
            if o.get(f) != s.get(f):
                diffs.append(f"{iid} {f}: stored {o.get(f)!r}, recomputed {s.get(f)!r}")
    for k in FW_ORDER:
        for f in ("result", "confidence"):
            if (st_fr.get(k) or {}).get(f) != fr[k].get(f):
                diffs.append(f"{FW_SHORT[k]} {f}: stored {(st_fr.get(k) or {}).get(f)!r}, recomputed {fr[k].get(f)!r}")
    st_status = {r["id"]: (r["status"], r.get("severity")) for r in st_diag.get("rules", [])}
    for r in diag["rules"]:
        if st_status.get(r["id"]) != (r["status"], r.get("severity")):
            diffs.append(f"{r['id']}: stored {st_status.get(r['id'])}, recomputed {(r['status'], r.get('severity'))}")
    if st_diag.get("overall_verdict") != diag["overall_verdict"]:
        diffs.append(f"overall verdict: stored {st_diag.get('overall_verdict')!r}, recomputed {diag['overall_verdict']!r}")
    so = sorted((g["rule"], o["id"]) for g in st_opts["by_rule"] for o in g["options"])
    no = sorted((g["rule"], o["id"]) for g in opts for o in g["options"])
    if so != no:
        diffs.append(f"options: stored {so}, recomputed {no}")
    return {"checked": 26 + len(FW_ORDER) + len(diag["rules"]) + 2, "diffs": diffs,
            "verdict": diag["overall_verdict"]}


def example_data(run: C.Run, cfg: dict) -> dict:
    meta = run.meta
    sources = run.sources()
    sidx = {s["id"]: s for s in sources}
    cards = run.cards()
    scores = run.load("indicator_scores.json", {})
    fr = run.load("framework_results.json", {})
    diag = run.load("diagnosis.json", {})
    opts = run.load("options.json", {"by_rule": []})
    import diagnose
    lew = fr.get("lewin") or {}
    try:
        rc = recompute(run)
    except Exception as e:                     # the explainer must never break because one run is odd
        rc = {"checked": 0, "diffs": [f"could not re-compute: {e}"], "verdict": None}
    used = [c for c in cards if c.get("verified") and c.get("cp2") in ("accepted", "retagged")]
    return {
        "id": run.dir.name, "company": meta.get("company"), "sector": meta.get("sector"), "size": meta.get("size"),
        "ownership": meta.get("ownership"), "turbulence": diagnose.turbulence(meta.get("sector")),
        "sources": sources, "sidx": sidx,
        "cards": [{**c, "anchor": C.effective_anchor(c), "etag": C.effective_tag(c),
                   "tier": sidx.get(c["source_id"], {}).get("tier")} for c in used],
        "n_cards_all": len(cards), "scores": scores, "fr": fr, "diag": diag, "options": opts["by_rule"],
        "forces": lew.get("forces") or [], "largest": lew.get("largest_restraint"), "recompute": rc,
        "dashboard": f"runs/{run.dir.name}/dashboard.html",
        "reason_codes": sorted({i for r in diag.get("rules", []) for i in re.findall(r"IN-\d\d", r.get("reason", ""))},
                               key=lambda i: int(i[3:])),
    }


def dataset(runs: list[C.Run]) -> dict:
    cols = []
    for r in runs:
        m, d = r.meta, r.load("diagnosis.json", {})
        s = r.load("indicator_scores.json", {})
        cards = r.cards()
        cols.append({"id": r.dir.name, "company": m.get("company"), "sector": m.get("sector"),
                     "posture": d.get("posture"), "readiness": d.get("readiness"), "verdict": d.get("overall_verdict"),
                     "fired": d.get("fired", []),
                     "not_eval": [x["id"] for x in d.get("rules", []) if x["status"] == "not_evaluable"],
                     "present": sum(1 for x in r.sources() if x.get("status") == "PRESENT"),
                     "missing": sum(1 for x in r.sources() if x.get("status") == "MISSING"),
                     "accepted": sum(1 for c in cards if c.get("verified") and c.get("cp2") in ("accepted", "retagged")),
                     "scores": {i: (v.get("score"), v.get("confidence"), v.get("conflict")) for i, v in s.items()}})
    return {"cols": cols}


# ---------------------------------------------------------------------------------------------- page

def data(example: str | None = None) -> dict:
    cfg = config_data()
    runs = finished_runs()
    ex = pick_example(runs, example)
    d = {**cfg, "example": example_data(ex, cfg) if ex else None, "dataset": dataset(runs), "built_at": C.now()}
    return brand.neutral_data(d)


def render(d: dict) -> str:
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(str(C.ROOT / "templates")), autoescape=True)
    return brand.neutral(env.get_template("explainer.html.j2").render(**d))


def build(out=OUT, example: str | None = None) -> dict:
    page = render(data(example))
    tmp = out.with_suffix(".html.tmp")
    tmp.write_text(page)
    tmp.replace(out)
    return {"path": out}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", help="run id for the worked example (default: Trent if finished, else the newest report)")
    a = ap.parse_args()
    r = build(example=a.run)
    print(f"Wrote {r['path']}")


if __name__ == "__main__":
    main()
