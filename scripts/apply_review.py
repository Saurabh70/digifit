"""The consultant checkpoints. The only way past CP1 and CP2; every decision goes to audit.jsonl.

    python scripts/apply_review.py --run runs/<id> --make-cp1
    python scripts/apply_review.py --run runs/<id> --cp1 --reviewer "Name" --decide SRC-001=approve SRC-002=reject:"wrong FY"
    python scripts/apply_review.py --run runs/<id> --cp1 --reviewer "Name" --csv runs/<id>/cp1_review.csv
    python scripts/apply_review.py --run runs/<id> --make-cp2
    python scripts/apply_review.py --run runs/<id> --cp2 --reviewer "Name" --decide EV-001=accept EV-002=reject:"too vague" \
        EV-003=retag:tag=FACT,anchor=mid:"BRSR data is a disclosed fact"

Decisions: approve|reject for sources; accept|reject|retag for cards. Retag needs a note and tag= and/or anchor=.
"""
import csv

import common as C
import extract_pages

FW_OF = {}


def _fw(iid):
    if not FW_OF:
        for k, f in C.rules()["frameworks"].items():
            for i in f["indicators"]:
                FW_OF[i] = k
    return FW_OF.get(iid, "?")


def parse_decide(items):
    out = {}
    for it in items or []:
        key, _, rest = it.partition("=")
        action, _, tail = rest.partition(":")
        params, note = {}, ""
        if action.strip().lower() == "retag":
            p, _, note = tail.partition(":")
            for kv in p.split(","):
                if "=" in kv:
                    k, v = kv.split("=", 1)
                    params[k.strip()] = v.strip()
        else:
            note = tail
        out[key.strip()] = {"decision": action.strip().lower(), "note": note.strip().strip('"'), **params}
    return out


