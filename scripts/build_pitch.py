"""Build pitch.html ("Pitch") — a five-slide interactive deck that pitches DigiFit, with Miss Nancy explaining
each slide: the idea, the skills, the six frameworks, the scoring with a worked example, and the evals.
Linked from the top bar next to "Why it works".

    .venv/bin/python scripts/build_pitch.py                      # example: Eternal if finished, else as "Why it works" picks
    .venv/bin/python scripts/build_pitch.py --run RUN-trent-20261204-1

Display only. It reads config/, skills/*/SKILL.md, evals/results_latest.json and finished run folders, and
never writes to a run folder. Every number on the slides comes from those files.
"""
from __future__ import annotations

import argparse
import json
import re

import jinja2

import brand
import build_explainer as X
import common as C

OUT = C.ROOT / "pitch.html"
PREFERRED = "RUN-eternal-20261209-2"

FRAMEWORKS = [
    ("miles_snow", "Miles & Snow", "Strategy type", "What does the strategy demand?",
     "Reads what the company says about digital: targets, new products, how it frames digital and who owns it. "
     "The total places it as a Prospector (explores), Analyzer (protects the core and builds new), Defender (protects) or Reactor (no clear line).",
     "#6a3df0"),
    ("thompson", "Thompson", "Teamwork", "Does coordination match the work?",
     "Counts how many functions each flagship initiative needs (the coordination it requires) and compares that with what the company "
     "actually uses: cross-functional teams, integrator roles and shared KPIs.", "#3aa7e0"),
    ("structure", "Mechanistic vs organic", "Structure", "Does the structure fit the strategy?",
     "Rates centralisation, formal rules, layers, flexible roles and how close digital sits to the CEO on a rigid-to-flexible scale, "
     "then compares the average with what the strategy type needs.", "#20b38a"),
    ("ambidexterity", "Ambidexterity", "Home for digital", "How is digital housed?",
     "Checks for a separate digital unit with its own budget (structural), digital woven into the core (integrated), "
     "or digital targets in leaders' pay (contextual). None of these means no clear model.", "#e8457b"),
    ("kotter", "Kotter", "Progress of the change", "Is the change being carried out?",
     "Maps evidence to Kotter's eight steps, from urgency and a guiding team to reported results and pay, and finds the current phase: "
     "unfreeze, change or refreeze.", "#f08a24"),
    ("lewin", "Lewin", "Forces for and against", "What pushes for and against the change?",
     "Adds up driving forces (competition, regulation) and restraining forces (workforce, skills, old systems), weighted by strength. "
     "Net forces give readiness: High, Moderate or Low.", "#d64545"),
]

RULES_PLAIN = {
    "R1": "The structure is too rigid for an exploring strategy",
    "R2": "The work needs more coordination than the company uses",
    "R3": "A strategy that runs old and new together has no clear model for it",
    "R4": "Early change steps are done, later ones are missing",
    "R5": "Forces against change outweigh forces for it",
    "R6": "Technology money is spent, but teams and roles stay the same",
    "R7": "Big digital talk, little digital action",
    "R8": "Evidence cards disagree, so the consultant decides",
}

EVAL_PLAIN = {
    1: "Every accepted quote is checked again word for word, and planted fake quotes must be caught.",
    2: "Team members tag sample cards by hand; agreement with the tool is measured.",
    3: "The same evidence must give the same scores every time.",
    4: "On a test company with a known answer, exactly the expected rules must fire.",
    5: "Weak, contradictory or buzzword-only evidence must lower confidence, never raise it.",
    6: "Every fired rule must trace back to accepted quotes and source pages.",
    7: "Every required source is found, or logged as missing with a reason.",
}


def skills() -> list[dict]:
    out = []
    for p in sorted((C.ROOT / "skills").glob("*/SKILL.md")):
        m = re.search(r"^description:\s*(.+)$", p.read_text(), re.M)
        desc = (m.group(1) if m else "").strip()
        num = re.match(r"skill-(\d+)", p.parent.name)
        desc = re.sub(r"^DigiFit Skill \d+[.\s—-]*", "", desc)
        desc = re.sub(r"\s*Calls scripts/\S+ and reports its output; never computes the result itself\.", "", desc)
        desc = re.sub(r"\s*Scripts only\.?", "", desc)
        desc = re.sub(r"\bR1-R8\b", "the eight misfit rules", desc)
        desc = re.sub(r"\bCP1\b", "checkpoint 1", desc)
        desc = re.sub(r"\bCP2\b", "checkpoint 2", desc)
        who = "ai" if p.parent.name in ("skill-1-sourcing", "skill-2-evidence-mapping") else "script"
        if p.parent.name == "digifit-run":
            who = "agent"
        title = p.parent.name.replace("skill-", "").split("-", 1)
        out.append({"n": int(num.group(1)) if num else 0, "dir": p.parent.name, "who": who,
                    "title": "Master agent" if not num else title[1].replace("-", " ").title().replace("Miles Snow", "Miles & Snow"),
                    "desc": desc})
    return sorted(out, key=lambda s: s["n"])


