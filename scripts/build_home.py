"""Build the DigiFit start page: <project>/dashboard.html — "Which company today?".

    python scripts/build_home.py

The page:
- asks for a company name and turns it into the request "run DigiFit on <company> (…)" to paste into the assistant chat;
- shows every run that is in progress with its stages, live counts and recent activity. Every script that writes to
  a run under runs/ rebuilds this page (common._refresh_home), and the page reloads itself every 10 s while a run is
  active (it stops reloading as soon as you start typing or choosing in it);
- when a run waits for you (download approval, CP1, CP2), shows the items with approve / reject choices and builds
  your reply. You paste the reply into the chat: approvals are taken only from your chat messages, never from a file
  or a page, so a planted file can never approve a download or a checkpoint;
- lists previous runs with a link to each run's dashboard. The link is relative (it works when the page is opened from
  disk and through the local preview server http://localhost:8765/dashboard.html); a page shown as a pasted snapshot
  (data:/about:) switches it to the absolute file:// address, and the full path is shown for copying.
It makes no network requests and never writes anywhere except this one file. When a run has a background brief
(runs/<id>/company_brief.json, written by scripts/company_brief.py) it is shown on the run's card, labelled as AI-written
background that is not evidence.

"""
import csv
import hashlib
import json
import pathlib
import urllib.parse

import jinja2

import common as C

OUT = C.ROOT / "dashboard.html"
STATUS_CLASS = {"REPORT_READY": "ok", "CP1_PENDING": "wait", "CP2_PENDING": "wait", "FAILED": "bad"}
STAGES = [("CREATED", "Run created"), ("SOURCING", "Sources found and downloaded"), ("CP1_PENDING", "CP1 — your source review"),
          ("EXTRACTING", "Reading pages, writing evidence"), ("CP2_PENDING", "CP2 — your evidence review"),
          ("SCORING", "Scoring (Skills 3–8)"), ("DIAGNOSING", "Diagnosis and options"), ("REPORT_READY", "Report ready")]
ORDER = [s for s, _ in STAGES]


def file_url(p: pathlib.Path) -> str:
    return "file://" + urllib.parse.quote(str(p.resolve()))


def _load(p: pathlib.Path, default):
    try:
        return json.loads(p.read_text()) if p.exists() else default
    except (OSError, json.JSONDecodeError):
        return default


def _jsonl(p: pathlib.Path) -> list[dict]:
    if not p.exists():
        return []
    out = []
    for line in p.read_text().splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return out


def _short(s: str, words: int = 24) -> str:
    w = (s or "").split()
    return " ".join(w[:words]) + (" …" if len(w) > words else "")


def stage_counts(rd: pathlib.Path, m: dict) -> dict:
    srcs = _load(rd / "sources.json", [])
    cdoc = _load(rd / "cards.json", {"cards": [], "not_found": []})
    cards = cdoc.get("cards", [])
    scores = _load(rd / "indicator_scores.json", {})
    diag = _load(rd / "diagnosis.json", {})
    checks = _load(rd / "checks.json", {})
    manual = list(csv.DictReader(open(rd / "manual_download_needed.csv"))) if (rd / "manual_download_needed.csv").exists() else []
    present = [s for s in srcs if s.get("status") == "PRESENT"]
    pr = m.get("pages_read") or {}
    low = [s["id"] for s in present if s.get("low_text_quality")]
    return {
        "CREATED": f"{m.get('sector', '')} · {m.get('size', '')} · {m.get('ownership', '')} · {m.get('domain') or ''}",
        "SOURCING": f"{len(present)} document(s) in · {sum(s.get('status') == 'MISSING' for s in srcs)} missing"
                    + (f" · {len(manual)} need your manual download" if manual else "")
                    + (f" · scanned-PDF warning: {', '.join(low)}" if low else ""),
        "CP1_PENDING": f"{sum(s.get('cp1') == 'approved' for s in present)} approved · {sum(s.get('cp1') == 'rejected' for s in present)} rejected",
        "EXTRACTING": (f"pages read {pr['read']} of {pr['total']} · " if pr else "")
                      + f"{len(cards)} card(s), {sum(bool(c.get('verified')) for c in cards)} verified · {len(cdoc.get('not_found', []))} not found",
        "CP2_PENDING": f"{sum(c.get('cp2') in ('accepted', 'retagged') for c in cards)} accepted · {sum(c.get('cp2') == 'rejected' for c in cards)} rejected",
        "SCORING": (f"{sum(v.get('score') != C.INSUFFICIENT for v in scores.values())} indicator(s) scored · "
                    f"{sum(v.get('score') == C.INSUFFICIENT for v in scores.values())} insufficient") if scores else "",
        "DIAGNOSING": (f"{diag.get('posture', '?')} · readiness {diag.get('readiness', '?')} · fired {', '.join(diag.get('fired') or []) or 'none'}") if diag else "",
        "REPORT_READY": ("checks all pass" if checks.get("all_pass") else ("checks FAILED" if checks else "")),
    }


