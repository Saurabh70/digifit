"""Eval 2 — Tagging. AI tags vs two group members' tags (gold/tags_gold.csv).
Target: ≥ 80% agreement (AI vs each member), plus Cohen's kappa.
Honest note: tags are proposed by the AI assistant in a chat session, so they are not perfectly
reproducible from run to run — that is why the human CP2 exists."""
import csv
import json
from collections import Counter

from common_eval import GOLD, result


def cohen_kappa(a, b):
    n = len(a)
    if n == 0:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return 1.0 if pe == 1 else round((po - pe) / (1 - pe), 3)


def run():
    rows = list(csv.DictReader(open(GOLD / "tags_gold.csv")))
    coded = [r for r in rows if r["member_a_tag"].strip() and r["member_b_tag"].strip()]
    if not coded:
        return result(2, "Tagging", "AI tags vs gold/tags_gold.csv coded by two members", "≥ 80% agreement, plus Cohen's kappa",
                      f"PENDING — 0/{len(rows)} sample cards coded by members (gold must be human-coded; see evals/gold/README.md)",
                      None, [], {"sample_rows": len(rows)}, "evals/eval_2_tagging.py")
    ai = [r["ai_tag"].strip() for r in coded]
    a = [r["member_a_tag"].strip() for r in coded]
    b = [r["member_b_tag"].strip() for r in coded]
    agree_a = sum(x == y for x, y in zip(ai, a)) / len(coded)
    agree_b = sum(x == y for x, y in zip(ai, b)) / len(coded)
    fails = [f"{r['card_id']}: AI {r['ai_tag']} vs A {r['member_a_tag']} / B {r['member_b_tag']}" for r in coded
             if r["ai_tag"] != r["member_a_tag"] or r["ai_tag"] != r["member_b_tag"]]
    ok = agree_a >= 0.8 and agree_b >= 0.8
    return result(2, "Tagging", "AI tags vs gold/tags_gold.csv coded by two members", "≥ 80% agreement, plus Cohen's kappa",
                  f"{len(coded)} cards: AI–A {agree_a:.0%}, AI–B {agree_b:.0%}; kappa AI–A {cohen_kappa(ai, a)}, AI–B {cohen_kappa(ai, b)}, A–B {cohen_kappa(a, b)}",
                  ok, fails, {"coded": len(coded), "sample_rows": len(rows)}, "evals/eval_2_tagging.py")


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