def example(run: C.Run | None) -> dict | None:
    if not run:
        return None
    fr = run.load("framework_results.json") or {}
    dg = run.load("diagnosis.json") or {}
    meta = run.meta
    ind = C.indicators()
    cards = run.cards()
    fws = {}
    for key, *_ in FRAMEWORKS:
        f = fr.get(key) or {}
        inputs = [{"id": i, "name": ind.get(i, {}).get("name", i),
                   "score": "?" if v in (None, C.INSUFFICIENT) else v} for i, v in (f.get("inputs") or {}).items()]
        fws[key] = {"result": f.get("result"), "confidence": f.get("confidence"), "calc": f.get("calculation", ""), "inputs": inputs}
    rules = []
    for r in dg.get("rules", []):
        rules.append({"id": r["id"], "verdict": r.get("verdict"), "status": (r.get("status") or "").upper(), "severity": r.get("severity"),
                      "plain": RULES_PLAIN.get(r["id"], "")})
    names = {r["id"]: r["verdict"] for r in rules}
    ms, lw = fr.get("miles_snow", {}), fr.get("lewin", {})
    return {"run_id": run.dir.name, "company": meta.get("company"), "fws": fws, "rules": rules,
            "posture": dg.get("posture"), "readiness": dg.get("readiness"), "verdict": dg.get("overall_verdict"),
            "working": re.sub(r"\bR([1-8])\b", lambda m: names.get(m.group(0), m.group(0)), dg.get("overall_working", "")),
            "fired": dg.get("fired", []),
            "sources": sum(1 for s in run.sources() if s.get("cp1") == "approved"),
            "accepted": sum(1 for c in cards if c.get("verified") and c.get("cp2") in ("accepted", "retagged")),
            "ms_calc": re.sub(r"IN-\d\d", lambda m: ind.get(m.group(0), {}).get("name", m.group(0)).lower(), ms.get("calculation", "").split(" (")[0]), "lw": lw}


def data(wanted: str | None = None) -> dict:
    runs = X.finished_runs()
    by = {r.dir.name: r for r in runs}
    ex = by.get(wanted or PREFERRED) or X.pick_example(runs, wanted)
    ev = json.loads((C.ROOT / "evals" / "results_latest.json").read_text()) if (C.ROOT / "evals" / "results_latest.json").exists() else {"results": [], "summary": {}}
    evals = [{"id": e["id"], "name": e["name"], "target": e["target"], "actual": e["actual"],
              "state": "pass" if e.get("pass") is True else ("fail" if e.get("pass") is False else "pending"),
              "plain": EVAL_PLAIN.get(e["id"], e.get("method", ""))} for e in ev.get("results", [])]
    e1 = next((e for e in ev.get("results", []) if e["id"] == 1), {})
    m = re.match(r"(\d+)/(\d+)", e1.get("actual", ""))
    d = {"skills": skills(), "frameworks": [dict(zip(("key", "theory", "short", "q", "how", "color"), f)) for f in FRAMEWORKS],
         "example": example(ex), "evals": evals, "eval_summary": ev.get("summary", {}),
         "n_reports": len(runs), "n_indicators": len(C.indicators()), "n_cards_checked": int(m.group(1)) if m else None,
         "companies": [r.meta.get("company") for r in runs], "built_at": C.now()}
    return brand.neutral_data(d)


def render(d: dict) -> str:
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(str(C.ROOT / "templates")), autoescape=True)
    env.filters["tojson_safe"] = lambda v: json.dumps(v, ensure_ascii=False).replace("</", "<\\/")
    return brand.neutral(env.get_template("pitch.html.j2").render(**d))


def build(out=OUT, example_run: str | None = None) -> dict:
    page = render(data(example_run))
    tmp = out.with_suffix(".html.tmp")
    tmp.write_text(page)
    tmp.replace(out)
    return {"path": out}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", help="run id for the worked example")
    a = ap.parse_args()
    print(f"Wrote {build(example_run=a.run)['path']}")


if __name__ == "__main__":
    main()
