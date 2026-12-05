"""Shared DigiFit logic: config loading, run-folder IO, the run state machine,
ID helpers, the indicator score rule and the confidence ladder (report 6.3).

No network access, no AI calls. Every threshold comes from config/.
"""
from __future__ import annotations

import csv
import datetime as _dt
import json
import pathlib
import sys
from decimal import Decimal, ROUND_HALF_UP

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config"
RUNS = ROOT / "runs"

INSUFFICIENT = "INSUFFICIENT"

# ------------------------------------------------------------------ config

_cache: dict = {}


def rules() -> dict:
    if "rules" not in _cache:
        _cache["rules"] = yaml.safe_load((CONFIG / "rules.yaml").read_text())
    return _cache["rules"]


def context_modifiers() -> dict:
    if "ctx" not in _cache:
        _cache["ctx"] = yaml.safe_load((CONFIG / "context_modifiers.yaml").read_text())
    return _cache["ctx"]


def indicators() -> dict[str, dict]:
    if "ind" not in _cache:
        with open(CONFIG / "indicator_library.csv", newline="") as f:
            rows = list(csv.DictReader(f))
        for r in rows:
            r["main_sources"] = [s for s in r["main_sources"].split(";") if s]
        _cache["ind"] = {r["id"]: r for r in rows}
    return _cache["ind"]


def options_library() -> dict[str, dict]:
    if "opt" not in _cache:
        with open(CONFIG / "options_library.csv", newline="") as f:
            rows = list(csv.DictReader(f))
        for r in rows:
            r["triggered_by"] = [s for s in r["triggered_by"].split(";") if s]
        _cache["opt"] = {r["id"]: r for r in rows}
    return _cache["opt"]


def tier_for(doc_type: str) -> int:
    dt = rules()["doc_types"]
    if doc_type not in dt:
        raise SystemExit(f"Unknown doc_type '{doc_type}'. Allowed: {', '.join(dt)}")
    return int(dt[doc_type])


# ------------------------------------------------------------------ time / ids

def now() -> str:
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def next_id(prefix: str, existing: list[str], width: int = 3) -> str:
    nums = [int(x.split("-")[-1]) for x in existing if x.startswith(prefix + "-") and x.split("-")[-1].isdigit()]
    return f"{prefix}-{(max(nums) + 1 if nums else 1):0{width}d}"


def round1(x: float) -> float:
    """Round to one decimal, half-up (2.25 -> 2.3), not banker's rounding."""
    return float(Decimal(str(x)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


# ------------------------------------------------------------------ start-page refresh
# Every write to a run under runs/ marks the start page (<project>/dashboard.html) stale; it is rebuilt at most
# once a second and once more when the script exits, so the page shows live progress (it reloads itself).
# Runs outside runs/ (tests in temp folders) never touch it. DIGIFIT_NO_HOME=1 turns it off.
_HOME = {"last": 0.0, "dirty": False, "registered": False}


def _rebuild_home() -> None:
    _HOME["dirty"] = False
    _HOME["last"] = __import__("time").time()
    try:
        import build_home
        build_home.build()
    except Exception as e:                      # the start page must never break a pipeline step
        print(f"  note: start page not refreshed ({e})", file=sys.stderr)


def _refresh_home(run_dir: pathlib.Path) -> None:
    import os
    import time
    if os.environ.get("DIGIFIT_NO_HOME") or run_dir.parent != RUNS.resolve():
        return
    _HOME["dirty"] = True
    if not _HOME["registered"]:
        __import__("atexit").register(lambda: _HOME["dirty"] and _rebuild_home())
        _HOME["registered"] = True
    if time.time() - _HOME["last"] >= 1.0:
        _rebuild_home()


# ------------------------------------------------------------------ run folder IO

class Run:
    """Thin wrapper around runs/<run_id>/ — the DigiFit 'database'."""

    def __init__(self, path: str | pathlib.Path):
        p = pathlib.Path(path)
        if not p.is_absolute() and not p.exists():
            p = RUNS / p
        self.dir = p.resolve()
        if not (self.dir / "run.json").exists():
            raise SystemExit(f"Not a DigiFit run folder (no run.json): {self.dir}")

    # generic json
    def path(self, name: str) -> pathlib.Path:
        return self.dir / name

    def load(self, name: str, default=None):
        p = self.dir / name
        if not p.exists():
            return default
        return json.loads(p.read_text())

    def save(self, name: str, data) -> None:
        p = self.dir / name
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False))
        tmp.replace(p)
        _refresh_home(self.dir)

    def append_jsonl(self, name: str, obj: dict) -> None:
        with open(self.dir / name, "a") as f:
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")
        _refresh_home(self.dir)

    def read_jsonl(self, name: str) -> list[dict]:
        p = self.dir / name
        if not p.exists():
            return []
        return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]

    def write_jsonl(self, name: str, rows: list[dict]) -> None:
        (self.dir / name).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))

    # typed accessors
    @property
    def meta(self) -> dict:
        return self.load("run.json")

    def save_meta(self, meta: dict) -> None:
        meta["updated_at"] = now()
        self.save("run.json", meta)

    @property
    def id(self) -> str:
        return self.meta["run_id"]

    def sources(self) -> list[dict]:
        return self.load("sources.json", [])

    def cards_doc(self) -> dict:
        return self.load("cards.json", {"cards": [], "not_found": []})

    def cards(self) -> list[dict]:
        return self.cards_doc()["cards"]

    def pages(self, source_id: str) -> dict[int, str]:
        d = self.load(f"pages/{source_id}.json", {})
        return {int(k): v for k, v in d.items()}


