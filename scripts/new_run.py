"""Create a run folder (the DigiFit 'database'), or mark a run FAILED.

    python scripts/new_run.py --company "Trent Limited" --sector retail --size large --ownership private --domain trentlimited.com
    python scripts/new_run.py --fail runs/<run_id> --reason "why"
    python scripts/new_run.py --add-domain runs/<run_id> --domain trent-tata.com --reason "<evidence it is the company's own host>"
      (records a second official company domain for the Tier 1–2 allow-list; audited)
"""
import argparse
import datetime
import pathlib
import re

import common as C


def create(company, sector, size, ownership, domain=None, synthetic=False, runs_dir=None, run_id=None) -> C.Run:
    allowed = C.context_modifiers()["allowed"]
    if size not in allowed["size"]:
        raise SystemExit(f"--size must be one of {allowed['size']}")
    if ownership not in allowed["ownership"]:
        raise SystemExit(f"--ownership must be one of {allowed['ownership']}")
    base = pathlib.Path(runs_dir) if runs_dir else C.RUNS
    base.mkdir(parents=True, exist_ok=True)
    if not run_id:
        slug = re.sub(r"[^a-z0-9]", "", company.lower().split()[0]) or "company"
        day = datetime.date.today().strftime("%Y%m%d")
        n = 1
        while (base / f"RUN-{slug}-{day}-{n}").exists():
            n += 1
        run_id = f"RUN-{slug}-{day}-{n}"
    d = base / run_id
    if d.exists():
        raise SystemExit(f"Run folder already exists: {d}")
    for sub in ("sources/inbox", "pages"):
        (d / sub).mkdir(parents=True)
    meta = {"run_id": run_id, "company": company, "sector": sector.lower(), "size": size, "ownership": ownership,
            "domain": domain, "synthetic": bool(synthetic), "status": "CREATED",
            "context_modifiers": {"sector": sector.lower(), "size": size, "ownership": ownership},
            "created_at": C.now(), "updated_at": C.now(),
            "history": [{"from": None, "to": "CREATED", "by": "new_run.py", "at": C.now(), "reason": ""}]}
    (d / "run.json").write_text(__import__("json").dumps(meta, indent=2))
    for name, empty in (("sources.json", []), ("cards.json", {"cards": [], "not_found": []})):
        (d / name).write_text(__import__("json").dumps(empty, indent=2))
    for name in ("ai_log.jsonl", "audit.jsonl"):
        (d / name).touch()
    return C.Run(d)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--company")
    ap.add_argument("--sector")
    ap.add_argument("--size")
    ap.add_argument("--ownership")
    ap.add_argument("--domain")
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--runs-dir")
    ap.add_argument("--run-id")
    ap.add_argument("--fail")
    ap.add_argument("--add-domain")
    ap.add_argument("--reason", default="")
    a = ap.parse_args()
    if a.add_domain:
        run = C.Run(a.add_domain)
        if not a.domain or len(a.reason.strip()) < 20:
            raise SystemExit("REFUSED: --add-domain needs --domain and a --reason (20+ chars) citing the evidence")
        m = run.meta
        before = list(m.get("extra_domains", []))
        if a.domain not in before:
            m["extra_domains"] = before + [a.domain]
            run.save_meta(m)
        C.audit(run, "new_run.py --add-domain", "ADD_DOMAIN", a.domain, before, m["extra_domains"], a.reason)
        print(f"{run.id}: official domains = {[m.get('domain')] + m['extra_domains']}")
        return
    if a.fail:
        run = C.Run(a.fail)
        C.set_status(run, "FAILED", "new_run.py --fail", a.reason)
        m = run.meta
        m["failed_reason"] = a.reason
        run.save_meta(m)
        print(f"{run.id} → FAILED: {a.reason}")
        return
    if not all([a.company, a.sector, a.size, a.ownership]):
        ap.error("--company, --sector, --size and --ownership are required")
    run = create(a.company, a.sector, a.size, a.ownership, a.domain, a.synthetic, a.runs_dir, a.run_id)
    print(f"Created {run.id} at {run.dir} (status CREATED)")
    if run.dir.parent.resolve() == C.RUNS.resolve():   # list the new run on the start page (dashboard.html)
        import build_home
        build_home.build()


if __name__ == "__main__":
    main()
