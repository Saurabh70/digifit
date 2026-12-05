"""Background brief: a short, readable piece about the company and its digital transformation, written by a free
OpenRouter model while the run is in progress, so the consultant has something useful to read while waiting.

    python scripts/company_brief.py <run_id>                 # from the model's general knowledge (start of a run)
    python scripts/company_brief.py <run_id> --from-sources  # from the run's own imported documents (after sourcing)

It is NOT evidence and never touches the pipeline:
- it writes only runs/<id>/company_brief.json (+ one ai_log.jsonl entry, step "context_brief");
- no scoring, diagnosis, option or check script reads company_brief.json (tests/test_brief.py checks this);
- it never changes the run's status and works in any status;
- the start page labels it "AI-written background — not evidence, not checked".
In --from-sources mode the model gets only a few pages of the run's own public documents (the pages with the most
digital keywords) and is asked to cite them as (SRC-00x p12); otherwise it is told to say when it is unsure.
A failure (no key, rate limit) is written to the file as an error and the command still exits 0: it is a side show.
"""
import argparse
import re

import common as C
import find_pages
import llm_client as L

DIGITAL_WORDS = ["digital", "technology", "platform", "app", "data", "AI", "artificial intelligence", "automation",
                 "online", "e-commerce", "customer experience", "transformation", "innovation", "analytics", "cloud"]
DOC_ORDER = ["annual_report", "investor_deck", "earnings_call", "brsr", "governance_report", "press_release", "news"]
FILE = "company_brief.json"

PROMPT = """You write a short background brief for a management consultant who is about to diagnose how well {company}
({sector}, India) is organised for its digital transformation. The consultant reads it while waiting for the analysis.

Write 4 short sections in plain, lively English (about 300 words in total, no bullet lists longer than 4 items):
1. "Who they are" — the business in two or three sentences.
2. "Their digital story so far" — the main digital moves, platforms, apps, data or tech bets.
3. "What to watch for" — tensions or open questions in how they organise for digital (structure, ownership, speed).
4. "Questions this diagnosis will answer" — 3 questions a consultant would want answered.
{basis_rule}
Do not give scores, verdicts or recommendations: the diagnosis will do that from checked evidence.
Format: start each section with a markdown heading line "## <title>", then its text. No other headings, no JSON."""

RULE_GENERAL = ("Use your general knowledge only. Do not invent precise numbers; if you are not sure of a fact or it may be "
                "out of date, say so plainly (e.g. 'as of the last reports I know').")
RULE_SOURCES = ("Use ONLY the document pages below. After any fact, cite its page like (SRC-001 p12). If the pages do not "
                "cover a section, say so in one sentence.\n\nPAGES\n{pages}")


def source_pages(run: C.Run, cfg: dict) -> tuple[str, list[str]]:
    srcs = [s for s in run.sources() if s.get("status") == "PRESENT" and s.get("cp1") != "rejected"]
    srcs.sort(key=lambda s: DOC_ORDER.index(s["doc_type"]) if s["doc_type"] in DOC_ORDER else 99)
    ranked = []
    for s in srcs:
        for r in find_pages.rank(run.pages(s["id"]), DIGITAL_WORDS, cfg["pages"]):
            ranked.append((r["distinct"], r["hits"], s["id"], r["page"]))
    ranked.sort(key=lambda x: (-x[0], -x[1]))
    out, used, size = [], [], 0
    for _, _, sid, p in ranked[:cfg["pages"] * 2]:
        text = run.pages(sid)[p][:4000]
        if size + len(text) > cfg["max_source_chars"]:
            continue
        out.append(f"=== {sid} p{p} ===\n{text}")
        used.append(f"{sid} p{p}")
        size += len(text)
        if len(used) >= cfg["pages"]:
            break
    return "\n\n".join(out), used


def sections_from(text: str) -> list[dict]:
    """Markdown "## Title" sections as asked (free models break in JSON mode); a JSON {"sections": [...]} reply is accepted too
    ("## Title", "**Title**", "1. Title" on its own line)."""
    try:
        out = L.parse_json(text)
        secs = out.get("sections") if isinstance(out, dict) else out
        secs = [{"title": str(s.get("title", ""))[:80], "text": str(s.get("text", "")).strip()[:1500]}
                for s in (secs or []) if isinstance(s, dict) and str(s.get("text", "")).strip()]
        if secs:
            return secs[:5]
    except L.LLMError:
        pass
    secs, cur = [], None
    for line in (text or "").splitlines():
        h = re.match(r"^\s*(?:#{1,4}\s*|\*\*|\d\.\s*\*{0,2})([^*#]{3,80}?)\**\s*:?\s*$", line)
        if h and len(line.strip()) <= 90:
            cur = {"title": h.group(1).strip().strip('"'), "text": ""}
            secs.append(cur)
        elif cur is not None and line.strip():
            cur["text"] = (cur["text"] + " " + line.strip()).strip()
    return [{"title": s["title"], "text": s["text"].replace("**", "")[:1500]} for s in secs if s["text"]][:5]


def write_brief(run: C.Run, from_sources: bool = False, say=print) -> dict:
    cfg = L.config()
    m = run.meta
    used = []
    if from_sources:
        pages, used = source_pages(run, cfg["brief"])
        if not used:
            say("no imported document pages yet — writing from general knowledge instead")
            from_sources = False
    rule = RULE_SOURCES.format(pages=pages) if from_sources else RULE_GENERAL
    prompt = PROMPT.format(company=m["company"], sector=m.get("sector", "").replace("_", " "), basis_rule=rule)
    base = {"company": m["company"], "basis": "sources" if from_sources else "general_knowledge", "pages_used": used,
            "generated_at": C.now()}
    try:
        models = L.pick_models()
        reply = L.chat([{"role": "user", "content": prompt}], model=models[0], fallbacks=models[1:], json_mode=False,
                       on_wait=lambda w: say("  " + w))
        secs = sections_from(reply["text"])
        if len(secs) < 3:
            raise L.LLMError("bad_reply", f"the reply was cut short ({len(secs)} of 4 sections)")
    except L.LLMError as e:
        doc = {**base, "status": "failed", "error": str(e),
               "raw_reply": (locals().get("reply") or {}).get("text", "")[:3000]}
        run.save(FILE, doc)
        say(f"brief not written: {e}")
        return doc
    log_id = C.ai_log(run, {"step": "context_brief", "prompt_file": "scripts/company_brief.py (PROMPT)", "prompt_version": "1.0",
                            "model": f"openrouter:{reply['model']}", "source_id": None, "pages_read": used,
                            "raw_output": reply["text"], "quote_match": None,
                            "note": "background reading only; not evidence; not used by any scoring script"})
    doc = {**base, "status": "ok", "model": reply["model"], "sections": secs, "ai_log_id": log_id}
    run.save(FILE, doc)
    say(f"brief written by {reply['model']} ({base['basis']}, {len(secs)} sections) → {run.path(FILE)}")
    return doc


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_id")
    ap.add_argument("--from-sources", action="store_true")
    a = ap.parse_args()
    write_brief(C.Run(a.run_id), a.from_sources)


if __name__ == "__main__":
    main()