# ------------------------------------------------------------------ state machine

STATES = ["CREATED", "SOURCING", "CP1_PENDING", "EXTRACTING", "CP2_PENDING",
          "SCORING", "DIAGNOSING", "REPORT_READY"]


def require_status(run: Run, allowed: list[str], script: str) -> str:
    st = run.meta["status"]
    if st not in allowed:
        print(f"REFUSED: {script} needs run status in {allowed}, but {run.id} is {st}.", file=sys.stderr)
        raise SystemExit(2)
    return st


def set_status(run: Run, new: str, by: str, reason: str = "") -> None:
    meta = run.meta
    old = meta["status"]
    if new != "FAILED" and new not in STATES:
        raise ValueError(new)
    if new != old:
        meta["status"] = new
        meta.setdefault("history", []).append({"from": old, "to": new, "by": by, "at": now(), "reason": reason})
        run.save_meta(meta)


# ------------------------------------------------------------------ ai log / audit

def ai_log(run: Run, entry: dict) -> str:
    rows = run.read_jsonl("ai_log.jsonl")
    entry = dict(entry)
    entry["id"] = next_id("AI", [r["id"] for r in rows], 4)
    entry.setdefault("timestamp", now())
    entry.setdefault("consultant_decision", None)
    run.append_jsonl("ai_log.jsonl", entry)
    return entry["id"]


def audit(run: Run, who: str, what: str, target: str, before, after, note: str = "") -> None:
    run.append_jsonl("audit.jsonl", {"at": now(), "who": who, "what": what, "target": target,
                                    "before": before, "after": after, "note": note})


# ------------------------------------------------------------------ indicator score rule

CONF_ORDER = ["Insufficient", "Low", "Medium", "High"]


def anchor_score(anchor: str) -> int:
    return int(rules()["anchor_scores"][anchor])


def effective_tag(card: dict) -> str:
    return card.get("final_tag") or card["tag"]


def effective_anchor(card: dict) -> str:
    return card.get("final_anchor") or card["proposed_anchor"]


def usable_cards(cards: list[dict], indicator_id: str) -> list[dict]:
    """CP2-accepted (or retagged) AND quote-verified cards for one indicator."""
    return [c for c in cards if c["indicator_id"] == indicator_id and c.get("verified")
            and c.get("cp2") in ("accepted", "retagged")]


