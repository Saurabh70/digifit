"""Add evidence cards (Skill 2 output). Runs quote_match.py on each card at once and logs
every extraction (card or not_found) to ai_log.jsonl.

    python scripts/add_card.py --run runs/<id> --batch cards.json --log
    python scripts/add_card.py --run runs/<id> --source SRC-001 --page 12 --indicator IN-01 \
        --anchor high --tag COMPANY_CLAIM --why "..." --quote "..." --log

Batch items: card objects (see skill-2 SKILL.md) or {"not_found": true, "source_id", "indicator_id"}.
Table cells: {"evidence_kind": "table_cell", "table_label", "row_label", "column_label", "value" (as printed),
"page_no", "indicator_id", "proposed_anchor", "tag", "why"} — the quote is built as
"Table: <label> → <row> / <column> = <value>" and verified by quote_match.match_cell().
Optional per item: prompt_id, prompt_version, pages_read, raw_output, model.
A rejected quote stays rejected; a near-duplicate of a rejected quote is refused.
A card is refused unless its page was returned by find_pages.py for that (source, indicator)
or logged with log_extra_pages.py (page targeting, Skill 2).
"""
import json

from rapidfuzz import fuzz

import common as C
import quote_match

TAGS = {"FACT", "COMPANY_CLAIM", "THIRD_PARTY_CLAIM", "INFERENCE"}
ANCHORS = {"high", "mid", "low"}


def add(run: C.Run, item: dict, model: str, step: str = "extraction") -> dict:
    """Returns {"status": added|not_found|refused|duplicate, ...}."""
    doc = run.cards_doc()
    sources = {s["id"]: s for s in run.sources()}
    ind = C.indicators()
    sid, iid = item.get("source_id"), item.get("indicator_id")
    if sid not in sources or sources[sid]["status"] != "PRESENT":
        return {"status": "refused", "reason": f"unknown source {sid}"}
    if sources[sid].get("cp1") != "approved":
        return {"status": "refused", "reason": f"{sid} is not CP1-approved"}
    if iid not in ind:
        return {"status": "refused", "reason": f"unknown indicator {iid}"}
    pid = item.get("prompt_id") or iid
    log_base = {"step": step, "prompt_file": f".claude/skills/skill-2-evidence-mapping/prompts/{pid}.md",
                "prompt_version": item.get("prompt_version", "1.0"), "model": item.get("model", model),
                "source_id": sid, "indicator_id": iid, "pages_read": item.get("pages_read", []),
                "raw_output": item.get("raw_output") or json.dumps({k: v for k, v in item.items() if k != "raw_output"}, ensure_ascii=False)}
    if item.get("not_found"):
        if any(n["source_id"] == sid and n["indicator_id"] == iid for n in doc["not_found"]):
            return {"status": "duplicate", "reason": "not_found already recorded"}
        log_id = C.ai_log(run, {**log_base, "quote_match": None})
        doc["not_found"].append({"source_id": sid, "indicator_id": iid, "ai_log_id": log_id, "at": C.now()})
        run.save("cards.json", doc)
        return {"status": "not_found", "ai_log_id": log_id}
    kind = item.get("evidence_kind", "text")
    if kind not in ("text", "table_cell"):
        return {"status": "refused", "reason": f"unknown evidence_kind {kind}"}
    if kind == "table_cell":
        for k in quote_match.CELL_FIELDS:
            if not str(item.get(k) or "").strip():
                return {"status": "refused", "reason": f"table_cell card missing field {k}"}
        item = {**item, "quote": quote_match.cell_quote(item)}
    for k in ("page_no", "quote", "proposed_anchor", "tag", "why"):
        if item.get(k) in (None, ""):
            return {"status": "refused", "reason": f"missing field {k}"}
    if item["proposed_anchor"] not in ANCHORS or item["tag"] not in TAGS:
        return {"status": "refused", "reason": "bad anchor or tag"}
    import find_pages
    if int(item["page_no"]) not in find_pages.allowed_pages(run, sid, iid):
        return {"status": "refused", "reason": f"page {item['page_no']} of {sid} was not read for {iid}: "
                f"run find_pages.py first, or log_extra_pages.py with a reason"}
    qn = quote_match.normalise(item["quote"])
    lim = C.rules()["quote_match"]["reject_edited_rejected_ratio"]
    for c in doc["cards"]:
        cn = quote_match.normalise(c["quote"])
        if not c["verified"] and c["source_id"] == sid and fuzz.ratio(qn, cn) >= lim:
            return {"status": "refused", "reason": f"edited version of rejected quote {c['id']} — not allowed"}
        if c["source_id"] == sid and c["indicator_id"] == iid and cn == qn:
            return {"status": "duplicate", "reason": f"same quote already card {c['id']}"}
    m = quote_match.verify_card({**item, "evidence_kind": kind}, run.pages(sid), int(item["page_no"]),
                                quote_match.source_pdf(run, sid))
    log_id = C.ai_log(run, {**log_base, "quote_match": {k: m[k] for k in ("verified", "status", "score", "reason")}})
    card = {"id": C.next_id("EV", [c["id"] for c in doc["cards"]]), "source_id": sid, "page_no": m["page_no"],
            "quote": item["quote"], "indicator_id": iid, "proposed_anchor": item["proposed_anchor"], "tag": item["tag"],
            "why": item["why"], "match_score": m["score"], "match_status": m["status"], "match_reason": m["reason"],
            "page_corrected_from": m["page_corrected_from"], "verified": m["verified"],
            "off_source": sources[sid]["doc_type"] not in ind[iid]["main_sources"],
            "cp2": "pending" if m["verified"] else "rejected", "cp2_note": "" if m["verified"] else "quote check failed",
            "final_tag": None, "final_anchor": None, "ai_log_id": log_id, "added_at": C.now(),
            "evidence_kind": kind}
    if kind == "table_cell":
        card.update({k: item[k] for k in quote_match.CELL_FIELDS})
        card.update(verified_by=m.get("verified_by"), match_window=m.get("match_window"), table_row=m.get("table_row"),
                    row_label_score=m.get("row_label_score"))
    doc["cards"].append(card)
    run.save("cards.json", doc)
    return {"status": "added", "card": card}


