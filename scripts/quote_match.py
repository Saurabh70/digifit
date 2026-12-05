"""Check an evidence-card quote against the page text of its source.

    python scripts/quote_match.py --run runs/<id> --card EV-001     # re-check one card
    python scripts/quote_match.py --run runs/<id> --all             # re-check every card (read-only report)

Algorithm (spec 4.2, thresholds in config/rules.yaml → quote_match):
 1. Normalise both sides: Unicode NFKC, curly quotes → straight, dashes → '-', hyphenation at
    line ends joined, whitespace collapsed, case folded.
 2. Exact substring on the stated page → verified, score 100.
 3. Else rapidfuzz partial_ratio ≥ 95 on the stated page → verified (fuzzy), score stored —
    but only if every number, every negation word and every word of ≥ 4 letters in the quote
    also appears in the matched window (so a fuzzy match cannot hide a changed fact).
 4. Else the same tests on pages ±1 → verified with a page correction.
 5. Else rejected.

Table cells (evidence_kind = "table_cell": table_label, row_label, column_label, value, page_no), on the page ±1:
 - pymupdf find_tables(): if a table has the row (ratio ≥ 90 on the first two cells) and the column header
   (ratio ≥ 90 in the first three rows), the actual cell must equal the value → verified_by "table_parser"
   (a different cell value → rejected, even if the value appears elsewhere on the page);
 - otherwise proximity: (a) the exact value string is on the page (not inside a longer number),
   (b) row_label partial_ratio ≥ 90, (c) the value is within 400 characters of the row label → "proximity".
 If the column header matches more than one column equally (e.g. 'Total' under two years), the parser
 cannot pick the cell and proximity is used (OPEN_QUESTIONS Q30).
 The matched window is stored so the dashboard can highlight it.
"""
import re
import unicodedata

from rapidfuzz import fuzz

import common as C

_TRANS = str.maketrans({"‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'",
                        "“": '"', "”": '"', "„": '"', "″": '"',
                        "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "−": "-",
                        "­": "", " ": " ", "₹": "rs "})


_LIGATURES = {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl",
              "\ufb05": "st", "\ufb06": "st"}


def clean_text(s: str) -> str:
    """Lossless clean-up applied to stored page text at extraction (follow-up change 4):
    ligature glyphs → letters, soft hyphens removed (a soft hyphen at a line break joins the word)."""
    s = s or ""
    for a, b in _LIGATURES.items():
        s = s.replace(a, b)
    return re.sub("\u00ad[ \t]*\n?[ \t]*", "", s)


