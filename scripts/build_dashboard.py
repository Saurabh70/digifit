"""Build runs/<id>/dashboard.html — one self-contained file that opens from disk (file://).

    python scripts/build_dashboard.py --run runs/<run_id>

All run data is embedded as a JSON <script> block. Inline CSS and vanilla JS; Mermaid
(cdn.jsdelivr.net) draws the diagrams when online — everything else works offline.
A verdict whose trace chain is broken is NOT shown; its reason is shown instead.
"""
import html
import json

import jinja2

import brand
import yaml

import common as C
import mdlite

FW_ORDER = ["miles_snow", "thompson", "structure", "ambidexterity", "kotter", "lewin"]
FW_NAMES = {"miles_snow": "Miles and Snow (Skill 3)", "thompson": "Thompson (Skill 4)",
            "structure": "Mechanistic / organic (Skill 5)", "ambidexterity": "Ambidexterity (Skill 6)",
            "kotter": "Kotter (Skill 7)", "lewin": "Lewin force field (Skill 8)", "change_readiness": "Change readiness (Skills 7+8 merged)"}


def pages_read_label(meta: dict) -> str:
    pr = meta.get("pages_read")
    if not pr:
        return "pages read: not recorded (run predates page targeting)"
    return f"pages read: {pr['read']} of {pr['total']} total"


def flow(run, sources, cards, notf, scores, diag, opts, checks, logs):
    present = [s for s in sources if s["status"] == "PRESENT"]
    missing = [s for s in sources if s["status"] == "MISSING"]
    approved = [s for s in present if s.get("cp1") == "approved"]
    rejected_src = [s for s in present if s.get("cp1") == "rejected"]
    verified = [c for c in cards if c["verified"]]
    acc = [c for c in cards if c.get("cp2") in ("accepted", "retagged")]
    cp2_rej = [c for c in verified if c.get("cp2") == "rejected"]
    scored = [i for i, s in scores.items() if s["score"] != C.INSUFFICIENT]
    insuff = [i for i, s in scores.items() if s["score"] == C.INSUFFICIENT]
    rules = diag.get("rules", [])
    st = lambda k: [r["id"] for r in rules if r["status"] == k]
    n_opts = sum(len(g["options"]) for g in opts.get("by_rule", []))
    n_expl = sum(1 for g in opts.get("by_rule", []) for o in g["options"] if o.get("explanation"))
    audit = run.read_jsonl("audit.jsonl")
    cp1_done = any(a["what"] == "CP1_COMPLETE" for a in audit)
    cp2_done = any(a["what"] == "CP2_COMPLETE" for a in audit)
    ok_checks = checks.get("all_pass") if checks else None
    stages = [
        ("sourcing", "Sourcing", "AI", f"{len(present)} present · {len(missing)} missing", "ok" if present else "todo", "sources"),
        ("cp1", "CP1 review", "Human", f"{len(approved)} approved · {len(rejected_src)} rejected", "ok" if cp1_done else "todo", "sources"),
        ("extract", "Extraction", "AI", f"{len(cards)} cards · {len(notf)} not found · " + pages_read_label(run.meta),
         "ok" if cards else "todo", "evidence"),
        ("quote", "Quote check", "Script", f"{len(verified)} verified · {len(cards) - len(verified)} rejected", "ok" if cards else "todo", "evidence:rejected"),
        ("cp2", "CP2 review", "Human", f"{len(acc)} accepted · {len(cp2_rej)} rejected", "ok" if cp2_done else "todo", "evidence"),
        ("skills", "Skills 3–8", "Script", f"{len(scored)} scored · {len(insuff)} insufficient", "ok" if scores else "todo", "scores"),
        ("diag", "Diagnosis", "Script", f"{len(st('fired'))} fired · {len(st('not_fired'))} not fired · {len(st('not_evaluable'))} not evaluable",
         "ok" if rules else "todo", "diagnosis"),
        ("options", "Options", "Script", f"{n_opts} options for {len(opts.get('by_rule', []))} rule(s)", "ok" if diag else "todo", "report"),
        ("expl", "Explanations", "AI", f"{n_expl}/{n_opts} written", "ok" if n_opts == n_expl else "warn", "report"),
        ("report", "Report", "Script", "checks " + ("all pass" if ok_checks else ("FAILED" if ok_checks is False else "not run")),
         "ok" if ok_checks else ("fail" if ok_checks is False else "todo"), "flow"),
    ]
    lines = ["flowchart LR"]
    for sid, name, who, count, status, _ in stages:
        lines.append(f'  {sid}["{name}<br/><small>{who}</small><br/>{count}"]:::{status}')
    ids = [s[0] for s in stages]
    lines += [f"  {a} --> {b}" for a, b in zip(ids, ids[1:])]
    lines += ["  classDef ok fill:#d8f0dd,stroke:#2e7d32,color:#111", "  classDef todo fill:#eee,stroke:#999,color:#111",
              "  classDef warn fill:#fff3cd,stroke:#b8860b,color:#111", "  classDef fail fill:#f8d7da,stroke:#b00020,color:#111"]
    return [dict(zip(["id", "name", "who", "count", "status", "go"], s)) for s in stages], "\n".join(lines)


