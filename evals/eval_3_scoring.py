"""Eval 3 — Scoring consistency. (a) Re-run the scoring code twice on the same accepted cards of every run and
compare with each other and with the stored results (must be identical). (b) Member A vs member B gold scores
(gold/scores_gold.csv): disagreements are listed for rubric revision."""
import csv
import json

from common_eval import GOLD, all_runs, result
import common as C
import diagnose
import score_ambidexterity, score_kotter, score_lewin, score_miles_snow, score_structure, score_thompson


def rescore(run):
    cards, sidx = run.cards(), C.source_index(run)
    scores = {i: C.score_indicator(i, cards, sidx) for i in C.indicators()}
    fr = {"miles_snow": score_miles_snow.build(scores)}
    fr["thompson"] = score_thompson.build(scores)
    fr["structure"] = score_structure.build(scores, fr)
    fr["ambidexterity"] = score_ambidexterity.build(scores)
    fr["kotter"] = score_kotter.build(scores)
    fr["lewin"] = score_lewin.build(scores, forces=score_lewin.forces_from_cards(cards, sidx))
    d = diagnose.evaluate(fr, scores, run.meta)
    d.pop("computed_at")
    return {"scores": {i: s["score"] for i, s in scores.items()}, "results": {k: v["result"] for k, v in fr.items()},
            "rules": {r["id"]: (r["status"], r.get("severity")) for r in d["rules"]}, "verdict": d["overall_verdict"]}


def run():
    fails, n = [], 0
    for r in all_runs():
        if not r.load("diagnosis.json"):
            continue
        n += 1
        a, b = rescore(r), rescore(r)
        if a != b:
            fails.append(f"{r.id}: two re-runs differ")
        stored = r.load("indicator_scores.json")
        diffs = [i for i, s in stored.items() if s["score"] != a["scores"].get(i)]
        if diffs:
            fails.append(f"{r.id}: stored indicator scores differ from a fresh re-run for {diffs}")
        d = r.load("diagnosis.json")
        if d["overall_verdict"] != a["verdict"]:
            fails.append(f"{r.id}: stored verdict {d['overall_verdict']} ≠ re-run {a['verdict']}")
    rows = list(csv.DictReader(open(GOLD / "scores_gold.csv")))
    coded = [x for x in rows if x["member_a_score"].strip() and x["member_b_score"].strip()]
    dis = [f"{x['run_id']}/{x['indicator_id']}: A={x['member_a_score']} B={x['member_b_score']}" for x in coded
           if x["member_a_score"].strip() != x["member_b_score"].strip()]
    member = (f"members: {len(dis)} disagreement(s) in {len(coded)} coded indicators" if coded
              else f"members: PENDING — 0/{len(rows)} indicators coded")
    return result(3, "Scoring consistency", "Scoring scripts run twice on the same cards of every run; member A vs B gold scores",
                  "Scripts identical 100%; member disagreements listed",
                  f"scripts identical on {n - len({f.split(':')[0] for f in fails})}/{n} runs; {member}",
                  (n > 0 and not fails), fails, {"member_disagreements": dis, "runs_checked": n}, "evals/eval_3_scoring.py")


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