def progress(rd: pathlib.Path, m: dict, waiting_downloads: int) -> list[dict]:
    st = m.get("status", "CREATED")
    cur = ORDER.index(st) if st in ORDER else -1
    counts = stage_counts(rd, m)
    out = []
    for i, (key, label) in enumerate(STAGES):
        if st == "FAILED":
            state = "done" if any(h.get("to") == key for h in m.get("history", [])) else "todo"
        elif i < cur or (i == cur and key == "REPORT_READY"):
            state = "done"
        elif i == cur:
            state = "you" if key in ("CP1_PENDING", "CP2_PENDING") else "now"
        else:
            state = "todo"
        if key == "SOURCING" and st in ("CREATED", "SOURCING") and waiting_downloads:
            state = "you"
        out.append({"key": key, "label": label, "state": state, "detail": counts[key] if state != "todo" else ""})
    return out


def activity(rd: pathlib.Path, m: dict, n: int = 8) -> list[dict]:
    ev = [(h.get("at", ""), f"status → {h.get('to')} ({h.get('by')})") for h in m.get("history", [])]
    for a in _jsonl(rd / "audit.jsonl"):
        ev.append((a.get("at", ""), f"{a.get('what')} {a.get('target') or ''} — {a.get('who')}"))
    for a in _jsonl(rd / "ai_log.jsonl"):
        what = a.get("step")
        tgt = " ".join(x for x in (a.get("source_id"), a.get("indicator_id"), a.get("rule"), a.get("option")) if x)
        ev.append((a.get("timestamp", ""), f"{what} {tgt}".strip()))
    ev.sort(key=lambda e: e[0], reverse=True)
    return [{"at": at[11:19], "text": t} for at, t in ev[:n]]


def approvals(rd: pathlib.Path, m: dict) -> dict:
    st = m.get("status")
    out = {"downloads": [], "cp1": [], "cp2": []}
    if st in ("CREATED", "SOURCING") and (rd / "download_proposals.json").exists():
        import propose_downloads as P
        run = C.Run(rd)
        for r in P.proposals(run):
            out["downloads"].append({**r, "state": P.state(run, r)})
    if st == "CP1_PENDING":
        for s in _load(rd / "sources.json", []):
            if s.get("status") == "PRESENT":
                tq = s.get("text_quality") or {}
                out["cp1"].append({"id": s["id"], "title": s["title"], "doc_type": s["doc_type"], "tier": s["tier"],
                                   "fy": s.get("fiscal_year") or "", "pages": s.get("page_count") or 0,
                                   "origin": s.get("origin", ""), "warn": bool(tq.get("low_text_quality")),
                                   "url": s.get("url") or ""})
    if st == "CP2_PENDING":
        for c in _load(rd / "cards.json", {"cards": []}).get("cards", []):
            if c.get("verified") and c.get("cp2", "pending") == "pending":
                out["cp2"].append({"id": c["id"], "indicator": c["indicator_id"], "source": c["source_id"], "page": c["page_no"],
                                   "quote": _short(c["quote"]), "anchor": c["proposed_anchor"], "tag": c["tag"],
                                   "why": _short(c.get("why", ""), 30), "off_source": bool(c.get("off_source"))})
    return out


def run_rows(runs_dir=None) -> list[dict]:
    base = runs_dir or C.RUNS
    rows = []
    for d in sorted(base.glob("*/run.json")):
        m = _load(d, None)
        if not m:
            continue
        rd = d.parent
        diag = _load(rd / "diagnosis.json", {})
        summary = ""
        if diag:
            summary = f"{diag.get('posture', '?')} · readiness {diag.get('readiness', '?')} · {diag.get('overall_verdict', '?')}"
            if diag.get("fired"):
                summary += f" · fired {', '.join(diag['fired'])}"
        elif m.get("status") == "FAILED":
            summary = m.get("failed_reason", "")
        dash = rd / "dashboard.html"
        ap = approvals(rd, m)
        waiting_dl = sum(r["state"] == "pending" for r in ap["downloads"])
        st = m.get("status", "?")
        prog = progress(rd, m, waiting_dl)
        cur = next((x for x in prog if x["state"] == "you"), None) or next((x for x in prog if x["state"] == "now"), None)
        words = [w for w in m["company"].replace("(", " ").split() if w[:1].isalnum()]
        rows.append({"initials": "".join(w[0] for w in words[:2]).upper() or "?",
                     "hue": int(hashlib.sha1(m["run_id"].encode()).hexdigest()[:6], 16) % 360,
                     "pct": round(100 * sum(x["state"] == "done" for x in prog) / len(prog)),
                     "now_label": cur["label"] if cur else "", "now_state": cur["state"] if cur else "",
                     "sector": m.get("sector", ""), "size": m.get("size", ""), "ownership": m.get("ownership", ""),
                     "posture": diag.get("posture"), "readiness": diag.get("readiness"), "verdict": diag.get("overall_verdict"),
                     "fired": diag.get("fired") or [],
                     "run_id": m["run_id"], "company": m["company"], "synthetic": bool(m.get("synthetic")),
                     "status": st, "status_class": STATUS_CLASS.get(st, ""),
                     "active": st not in ("REPORT_READY", "FAILED"),
                     "created": (m.get("created_at") or "")[:16].replace("T", " "), "summary": summary,
                     "dashboard": f"runs/{rd.name}/dashboard.html" if dash.exists() else None,
                     "dashboard_abs": file_url(dash) if dash.exists() else None,
                     "folder": str(rd), "progress": prog, "activity": activity(rd, m),
                     "approvals": ap, "waiting_downloads": waiting_dl, "brief": _load(rd / "company_brief.json", None),
                     "_sort": m.get("updated_at") or m.get("created_at") or ""})
    rows.sort(key=lambda r: r["_sort"], reverse=True)
    return rows