def evidence_needed(rule, scores, sources, ind):
    """Script-generated 'Additional evidence needed' list for a misfit card."""
    out = []
    missing_types = {s["doc_type"] for s in sources if s["status"] == "MISSING"}
    for inp in rule["inputs"]:
        for iid in inp["indicator_ids"]:
            s = scores.get(iid, {})
            if s.get("confidence") in ("Low", "Insufficient"):
                want = [m for m in ind[iid]["main_sources"]]
                gap = [m for m in want if m in missing_types]
                out.append(f"{iid} ({ind[iid]['name']}) has {s.get('confidence', 'no')} confidence — corroborate with a FACT from "
                           f"{', '.join(want)}" + (f" (still MISSING: {', '.join(gap)})" if gap else ""))
    if rule["status"] == "fired" and not out:
        out.append("Inputs already have Medium or High confidence; test the finding in interviews (see 'What we could not observe').")
    return list(dict.fromkeys(out))


def collect(run: C.Run) -> dict:
    meta = run.meta
    sources = run.sources()
    cdoc = run.cards_doc()
    cards, notf = cdoc["cards"], cdoc.get("not_found", [])
    scores = run.load("indicator_scores.json", {})
    fr = run.load("framework_results.json", {})
    diag = run.load("diagnosis.json", {})
    opts = run.load("options.json", {"by_rule": []})
    trace = run.load("trace.json", {"rules": [], "options": [], "overall": {}})
    checks = run.load("checks.json", {})
    logs = run.read_jsonl("ai_log.jsonl")
    audit = run.read_jsonl("audit.jsonl")
    ind = C.indicators()
    tmap = {t["rule"]: t for t in trace.get("rules", [])}
    # verdict visibility: a fired rule is shown only if its trace passes
    for r in diag.get("rules", []):
        if r["status"] == "fired":
            t = tmap.get(r["id"])
            r["trace_pass"] = bool(t and t["pass"])
            r["hidden"] = not r["trace_pass"]
            r["hidden_reason"] = None if r["trace_pass"] else (t["broken_reason"] if t else "no trace (trace_check.py not run)")
            r["evidence_needed"] = evidence_needed(r, scores, sources, ind)
    overall_ok = bool(trace.get("overall", {}).get("pass"))
    for g in opts.get("by_rule", []):
        g["hidden"] = not (tmap.get(g["rule"]) and tmap[g["rule"]]["pass"])
    pages_needed = {(c["source_id"], p) for c in cards for p in {c["page_no"], c.get("page_corrected_from") or c["page_no"]}}
    pages = {}
    for sid, p in sorted(pages_needed):
        pg = run.pages(sid)
        if p in pg:
            pages[f"{sid}#{p}"] = pg[p]
    stages, mermaid_flow = flow(run, sources, cards, notf, scores, diag, opts, checks, logs)
    evals = None
    ev_path = C.ROOT / "evals" / "results_latest.json"
    if ev_path.exists():
        evals = json.loads(ev_path.read_text())
    one_pager = C.ROOT / "docs" / "ONE_PAGER.md"
    return {
        "run": meta, "synthetic": bool(meta.get("synthetic")), "sources": sources, "cards": cards, "not_found": notf,
        "pages": pages, "scores": scores, "frameworks": fr, "fw_order": [k for k in FW_ORDER + ["change_readiness"] if k in fr],
        "fw_names": FW_NAMES, "diagnosis": diag, "options": opts, "trace": trace, "checks": checks, "ai_log": logs,
        "audit": audit, "indicators": ind, "options_library": C.options_library(),
        "required_sources": C.rules()["required_sources"], "unobservable": C.rules()["unobservable"],
        "overall_visible": overall_ok, "flow": stages, "mermaid_flow": mermaid_flow, "evals": evals,
        "one_pager_html": mdlite.render(one_pager.read_text()) if one_pager.exists() else None,
        "plain": plain_english(),
        "built_at": C.now(),
    }


