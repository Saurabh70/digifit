"""Log pages the AI assistant reads BEYOND those find_pages.py returned, with the reason (Skill 2 rule).

    python scripts/log_extra_pages.py --run runs/<id> --source SRC-001 --indicator IN-25 --pages 140,141 \
        --reason "BRSR turnover table is on the page after the one find_pages returned"

Writes an "extra_pages" entry to ai_log.jsonl and adds the pages to run.json → page_targeting/pages_read.
Without this, add_card.py refuses a card whose page was not returned by find_pages.py.
"""
import common as C
import find_pages


def main():
    def extra(ap):
        ap.add_argument("--source", required=True)
        ap.add_argument("--indicator", required=True)
        ap.add_argument("--pages", required=True, help="comma-separated page numbers")
        ap.add_argument("--reason", required=True)
        ap.add_argument("--model", default="AI assistant (chat session)")
    run, a = C.run_arg(__doc__, extra)
    C.require_status(run, ["EXTRACTING"], "log_extra_pages.py")
    if len(a.reason.strip()) < 15:
        raise SystemExit("REFUSED: give a real reason (15+ characters) for reading extra pages")
    src = next((s for s in run.sources() if s["id"] == a.source), None)
    if not src or src.get("cp1") != "approved":
        raise SystemExit(f"REFUSED: {a.source} is not a CP1-approved source")
    pages = sorted({int(x) for x in a.pages.split(",") if x.strip()})
    n = int(src.get("page_count") or 0)
    bad = [p for p in pages if p < 1 or p > n]
    if bad:
        raise SystemExit(f"REFUSED: page(s) {bad} not in {a.source} (1–{n})")
    log_id = C.ai_log(run, {"step": "extra_pages", "model": a.model, "source_id": a.source, "indicator_id": a.indicator,
                            "pages_read": pages, "reason": a.reason, "raw_output": a.reason})
    totals = find_pages.record_pages(run, a.source, a.indicator, pages, "extra")
    print(f"extra pages {pages} for {a.indicator} in {a.source} logged ({log_id}); pages read: {totals['read']} of {totals['total']} total")


if __name__ == "__main__":
    main()