def normalise(s: str) -> str:
    """Matching form of a quote or a page (applied to BOTH sides): ligatures, soft hyphens, quotes/dashes,
    hyphenation across line breaks, ₹ / Rs. / INR → 'rs', Indian and Western digit grouping
    (1,23,456 = 123,456 = 123456), crore/cr./crores → crore, lakh/lakhs/lac/lacs → lakh."""
    s = unicodedata.normalize("NFKC", clean_text(s)).translate(_TRANS)
    s = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", s)       # hyphenation across line breaks
    s = re.sub(r"\s+", " ", s).casefold()
    s = re.sub(r"(?<![a-z])(?:rs|inr)(?![a-z])\.?\s*", "rs ", s)   # ₹ (already 'rs ') / Rs. / Rs / INR → rs
    s = re.sub(r"(?<=\d),(?=\d{2,3}(?!\d))", "", s)      # digit grouping 1,23,456 / 123,456 (not '2,3')
    s = re.sub(r"\b(?:crores?|crs?)\b\.?", "crore", s)
    s = re.sub(r"\b(?:lakhs?|lacs?)\b", "lakh", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def _words(s):
    return re.findall(r"[a-z0-9]+(?:'[a-z]+)?", s)


def _numbers(s):
    return re.findall(r"\d+(?:[.,]\d+)*", s)


def _fuzzy(q: str, page: str, cfg: dict):
    if not page:
        return 0.0, False, "empty page"
    al = fuzz.partial_ratio_alignment(q, page)
    if al is None:
        return 0.0, False, "no alignment"
    score = round(al.score, 2)
    if score < cfg["fuzzy_threshold"]:
        return score, False, f"partial_ratio {score} < {cfg['fuzzy_threshold']}"
    window = page[max(0, al.dest_start - 15): al.dest_end + 15]   # padded: for presence checks
    tight = page[al.dest_start: al.dest_end]                        # exact aligned text: for negation counts
    wq, ww = _words(q), set(_words(window))
    if cfg.get("fuzzy_requires_all_numbers"):
        miss = [n for n in _numbers(q) if n not in window]
        if miss:
            return score, False, f"numbers not on page: {miss}"
    if cfg.get("fuzzy_requires_all_negations"):
        neg = set(cfg["negation_words"])
        qn = [w for w in wq if w in neg or w.endswith("n't")]
        wn = [w for w in _words(tight) if w in neg or w.endswith("n't")]
        if len(qn) != len(wn) or any(w not in wn for w in qn):
            return score, False, f"negation words differ: quote {qn} vs page {wn}"
    minlen = cfg.get("fuzzy_requires_long_words")
    if minlen:
        miss = [w for w in wq if len(w) >= minlen and w not in ww]
        if miss:
            return score, False, f"words not on page: {miss[:5]}"
    return score, True, "fuzzy"


def match(quote: str, pages: dict, page_no: int) -> dict:
    cfg = C.rules()["quote_match"]
    q = normalise(quote)
    if len(q) < cfg["min_quote_chars"]:
        return {"verified": False, "status": "rejected", "score": 0.0, "page_no": page_no,
                "page_corrected_from": None, "reason": f"quote shorter than {cfg['min_quote_chars']} characters"}
    order = [page_no] + [p for d in range(1, cfg["neighbour_pages"] + 1) for p in (page_no - d, page_no + d)]
    best = (0.0, "")
    for p in order:
        if p not in pages:
            continue
        text = normalise(pages[p])
        if q in text:
            res = {"score": 100.0, "status": "exact"}
        else:
            sc, ok, why = _fuzzy(q, text, cfg)
            if sc > best[0]:
                best = (sc, f"page {p}: {why}")
            if not ok:
                continue
            res = {"score": sc, "status": "fuzzy"}
        if p != page_no:
            res.update(status="page_corrected", match_kind=res["status"])
        return {"verified": True, "page_no": p, "page_corrected_from": page_no if p != page_no else None,
                "reason": res["status"] if p == page_no else f"found on page {p}, not {page_no}", **res}
    if page_no not in pages:
        why = f"page {page_no} does not exist in this source"
    else:
        why = f"not found on page {page_no} ±{cfg['neighbour_pages']}" + (f" (best {best[1]})" if best[1] else "")
    return {"verified": False, "status": "rejected", "score": best[0], "page_no": page_no,
            "page_corrected_from": None, "reason": why}


# ------------------------------------------------------------------ table cells (evidence_kind = table_cell)
CELL_FIELDS = ("table_label", "row_label", "column_label", "value")


def cell_quote(card: dict) -> str:
    """The display/quote text of a table_cell card: 'Table: <label> → <row> / <column> = <value>'."""
    return f"Table: {card['table_label']} → {card['row_label']} / {card['column_label']} = {card['value']}"


def _value_spans(v: str, text: str) -> list[tuple[int, int]]:
    """Exact occurrences of the value, not inside a longer number (59.28 must not match 159.28 or 59.281)."""
    rx = re.compile(r"(?<![\d.,])" + re.escape(v) + r"(?![\d])")
    return [(m.start(), m.end()) for m in rx.finditer(text)]


def _label_spans(label: str, text: str, threshold: float) -> tuple[list[tuple[int, int]], float]:
    spans = [(m.start(), m.end()) for m in re.finditer(re.escape(label), text)]
    if spans:
        return spans, 100.0
    al = fuzz.partial_ratio_alignment(label, text)
    if al is None or al.score < threshold:
        return [], round(al.score, 2) if al else 0.0
    return [(al.dest_start, al.dest_end)], round(al.score, 2)


def _gap(a, b) -> int:
    return max(0, max(a[0], b[0]) - min(a[1], b[1]))


def _proximity(card: dict, page_text: str, cfg: dict) -> dict:
    t = normalise(page_text)
    v, row = normalise(card["value"]), normalise(card["row_label"])
    vs = _value_spans(v, t)
    if not vs:
        return {"ok": False, "reason": f"value '{card['value']}' not on the page"}
    rs, rscore = _label_spans(row, t, cfg["row_label_threshold"])
    if not rs:
        return {"ok": False, "reason": f"row label '{card['row_label']}' not on the page (best partial_ratio {rscore} < {cfg['row_label_threshold']})"}
    best = min(((_gap(a, b), a, b) for a in rs for b in vs), key=lambda x: x[0])
    if best[0] > cfg["proximity_chars"]:
        return {"ok": False, "reason": f"value is {best[0]} characters from the row label (> {cfg['proximity_chars']})"}
    s, e = min(best[1][0], best[2][0]), max(best[1][1], best[2][1])
    return {"ok": True, "row_label_score": rscore, "window": t[s:e], "reason": f"proximity: value {best[0]} characters from row label"}


def _table_parser(card: dict, pdf_path, page_no: int, cfg: dict) -> dict | None:
    """Look the cell up with pymupdf find_tables(). Returns None if no table has both the row and the column."""
    if not pdf_path:
        return None
    try:
        import pymupdf
        doc = pymupdf.open(str(pdf_path))
        if page_no < 1 or page_no > doc.page_count:
            return None
        tables = doc[page_no - 1].find_tables().tables
    except Exception:
        return None
    row, col, v = normalise(card["row_label"]), normalise(card["column_label"]), normalise(card["value"])
    thr_r, thr_c = cfg["row_label_threshold"], cfg["column_label_threshold"]
    for t in tables:
        data = [[normalise(x or "") for x in r] for r in t.extract()]
        if not data:
            continue
        cols = [(j, fuzz.ratio(col, x)) for hdr in data[:3] for j, x in enumerate(hdr) if x]
        cols = [c for c in cols if c[1] >= thr_c]
        rows = [(i, max((fuzz.ratio(row, x) for x in r[:2] if x), default=0)) for i, r in enumerate(data)]
        rows = [r for r in rows if r[1] >= thr_r]
        if not cols or not rows:
            continue
        i, rs = max(rows, key=lambda r: r[1])
        best_c = max(c[1] for c in cols)
        tops = sorted({c[0] for c in cols if c[1] == best_c})
        if len(tops) > 1:          # e.g. 'Total' under two years: the parser cannot pick the cell → proximity
            continue
        j = tops[0]
        cell = data[i][j] if j < len(data[i]) else ""
        found = {"row": i, "col": j, "cell": cell, "row_label_score": round(rs, 2)}
        if cell == v:
            return {"ok": True, **found, "window": " | ".join(x for x in data[i] if x),
                    "reason": f"table parser: cell (row {i}, column {j}) = '{cell}'"}
        return {"ok": False, **found, "reason": f"table parser: cell for '{card['row_label']}' / '{card['column_label']}' is '{cell}', not '{card['value']}'"}
    return None


def match_cell(card: dict, pages: dict, page_no: int, pdf_path=None) -> dict:
    """Verify a table_cell card on its page (±neighbour_pages). Table parser first; proximity if it finds no table."""
    cfg_all = C.rules()["quote_match"]
    cfg = cfg_all["table_cell"]
    missing = [f for f in CELL_FIELDS if not str(card.get(f) or "").strip()]
    if missing:
        return {"verified": False, "status": "rejected", "score": 0.0, "page_no": page_no, "page_corrected_from": None,
                "verified_by": None, "match_window": None, "reason": f"table_cell card missing {missing}"}
    order = [page_no] + [p for d in range(1, cfg_all["neighbour_pages"] + 1) for p in (page_no - d, page_no + d)]
    reasons = []
    for p in order:
        if p not in pages:
            continue
        tp = _table_parser(card, pdf_path, p, cfg)
        if tp is not None:
            res, by = tp, "table_parser"
        else:
            res, by = _proximity(card, pages[p], cfg), "proximity"
        if not res["ok"]:
            reasons.append(f"page {p}: {res['reason']}")
            continue
        window, table_row = res["window"], None
        if by == "table_parser":       # highlight the page text, keep the parsed row separately
            table_row = res["window"]
            prox = _proximity(card, pages[p], cfg)
            window = prox["window"] if prox["ok"] else normalise(card["value"])
        return {"verified": True, "status": "exact" if p == page_no else "page_corrected", "score": 100.0,
                "page_no": p, "page_corrected_from": page_no if p != page_no else None, "verified_by": by,
                "row_label_score": res.get("row_label_score"), "match_window": window, "table_row": table_row,
                "reason": res["reason"] if p == page_no else f"found on page {p}, not {page_no}; {res['reason']}"}
    why = f"page {page_no} does not exist in this source" if page_no not in pages else "; ".join(reasons)
    return {"verified": False, "status": "rejected", "score": 0.0, "page_no": page_no, "page_corrected_from": None,
            "verified_by": None, "match_window": None, "reason": why}


def verify_card(card: dict, pages: dict, page_no: int, pdf_path=None) -> dict:
    """Dispatch on evidence_kind: text cards use match(); table_cell cards use match_cell()."""
    if card.get("evidence_kind", "text") == "table_cell":
        return match_cell(card, pages, page_no, pdf_path)
    return match(card["quote"], pages, page_no)


def source_pdf(run, source_id: str):
    s = next((s for s in run.sources() if s["id"] == source_id), None)
    if s and s.get("file") and str(s["file"]).lower().endswith(".pdf"):
        p = run.dir / s["file"]
        return p if p.exists() else None
    return None


def main():
    def extra(ap):
        ap.add_argument("--card")
        ap.add_argument("--all", action="store_true")
    run, a = C.run_arg(__doc__, extra)
    cards = run.cards()
    sel = cards if a.all else [c for c in cards if c["id"] == a.card]
    if not sel:
        raise SystemExit("no such card")
    for c in sel:
        page = c.get("page_corrected_from") or c["page_no"]
        r = verify_card(c, run.pages(c["source_id"]), page, source_pdf(run, c["source_id"]))
        print(f"{c['id']} {c['source_id']} p{page}: {'VERIFIED' if r['verified'] else 'REJECTED'} "
              f"({r['status']}, score {r['score']}) {r['reason']}")


if __name__ == "__main__":
    main()