def nancy(r: dict) -> dict:
    """What Miss Nancy's chat may talk about for one live run (display only)."""
    ap, b = r["approvals"], r.get("brief") or {}
    return {"id": r["run_id"], "company": r["company"], "pct": r["pct"], "now_state": r["now_state"],
            "progress": [{k: s[k] for k in ("key", "label", "state", "detail")} for s in r["progress"]],
            "activity": r["activity"][:8],
            "waits": {"downloads": r["waiting_downloads"] if ap["downloads"] else 0, "cp1": len(ap["cp1"]), "cp2": len(ap["cp2"])},
            "brief": {"status": b.get("status"), "basis": b.get("basis"),
                      "sections": [{"title": s.get("title", ""), "text": s.get("text", "")} for s in b.get("sections", [])]} if b else None}


FW_KEYWORDS = {"miles_snow": "strategy type|miles|snow|prospector|analyzer|defender|reactor",
               "thompson": "teamwork|thompson|coordination|interdependen", "structure": "structure|organic|mechanistic|rigid|flexible|hierarch|layers",
               "ambidexterity": "ambidext|digital unit|home for digital|separate unit|subsidiar|housed",
               "kotter": "kotter|carrying out|eight steps|8 steps|stalled|urgency", "lewin": "lewin|force field|forces|resist|restrain|driving"}
FW_NAMES = {"miles_snow": "Strategy type (Miles and Snow)", "thompson": "Teamwork (Thompson)", "structure": "Structure (mechanistic vs organic)",
            "ambidexterity": "Home for digital (ambidexterity)", "kotter": "Progress of the change (Kotter)", "lewin": "Forces for and against (Lewin)"}


def nancy_kb(reports: list[dict]) -> dict:
    """What Miss Nancy knows about the tool itself (display only, from config/plain_english.yaml)."""
    import yaml
    plain = yaml.safe_load((C.ROOT / "config" / "plain_english.yaml").read_text())
    fws = [{"key": k, "name": FW_NAMES[k], "kw": FW_KEYWORDS[k], **plain["frameworks"][k]} for k in FW_NAMES]
    rules = [{"plain": r["plain"], "what": r["what"]} for _, r in sorted(plain["rules"].items())]
    return {"frameworks": fws, "rules": rules, "terms": plain.get("terms", {}),
            "reports": [{"company": r["company"], "href": r["dashboard"], "posture": r.get("posture"), "readiness": r.get("readiness"),
                         "verdict": r.get("verdict")} for r in reports]}


def render(runs: list[dict]) -> str:
    cm = C.context_modifiers()
    sectors = sorted({s for k in ("high", "low") for s in cm["sector_turbulence"][k]})
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(str(C.ROOT / "templates")), autoescape=True)
    active = [r for r in runs if r["active"]]
    # the list shows finished reports only; the made-up test company (synthetic) stays on disk for tests but is not listed
    reports = [r for r in runs if r["status"] == "REPORT_READY" and r["dashboard"] and not r["synthetic"]]
    return env.get_template("home.html.j2").render(
        runs=reports, active=active, sectors=sectors, sizes=cm["allowed"]["size"], ownerships=cm["allowed"]["ownership"],
        allowed_json=json.dumps(cm["allowed"]), project_name=C.ROOT.name, built_at=C.now()[:19].replace("T", " "),
        approvals_json=json.dumps({r["run_id"]: r["approvals"] for r in active}).replace("</", "<\\/"),
        nancy_json=json.dumps([nancy(r) for r in active]).replace("</", "<\\/"),
        nancy_kb_json=json.dumps(nancy_kb(reports)).replace("</", "<\\/"))


def build(out=OUT, runs_dir=None) -> dict:
    runs = run_rows(runs_dir)
    tmp = out.with_suffix(".html.tmp")
    tmp.write_text(render(runs))
    tmp.replace(out)                     # atomic: a reloading browser never sees half a page
    return {"path": out, "runs": len(runs), "active": sum(r["active"] for r in runs)}


def main():
    r = build()
    print(f"Wrote {r['path']} — start page with {r['runs']} run(s), {r['active']} in progress")


if __name__ == "__main__":
    main()
