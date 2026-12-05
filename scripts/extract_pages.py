"""Extract page text to runs/<id>/pages/SRC-xxx.json ({page_no: text}, 1-based PDF page index).

    python scripts/extract_pages.py --run runs/<id> --source SRC-001
    python scripts/extract_pages.py --run runs/<id> --all

Text quality guard (follow-up change 4, config/rules.yaml → text_quality):
- stored page text is cleaned losslessly: ligature glyphs → letters, soft hyphens removed (quote_match.clean_text)
- a PDF page with fewer than min_chars (50) characters of text AND at least one image is flagged image-only
- if more than max_flagged_share (20%) of a source's pages are flagged, the source gets low_text_quality = true
  and CP1 shows "scanned/image PDF – evidence may be missed". No OCR is run unless the user asks.
The result is stored on the source in sources.json as text_quality {flagged_pages, flagged, pages, share, low_text_quality}.
"""
import common as C
import quote_match


def text_quality(page_info: list[tuple[int, str, int]]) -> dict:
    """page_info: (page_no, text, image_count). Pure function so tests can call it."""
    cfg = C.rules()["text_quality"]
    flagged = [p for p, t, imgs in page_info if imgs > 0 and len(t.strip()) < cfg["min_chars"]]
    n = len(page_info)
    share = round(len(flagged) / n, 3) if n else 0.0
    return {"flagged_pages": flagged, "flagged": len(flagged), "pages": n, "share": share,
            "low_text_quality": share > cfg["max_flagged_share"],
            "rule": f"page flagged if < {cfg['min_chars']} chars of text and ≥ 1 image; "
                    f"source low if > {cfg['max_flagged_share']:.0%} of pages flagged"}


def extract(run: C.Run, sid: str) -> dict:
    srcs = run.sources()
    src = next((s for s in srcs if s["id"] == sid), None)
    if not src or src["status"] != "PRESENT":
        raise SystemExit(f"{sid}: no file to extract")
    p = run.dir / src["file"]
    info = []
    if p.suffix == ".pdf":
        import pymupdf
        with pymupdf.open(p) as doc:
            for i, page in enumerate(doc):
                info.append((i + 1, quote_match.clean_text(page.get_text("text")), len(page.get_images(full=True))))
    else:
        info = [(i + 1, quote_match.clean_text(t), 0) for i, t in enumerate(p.read_text(errors="replace").split("\f"))]
    pages = {str(n): t for n, t, _ in info}
    run.save(f"pages/{sid}.json", pages)
    tq = text_quality(info)
    src["text_quality"] = tq
    src["low_text_quality"] = tq["low_text_quality"]
    run.save("sources.json", srcs)
    return pages


def warning(src: dict) -> str:
    tq = src.get("text_quality") or {}
    if not tq.get("low_text_quality"):
        return ""
    return (f"{C.rules()['text_quality']['cp1_warning']} ({tq['flagged']} of {tq['pages']} pages image-only: "
            f"{', '.join(map(str, tq['flagged_pages'][:10]))}{'…' if tq['flagged'] > 10 else ''})")


def main():
    def extra(ap):
        ap.add_argument("--source")
        ap.add_argument("--all", action="store_true")
    run, a = C.run_arg(__doc__, extra)
    C.require_status(run, ["CREATED", "SOURCING", "CP1_PENDING"], "extract_pages.py")
    ids = [s["id"] for s in run.sources() if s["status"] == "PRESENT"] if a.all else [a.source]
    for sid in ids:
        pages = extract(run, sid)
        src = next(s for s in run.sources() if s["id"] == sid)
        tq = src["text_quality"]
        chars = sum(len(v) for v in pages.values())
        line = f"{sid}: {len(pages)} pages, {chars:,} chars, {tq['flagged']} image-only page(s)"
        if tq["low_text_quality"]:
            line += f"  WARNING low_text_quality: {warning(src)}"
        elif tq["flagged"]:
            line += f" ({', '.join(map(str, tq['flagged_pages'][:10]))}; below the {C.rules()['text_quality']['max_flagged_share']:.0%} source threshold)"
        print(line)


if __name__ == "__main__":
    main()
