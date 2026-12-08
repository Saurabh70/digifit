"""Eval 7 — Source validity. Domain allow-list (NSE, BSE, company domain) for Tier 1–2 URLs, FY age, tier map,
required sources found or MISSING; compare with gold/source_pack_manual_<run_id>.json where present."""
import json
import re
import urllib.parse

from common_eval import GOLD, all_runs, result
import common as C


def fy_end(fy):
    m = re.search(r"(20\d\d)\s*[-–/]\s*(\d{2,4})", fy or "")
    if m:
        y2 = m.group(2)
        return int(y2) if len(y2) == 4 else int(m.group(1)[:2] + y2)
    m = re.search(r"(20\d\d)", fy or "")
    return int(m.group(1)) if m else None


def run():
    R = C.rules()
    cfg = R["source_validity"]
    fails, per, manual = [], {}, {}
    for r in all_runs():
        meta, src = r.meta, r.sources()
        run_year = int(meta["created_at"][:4])
        allowed = set(cfg["allowed_domains_tier_1_2"]) | ({meta["domain"]} if meta.get("domain") else set()) | set(meta.get("extra_domains", []))
        n_ok, n = 0, 0
        for s in src:
            if s["status"] != "PRESENT":
                continue
            n += 1
            probs = []
            if s["tier"] != C.tier_for(s["doc_type"]):
                probs.append(f"tier {s['tier']} ≠ map {C.tier_for(s['doc_type'])}")
            y = fy_end(s.get("fiscal_year"))
            if y is None:
                probs.append("no fiscal year")
            elif run_year - y > cfg["max_fy_age_years"]:
                probs.append(f"FY {s['fiscal_year']} older than {cfg['max_fy_age_years']} years")
            url = s.get("url") or ""
            if s["tier"] <= 2:
                if url.startswith("synthetic://"):
                    if not meta.get("synthetic"):
                        probs.append("synthetic URL in a live run")
                else:
                    host = urllib.parse.urlparse(url).hostname or ""
                    if not any(host == d or host.endswith("." + d) for d in allowed):
                        probs.append(f"domain {host or '(none)'} not in allow-list")
            if s["tier"] == 3 and s["doc_type"] in cfg.get("tier_3_web_doc_types", []) and url.startswith("http"):
                host = urllib.parse.urlparse(url).hostname or ""
                cred = {pr.get("url"): pr.get("credibility", "") for pr in (r.load("download_proposals.json", []) or [])}
                if not any(host == d or host.endswith("." + d) for d in cfg.get("credible_domains_tier_3", [])) \
                        and not str(cred.get(url, "")).startswith("reason:"):
                    probs.append(f"{host} not a credible publisher and no reason recorded")
            if probs:
                fails.append(f"{r.id}/{s['id']} {s['title'][:40]}: " + "; ".join(probs))
            else:
                n_ok += 1
        for req in R["required_sources"]["required"]:
            pres = [s for s in src if s["doc_type"] == req["doc_type"] and s["status"] == "PRESENT"]
            miss = [s for s in src if s["doc_type"] == req["doc_type"] and s["status"] == "MISSING"]
            if len(pres) < req["count"] and not miss:
                fails.append(f"{r.id}: {req['label']} neither found nor flagged MISSING")
        per[r.id] = f"{n_ok}/{n} sources valid"
        g = GOLD / f"source_pack_manual_{r.id}.json"
        if g.exists():
            want = json.loads(g.read_text())["doc_types"]
            got = [s["doc_type"] for s in src if s["status"] == "PRESENT"]
            hit = sum(min(got.count(t), want.count(t)) for t in set(want))
            manual[r.id] = f"{hit}/{len(want)} of the manual pack found"
    mp = "; ".join(f"{k}: {v}" for k, v in manual.items()) or "manual packs PENDING (none in evals/gold/)"
    return result(7, "Source validity", "Domain allow-list, FY and tier checks on every run; compare with gold/source_pack_manual_*.json",
                  "All required sources found or flagged MISSING", "; ".join(f"{k}: {v}" for k, v in per.items()) + f"; {mp}",
                  bool(per) and not fails, fails, {"per_run": per, "manual_packs": manual}, "evals/eval_7_sources.py")


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