def confidence(cards: list[dict], source_index: dict[str, dict]) -> str:
    """Report 6.3 confidence ladder over the cards that informed one indicator."""
    scoring = [c for c in cards if effective_tag(c) != "INFERENCE"]
    if not scoring:
        return "Insufficient"
    facts = [c for c in scoring if effective_tag(c) == "FACT"]
    # independent = different source id AND different doc type
    pairs = {(c["source_id"], source_index.get(c["source_id"], {}).get("doc_type")) for c in scoring}
    doc_types = {dt for _, dt in pairs}
    src_ids = {s for s, _ in pairs}
    if facts and len(src_ids) >= 2 and len(doc_types) >= 2:
        return "High"
    claims = [c for c in scoring if effective_tag(c) == "COMPANY_CLAIM"]
    if facts:
        return "Medium"
    if len(claims) >= 2 and len({effective_anchor(c) for c in claims}) == 1:
        return "Medium"
    return "Low"


def score_indicator(indicator_id: str, cards: list[dict], source_index: dict[str, dict]) -> dict:
    """Shared score rule (spec 4.3).

    - only CP2-accepted, verified cards; INFERENCE cards never score alone
    - none -> INSUFFICIENT
    - all agree -> that anchor
    - disagree -> anchor from the highest-tier (lowest tier number) source; conflict = True.
      If cards inside that top tier still disagree, the lower anchor is used (conservative default).
    """
    use = usable_cards(cards, indicator_id)
    scoring = [c for c in use if effective_tag(c) != "INFERENCE"]
    base = {"indicator_id": indicator_id, "evidence_ids": [c["id"] for c in use],
            "scoring_ids": [c["id"] for c in scoring],
            "sources": sorted({c["source_id"] for c in scoring})}
    if not scoring:
        why = "no accepted, verified evidence" if not use else "INFERENCE card(s) only — never scored alone"
        return {**base, "score": INSUFFICIENT, "anchor": None, "confidence": "Insufficient",
                "conflict": False, "working": why}
    anchors = {effective_anchor(c) for c in scoring}
    if len(anchors) == 1:
        a = anchors.pop()
        working = f"{len(scoring)} card(s) agree on '{a}'"
        conflict = False
    else:
        tier = lambda c: int(source_index.get(c["source_id"], {}).get("tier", 9))
        top = min(tier(c) for c in scoring)
        top_cards = [c for c in scoring if tier(c) == top]
        top_anchors = sorted({effective_anchor(c) for c in top_cards}, key=anchor_score)
        a = top_anchors[0]
        conflict = True
        detail = ", ".join(f"{c['id']}={effective_anchor(c)} (T{tier(c)})" for c in scoring)
        working = f"conflict: {detail} → Tier {top} anchor '{a}' used"
        if len(top_anchors) > 1:
            working += " (Tier-{} cards also disagree; lower anchor used)".format(top)
    # DEFAULT (spec gap): confidence is computed on the cards that agree with the anchor used;
    # a conflict lowers it one step (never below Low). See docs/OPEN_QUESTIONS.md.
    conf = confidence([c for c in scoring if effective_anchor(c) == a], source_index)
    if conflict and conf in ("High", "Medium"):
        conf = CONF_ORDER[CONF_ORDER.index(conf) - 1]
        working += f"; confidence lowered one step for the conflict → {conf}"
    return {**base, "score": anchor_score(a), "anchor": a,
            "confidence": conf, "conflict": conflict, "working": working}


def weakest(confs: list[str]) -> str:
    confs = [c for c in confs if c]
    if not confs:
        return "Insufficient"
    return min(confs, key=CONF_ORDER.index)


def source_index(run: Run) -> dict[str, dict]:
    return {s["id"]: s for s in run.sources()}


JOB_SAMPLE_INDICATOR = "IN-13"


def job_packs(run: Run) -> list[dict]:
    """CP1-approved job postings packs built by import_jobs.py."""
    return [s for s in run.sources() if s.get("doc_type") == "job_postings" and s.get("status") == "PRESENT"
            and s.get("cp1") == "approved" and s.get("postings") is not None]