def plain_english() -> dict:
    """Display-only labels and hover help (config/plain_english.yaml); nothing is scored from it."""
    p = C.ROOT / "config" / "plain_english.yaml"
    return yaml.safe_load(p.read_text()) if p.exists() else {}


def render(data: dict, showcase_html: str | None, home_link: str | None = None) -> str:
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(str(C.ROOT / "templates")), autoescape=False)
    tpl = env.get_template("dashboard.html.j2")
    blob = json.dumps(brand.neutral_data(data), ensure_ascii=False, default=str).replace("</", "<\\/")
    page = tpl.render(data_json=blob, title=f"DigiFit — {html.escape(data['run']['company'])}",
                      synthetic=data["synthetic"], company=data["run"]["company"], home_link=home_link,
                      showcase_srcdoc=html.escape(brand.neutral(showcase_html), quote=True) if showcase_html else None)
    return page


def main():
    run, _ = C.run_arg(__doc__)
    C.require_status(run, ["DIAGNOSING", "REPORT_READY"], "build_dashboard.py")
    for f in ("trace.json", "checks.json"):
        if not run.path(f).exists():
            raise SystemExit(f"REFUSED: {f} missing — run trace_check.py and run_checks.py first")
    C.set_status(run, "REPORT_READY", "build_dashboard.py")
    data = collect(run)
    showcase = None
    sc = C.ROOT / "showcase.html"
    if sc.exists():
        showcase = sc.read_text()
    out = run.path("dashboard.html")
    in_project = run.dir.parent.resolve() == C.RUNS.resolve()
    out.write_text(render(data, showcase, "../../dashboard.html" if in_project else None))
    if in_project:                       # keep the start page's run list current
        import build_home
        build_home.build()
        try:                             # and "Why it works", whose dataset table lists every finished report
            import build_explainer
            build_explainer.build()
        except Exception as e:           # a display page must never block a report
            print(f"  note: explainer.html not refreshed ({e})")
        try:                             # and the pitch deck, whose example and counts come from finished reports
            import build_pitch
            build_pitch.build()
        except Exception as e:
            print(f"  note: pitch.html not refreshed ({e})")
    hidden = [r["id"] for r in data["diagnosis"].get("rules", []) if r.get("hidden")]
    print(f"Wrote {out} ({out.stat().st_size / 1024:.0f} KB)")
    if hidden:
        print(f"  HIDDEN verdicts (broken trace): {', '.join(hidden)}")
    if not showcase:
        print("  note: showcase.html not built yet — 'Under the hood' tab shows 'Not built'")


if __name__ == "__main__":
    main()
