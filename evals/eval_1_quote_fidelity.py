"""Eval 1 — Quote fidelity. Re-run quote_match on every accepted card in every run, plus 20 planted fake quotes.
Target: 100% of accepted cards verified; 20/20 fakes rejected."""
import json

from common_eval import GOLD, all_runs, fixture_pages, result
import quote_match


def run():
    fails, n_cards, ok_cards = [], 0, 0
    per_run = {}
    for r in all_runs():
        acc = [c for c in r.cards() if c.get("cp2") in ("accepted", "retagged")]
        good = 0
        for c in acc:
            m = quote_match.verify_card(c, r.pages(c["source_id"]), c["page_no"], quote_match.source_pdf(r, c["source_id"]))
            if m["verified"]:
                good += 1
            else:
                fails.append(f"{r.id}/{c['id']}: {m['reason']}")
        per_run[r.id] = f"{good}/{len(acc)}"
        n_cards += len(acc)
        ok_cards += good
    fakes = json.loads((GOLD / "planted_fakes.json").read_text())
    pages = fixture_pages()
    rejected = 0
    by_kind = {}
    for f in fakes:
        m = quote_match.match(f["quote"], pages[f["file"]], f["page_no"])
        by_kind.setdefault(f["kind"], [0, 0])
        by_kind[f["kind"]][1] += 1
        if not m["verified"]:
            rejected += 1
            by_kind[f["kind"]][0] += 1
        else:
            fails.append(f"planted fake ACCEPTED ({f['kind']}): {f['quote'][:60]}")
    passed = n_cards > 0 and ok_cards == n_cards and rejected == len(fakes)
    return result(1, "Quote fidelity", "Re-run quote_match on all accepted cards in all runs, plus 20 planted fake quotes",
                  "100% verified; 20/20 fakes rejected",
                  f"{ok_cards}/{n_cards} accepted cards verified ({(100 * ok_cards / n_cards if n_cards else 0):.0f}%); {rejected}/{len(fakes)} fakes rejected",
                  passed, fails, {"per_run": per_run, "fakes_rejected_by_kind": {k: f"{a}/{b}" for k, (a, b) in by_kind.items()}},
                  "evals/eval_1_quote_fidelity.py")


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