def job_sample_score(run: Run) -> dict | None:
    """IN-13 from the job postings sample (follow-up change 3), or None if no approved pack exists.

    n = postings in all approved packs; m = postings whose TITLE matches a product/agile role title
    (config structure.in13_job_sample.role_titles). n < min_sample -> INSUFFICIENT "sample too small (n=X)".
    share >= common_share -> high; >= some_share -> mid; else low. Confidence is fixed by config (Low).
    """
    packs = job_packs(run)
    if not packs:
        return None
    from find_pages import keyword_regex          # local import: find_pages imports common
    cfg = rules()["frameworks"]["structure"]["in13_job_sample"]
    pats = [(t, keyword_regex(t)) for t in cfg["role_titles"]]
    postings, matches = [], []
    for s in packs:
        for p in s["postings"]:
            postings.append(p)
            hit = next((t for t, rx in pats if rx.search(p["title"])), None)
            if hit:
                matches.append({"source_id": s["id"], "page": p["page"], "title": p["title"], "matched": hit})
    n, m = len(postings), len(matches)
    sample = {"source_ids": [s["id"] for s in packs], "n": n, "matched": m, "matches": matches,
              "min_sample": cfg["min_sample"], "role_titles": cfg["role_titles"]}
    base = {"indicator_id": JOB_SAMPLE_INDICATOR, "evidence_ids": [], "scoring_ids": [],
            "sources": sample["source_ids"], "conflict": False, "method": "job_sample", "sample": sample}
    if n < cfg["min_sample"]:
        return {**base, "score": INSUFFICIENT, "anchor": None, "confidence": "Insufficient",
                "working": f"sample too small (n={n}); need at least {cfg['min_sample']} postings"}
    share = m / n
    a = "high" if share >= cfg["common_share"] else ("mid" if share >= cfg["some_share"] else "low")
    label = {"high": "Common", "mid": "Some", "low": "Rare"}[a]
    return {**base, "score": anchor_score(a), "anchor": a, "confidence": cfg["confidence"],
            "working": (f"{m} of {n} postings ({share:.0%}) have a product/agile role title → {label} → '{a}' "
                        f"(high ≥ {cfg['common_share']:.0%}, mid ≥ {cfg['some_share']:.0%})")}


def score_and_store(run: Run, ids: list[str]) -> dict[str, dict]:
    """Score indicators and merge them into indicator_scores.json.
    IN-13 is scored from the job postings sample when a CP1-approved pack exists; otherwise from cards."""
    cards = run.cards()
    sidx = source_index(run)
    scores = run.load("indicator_scores.json", {})
    out = {}
    for iid in ids:
        js = job_sample_score(run) if iid == JOB_SAMPLE_INDICATOR else None
        out[iid] = js or score_indicator(iid, cards, sidx)
        scores[iid] = out[iid]
    run.save("indicator_scores.json", dict(sorted(scores.items())))
    return out


def save_framework(run: Run, key: str, result: dict) -> None:
    fr = run.load("framework_results.json", {})
    result["computed_at"] = now()
    fr[key] = result
    run.save("framework_results.json", fr)


def val(scores: dict, iid: str):
    """Score value or None if INSUFFICIENT/missing."""
    s = scores.get(iid)
    if not s or s["score"] == INSUFFICIENT:
        return None
    return s["score"]


def fmt(scores: dict, iid: str) -> str:
    v = val(scores, iid)
    return f"{iid}={'INSUFFICIENT' if v is None else v}"


def print_indicators(scores: dict, ids: list[str]) -> None:
    ind = indicators()
    for iid in ids:
        s = scores[iid]
        sc = s["score"]
        print(f"  {iid} {ind[iid]['name'][:44]:<44} score={sc!s:<12} conf={s['confidence']:<12}"
              f" cards={','.join(s['evidence_ids']) or '-'}{'  CONFLICT' if s['conflict'] else ''}")


# ------------------------------------------------------------------ CLI helpers

def run_arg(description: str, extra=None):
    import argparse
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument("--run", required=True, help="runs/<run_id> folder (or just the run id)")
    if extra:
        extra(ap)
    args = ap.parse_args()
    return Run(args.run), args


def framework_conf(scores: dict, ids: list[str]) -> str:
    used = [scores[i]["confidence"] for i in ids if i in scores and scores[i]["score"] != INSUFFICIENT]
    return weakest(used) if used else "Insufficient"


def print_result(title: str, res: dict) -> None:
    print(f"  calculation: {res['calculation']}")
    print(f"  RESULT: {res['result']}   confidence: {res['confidence']}")
    print(f"  indicators used: {', '.join(res['indicators_used']) or '-'}")