def main():
    def extra(ap):
        ap.add_argument("--batch")
        ap.add_argument("--source")
        ap.add_argument("--page", type=int)
        ap.add_argument("--indicator")
        ap.add_argument("--anchor")
        ap.add_argument("--tag")
        ap.add_argument("--why")
        ap.add_argument("--quote")
        ap.add_argument("--not-found", action="store_true")
        ap.add_argument("--log", action="store_true", help="log to ai_log.jsonl (always on; kept for the spec's CLI)")
        ap.add_argument("--model", default="claude (Claude Code session)")
        ap.add_argument("--step", default="extraction")
    run, a = C.run_arg(__doc__, extra)
    C.require_status(run, ["EXTRACTING"], "add_card.py")
    if a.batch:
        items = json.loads(open(a.batch).read())
    else:
        items = [{"source_id": a.source, "page_no": a.page, "indicator_id": a.indicator, "proposed_anchor": a.anchor,
                  "tag": a.tag, "why": a.why, "quote": a.quote, "not_found": a.not_found}]
    counts = {}
    for it in items:
        r = add(run, it, a.model, a.step)
        counts[r["status"]] = counts.get(r["status"], 0) + 1
        if r["status"] == "added":
            c = r["card"]
            print(f"{c['id']} {c['indicator_id']} {c['source_id']} p{c['page_no']} {c['proposed_anchor']}/{c['tag']}: "
                  f"{'VERIFIED' if c['verified'] else 'REJECTED'} ({c['match_status']}, {c['match_score']})"
                  + (f" page corrected from {c['page_corrected_from']}" if c["page_corrected_from"] else "")
                  + ("" if c["verified"] else f" — {c['match_reason']}") + (" [off-source doc type]" if c["off_source"] else ""))
        elif r["status"] == "not_found":
            print(f"not_found {it['indicator_id']} in {it['source_id']} ({r['ai_log_id']})")
        else:
            print(f"{r['status'].upper()}: {it.get('indicator_id')} {it.get('source_id')} — {r['reason']}")
    print("summary:", counts)


if __name__ == "__main__":
    main()
