"""Page targeting for Skill 2: rank one source's pages for one indicator by keyword hits.

    python scripts/find_pages.py <run_id> <source_id> <indicator_id> [--top N] [--json]

Keywords come from config/indicator_keywords.yaml (case-insensitive, whole words, plural-tolerant).
Pages are ranked by the number of DIFFERENT keywords they hit, then total hits, then page number.
Only pages with at least one hit are returned (top N, default from config).

Side effects (run must be EXTRACTING and the source CP1-approved):
- the returned pages are recorded as "read" for this (source, indicator) in run.json → page_targeting,
  and run.json → pages_read is updated ("pages read: X of Y total");
- zero hits → not_found is recorded for the pair at once (no page is read), decided by this script.
The AI assistant reads only the returned pages; extra pages need scripts/log_extra_pages.py with a reason.
"""
import argparse
import functools
import json
import re

import yaml

import common as C

_LIG = {"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "­": "",
        "’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-"}


def search_text(t: str) -> str:
    t = re.sub("\u00ad[ \t]*\n?[ \t]*", "", t)         # soft hyphen at a line break joins the word
    for a, b in _LIG.items():
        t = t.replace(a, b)
    return re.sub(r"\s+", " ", t)


@functools.lru_cache(maxsize=1)
def keyword_config() -> dict:
    return yaml.safe_load((C.CONFIG / "indicator_keywords.yaml").read_text())


def _token(tok: str, last: bool) -> str:
    e = re.escape(tok)
    if last and tok.isalpha() and len(tok) >= 3:
        if tok.lower().endswith("y") and len(tok) > 3:
            return re.escape(tok[:-1]) + "(?:y|ies)"
        return e + "(?:s|es)?"
    return e


def keyword_regex(kw: str) -> re.Pattern:
    toks = kw.split()
    parts = []
    for i, tok in enumerate(toks):
        if i:
            prev_alnum, cur_alnum = toks[i - 1][-1].isalnum(), tok[0].isalnum()
            parts.append(r"\s+" if prev_alnum and cur_alnum else r"\s*")
        parts.append(_token(tok, i == len(toks) - 1))
    return re.compile(r"(?<![A-Za-z0-9])" + "".join(parts) + r"(?![A-Za-z0-9])", re.I)


def rank(pages: dict[int, str], keywords: list[str], top_n: int, snippet_chars: int = 200) -> list[dict]:
    pats = [(kw, keyword_regex(kw)) for kw in keywords]
    out = []
    for p in sorted(pages):
        text = search_text(pages[p])
        by_kw, first = {}, None
        for kw, rx in pats:
            ms = list(rx.finditer(text))
            if ms:
                by_kw[kw] = len(ms)
                if first is None or ms[0].start() < first:
                    first = ms[0].start()
        if not by_kw:
            continue
        half = snippet_chars // 2
        s = max(0, first - half)
        out.append({"page": p, "distinct": len(by_kw), "hits": sum(by_kw.values()), "keywords": by_kw,
                    "snippet": text[s:s + snippet_chars]})
    out.sort(key=lambda r: (-r["distinct"], -r["hits"], r["page"]))
    return out[:top_n]


def record_pages(run: C.Run, sid: str, iid: str, pages: list[int], kind: str) -> dict:
    """kind = 'targeted' (find_pages) or 'extra' (log_extra_pages). Updates run.json totals."""
    meta = run.meta
    pt = meta.setdefault("page_targeting", {"targeted": {}, "extra": {}})
    cur = set(pt[kind].setdefault(sid, {}).get(iid, []))
    pt[kind][sid][iid] = sorted(cur | set(pages))
    srcs = {s["id"]: s for s in run.sources()}
    by_source = {}
    for k in ("targeted", "extra"):
        for s, per in pt[k].items():
            by_source.setdefault(s, set()).update(p for ps in per.values() for p in ps)
    approved = [s for s in srcs.values() if s.get("status") == "PRESENT" and s.get("cp1") == "approved"]
    meta["pages_read"] = {"read": sum(len(v) for v in by_source.values()),
                          "total": sum(int(s.get("page_count") or 0) for s in approved),
                          "by_source": {s: len(v) for s, v in sorted(by_source.items())}}
    run.save_meta(meta)
    return meta["pages_read"]


def allowed_pages(run: C.Run, sid: str, iid: str) -> set[int]:
    pt = run.meta.get("page_targeting") or {}
    return set(pt.get("targeted", {}).get(sid, {}).get(iid, [])) | set(pt.get("extra", {}).get(sid, {}).get(iid, []))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_id")
    ap.add_argument("source_id")
    ap.add_argument("indicator_id")
    ap.add_argument("--top", type=int)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    run = C.Run(a.run_id)
    C.require_status(run, ["EXTRACTING"], "find_pages.py")
    src = next((s for s in run.sources() if s["id"] == a.source_id), None)
    if not src or src.get("status") != "PRESENT" or src.get("cp1") != "approved":
        raise SystemExit(f"REFUSED: {a.source_id} is not a CP1-approved source")
    cfg = keyword_config()
    kws = cfg["indicators"].get(a.indicator_id)
    if not kws:
        raise SystemExit(f"REFUSED: no keywords for {a.indicator_id} in config/indicator_keywords.yaml")
    top = a.top or cfg["settings"]["top_n"]
    res = rank(run.pages(a.source_id), kws, top, cfg["settings"]["snippet_chars"])
    run.append_jsonl("page_targeting.jsonl", {"at": C.now(), "source_id": a.source_id, "indicator_id": a.indicator_id,
                                              "top_n": top, "pages": [r["page"] for r in res],
                                              "ranking": [{k: r[k] for k in ("page", "distinct", "hits")} for r in res]})
    if not res:
        import add_card
        r = add_card.add(run, {"not_found": True, "source_id": a.source_id, "indicator_id": a.indicator_id,
                               "pages_read": [], "raw_output": "find_pages.py: 0 keyword hits"},
                         model="none — find_pages.py (0 keyword hits)", step="find_pages")
        totals = run.meta.get("pages_read") or {}
        msg = f"0 keyword hits for {a.indicator_id} in {a.source_id} → not_found recorded ({r['status']}); no pages read"
        print(json.dumps({"pages": [], "not_found": r["status"]}) if a.json else msg)
        return
    totals = record_pages(run, a.source_id, a.indicator_id, [r["page"] for r in res], "targeted")
    if a.json:
        print(json.dumps({"pages": res, "pages_read": totals}, ensure_ascii=False, indent=1))
        return
    print(f"{a.indicator_id} in {a.source_id}: top {len(res)} page(s) — read only these")
    for i, r in enumerate(res, 1):
        kw = ", ".join(f"{k}×{n}" for k, n in sorted(r["keywords"].items(), key=lambda x: -x[1]))
        print(f" {i:>2}. p{r['page']:<4} {r['distinct']} keyword(s), {r['hits']} hit(s) [{kw}]\n      …{r['snippet']}…")
    print(f"pages read so far: {totals['read']} of {totals['total']} total")


if __name__ == "__main__":
    main()