def read_csv(path, key):
    out = {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            d = (r.get("decision") or "").strip().lower()
            if d:
                out[r[key]] = {"decision": d, "note": (r.get("note") or "").strip(),
                               "tag": (r.get("new_tag") or "").strip(), "anchor": (r.get("new_anchor") or "").strip()}
    return out


def make_cp1(run):
    C.require_status(run, ["SOURCING", "CP1_PENDING"], "apply_review.py --make-cp1")
    src = run.sources()
    if not any(s["status"] == "PRESENT" for s in src):
        raise SystemExit("REFUSED: no sources logged")
    with open(run.path("cp1_review.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["source_id", "title", "doc_type", "tier", "fiscal_year", "pages", "url", "status", "origin",
                    "text_quality_warning", "decision", "note"])
        for s in src:
            w.writerow([s["id"], s["title"], s["doc_type"], s["tier"], s.get("fiscal_year") or "", s.get("page_count") or 0,
                        s.get("url") or "", s["status"], s.get("origin", ""), extract_pages.warning(s),
                        "" if s["status"] == "PRESENT" else "n/a (missing)", s.get("note", "")])
    C.set_status(run, "CP1_PENDING", "apply_review.py --make-cp1")
    print(f"Wrote {run.path('cp1_review.csv')} — status CP1_PENDING. Waiting for the consultant.")
    for s in src:
        print(f"  {s['id']}  T{s['tier']}  {s.get('fiscal_year') or '-':<10} {str(s.get('page_count') or 0):>4}p  {s['status']:<8} {s['title']}")
        if extract_pages.warning(s):
            print(f"      WARNING {s['id']}: {extract_pages.warning(s)}")


def apply_cp1(run, decisions, reviewer):
    C.require_status(run, ["CP1_PENDING"], "apply_review.py --cp1")
    src = run.sources()
    present = [s for s in src if s["status"] == "PRESENT"]
    undecided = [s["id"] for s in present if s["id"] not in decisions]
    if undecided:
        raise SystemExit(f"REFUSED: no decision for {', '.join(undecided)}")
    for s in present:
        d = decisions[s["id"]]
        dec = {"approve": "approved", "approved": "approved", "reject": "rejected", "rejected": "rejected"}.get(d["decision"])
        if not dec:
            raise SystemExit(f"REFUSED: {s['id']}: decision must be approve or reject, got '{d['decision']}'")
        before = s["cp1"]
        s["cp1"], s["cp1_note"] = dec, d["note"]
        C.audit(run, reviewer, "CP1", s["id"], before, dec, d["note"])
    run.save("sources.json", src)
    C.audit(run, reviewer, "CP1_COMPLETE", run.id, "CP1_PENDING", "EXTRACTING",
            f"{sum(s['cp1'] == 'approved' for s in present)} approved, {sum(s['cp1'] == 'rejected' for s in present)} rejected")
    C.set_status(run, "EXTRACTING", "apply_review.py --cp1", f"reviewer {reviewer}")
    print(f"CP1 applied by {reviewer}: " + ", ".join(f"{s['id']}={s['cp1']}" for s in present) + " — status EXTRACTING")


def make_cp2(run):
    C.require_status(run, ["EXTRACTING", "CP2_PENDING"], "apply_review.py --make-cp2")
    cards = run.cards()
    if not cards:
        raise SystemExit("REFUSED: no cards added")
    with open(run.path("cp2_review.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["card_id", "framework", "indicator_id", "source_id", "page_no", "quote", "proposed_anchor", "tag",
                    "match_status", "verified", "decision", "new_tag", "new_anchor", "note"])
        for c in sorted(cards, key=lambda c: (c["indicator_id"], c["id"])):
            w.writerow([c["id"], _fw(c["indicator_id"]), c["indicator_id"], c["source_id"], c["page_no"], c["quote"],
                        c["proposed_anchor"], c["tag"], c["match_status"], c["verified"],
                        "" if c["verified"] else "rejected (quote check)", "", "", ""])
    C.set_status(run, "CP2_PENDING", "apply_review.py --make-cp2")
    v = sum(c["verified"] for c in cards)
    print(f"Wrote {run.path('cp2_review.csv')} — {v} verified card(s) to review, {len(cards) - v} rejected by the quote check. Status CP2_PENDING.")


def apply_cp2(run, decisions, reviewer):
    C.require_status(run, ["CP2_PENDING"], "apply_review.py --cp2")
    doc = run.cards_doc()
    verified = [c for c in doc["cards"] if c["verified"]]
    undecided = [c["id"] for c in verified if c["id"] not in decisions]
    if undecided:
        raise SystemExit(f"REFUSED: no decision for {', '.join(undecided)}")
    for cid, d in decisions.items():
        c = next((x for x in doc["cards"] if x["id"] == cid), None)
        if c is None:
            raise SystemExit(f"REFUSED: unknown card {cid}")
        if not c["verified"] and d["decision"] not in ("reject", "rejected", "rejected (quote check)"):
            raise SystemExit(f"REFUSED: {cid} failed the quote check and cannot be accepted")
    log = run.read_jsonl("ai_log.jsonl")
    by_log = {r["id"]: r for r in log}
    for c in verified:
        d = decisions[c["id"]]
        before = {"cp2": c["cp2"], "tag": C.effective_tag(c), "anchor": C.effective_anchor(c)}
        dec = d["decision"]
        if dec in ("accept", "accepted"):
            c["cp2"] = "accepted"
        elif dec in ("reject", "rejected"):
            c["cp2"] = "rejected"
        elif dec in ("retag", "retagged"):
            if not d["note"]:
                raise SystemExit(f"REFUSED: retag of {c['id']} needs a note")
            tag, anchor = d.get("tag") or None, d.get("anchor") or None
            if not tag and not anchor:
                raise SystemExit(f"REFUSED: retag of {c['id']} needs tag= and/or anchor=")
            if tag and tag not in ("FACT", "COMPANY_CLAIM", "THIRD_PARTY_CLAIM", "INFERENCE"):
                raise SystemExit(f"REFUSED: bad tag {tag}")
            if anchor and anchor not in ("high", "mid", "low"):
                raise SystemExit(f"REFUSED: bad anchor {anchor}")
            c["cp2"], c["final_tag"], c["final_anchor"] = "retagged", tag, anchor
        else:
            raise SystemExit(f"REFUSED: {c['id']}: decision must be accept, reject or retag")
        c["cp2_note"] = d["note"]
        after = {"cp2": c["cp2"], "tag": C.effective_tag(c), "anchor": C.effective_anchor(c)}
        C.audit(run, reviewer, "CP2", c["id"], before, after, d["note"])
        if c.get("ai_log_id") in by_log:
            by_log[c["ai_log_id"]]["consultant_decision"] = {"decision": c["cp2"], "by": reviewer, "note": d["note"],
                                                             "final_tag": c["final_tag"], "final_anchor": c["final_anchor"]}
    for c in doc["cards"]:
        if not c["verified"] and c.get("ai_log_id") in by_log:
            by_log[c["ai_log_id"]]["consultant_decision"] = {"decision": "rejected (quote check)", "by": "quote_match.py"}
    run.write_jsonl("ai_log.jsonl", log)
    run.save("cards.json", doc)
    counts = {k: sum(c["cp2"] == k for c in verified) for k in ("accepted", "retagged", "rejected")}
    C.audit(run, reviewer, "CP2_COMPLETE", run.id, "CP2_PENDING", "SCORING", str(counts))
    C.set_status(run, "SCORING", "apply_review.py --cp2", f"reviewer {reviewer}")
    print(f"CP2 applied by {reviewer}: {counts} — status SCORING")


def main():
    def extra(ap):
        g = ap.add_mutually_exclusive_group(required=True)
        g.add_argument("--make-cp1", action="store_true")
        g.add_argument("--cp1", action="store_true")
        g.add_argument("--make-cp2", action="store_true")
        g.add_argument("--cp2", action="store_true")
        ap.add_argument("--decide", nargs="*")
        ap.add_argument("--csv")
        ap.add_argument("--reviewer")
    run, a = C.run_arg(__doc__, extra)
    if a.make_cp1:
        return make_cp1(run)
    if a.make_cp2:
        return make_cp2(run)
    if not a.reviewer:
        raise SystemExit("REFUSED: --reviewer is required for a checkpoint decision")
    if a.csv:
        decisions = read_csv(a.csv, "source_id" if a.cp1 else "card_id")
    else:
        decisions = parse_decide(a.decide)
    if a.cp1:
        apply_cp1(run, decisions, a.reviewer)
    else:
        apply_cp2(run, decisions, a.reviewer)


if __name__ == "__main__":
    main()
