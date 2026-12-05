"""Build a complete DigiFit run for SYNTHETIC Company X with no AI step.

    .venv/bin/python fixtures/company_x_synthetic/make_fixture_run.py                 # main pack → runs/RUN-companyx-synthetic
    .venv/bin/python fixtures/company_x_synthetic/make_fixture_run.py --pack weak --runs-dir /tmp/x

Packs (Eval 5): main | weak (half the sources) | contradictory (planted Tier 3 conflicts) | buzzword (claims only).
Every step calls the real CLI scripts in scripts/ as subprocesses, exactly as in a live run.
The cards are hand-written (cards.json) and the consultant decisions come from review_decisions.csv.
"""
import argparse
import csv
import json
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
import common as C  # noqa: E402

AR, GV, BR = "company_x_annual_report_fy26.pdf", "company_x_governance_report_fy26.pdf", "company_x_brsr_fy26.pdf"
NW, DK = "company_x_news_fy26.pdf", "company_x_investor_deck_fy26.pdf"
META = {
    AR: ("Company X Bank — Annual Report FY2025-26 (SYNTHETIC)", "annual_report"),
    GV: ("Company X Bank — Corporate Governance Report FY2025-26 (SYNTHETIC)", "governance_report"),
    BR: ("Company X Bank — BRSR FY2025-26 (SYNTHETIC)", "brsr"),
    NW: ("Business Daily — news on Company X (SYNTHETIC)", "news"),
    DK: ("Company X Bank — Investor Presentation Q4 FY2025-26 (SYNTHETIC)", "investor_deck"),
}
PACKS = {"main": [AR, GV, BR], "weak": [AR], "contradictory": [AR, GV, BR, NW], "buzzword": [DK]}


def sh(log, *args):
    cmd = [sys.executable, *map(str, args)]
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    log.write(f"$ {' '.join(pathlib.Path(a).name if i == 1 else str(a) for i, a in enumerate(cmd))}\n{p.stdout}{p.stderr}\n")
    return p


def build(pack="main", runs_dir=None, run_id=None, dashboard=True, quiet=False) -> pathlib.Path:
    runs_dir = pathlib.Path(runs_dir or C.RUNS)
    run_id = run_id or ("RUN-companyx-synthetic" if pack == "main" else f"RUN-companyx-{pack}")
    d = runs_dir / run_id
    if d.exists():
        if not d.name.startswith("RUN-companyx"):
            raise SystemExit(f"refusing to delete {d}")
        shutil.rmtree(d)
    pdf_dir = HERE / "pdfs"
    if not all((pdf_dir / f).exists() for f in META):
        subprocess.run([sys.executable, str(HERE / "make_pdfs.py")], check=True, capture_output=True)
    runs_dir.mkdir(parents=True, exist_ok=True)
    logf = open(runs_dir / f"{run_id}.build.log", "w")
    S = SCRIPTS
    r = sh(logf, S / "new_run.py", "--company", "Company X (synthetic)", "--sector", "banking", "--size", "large",
           "--ownership", "private", "--domain", "company-x.example", "--synthetic", "--runs-dir", runs_dir, "--run-id", run_id)
    assert r.returncode == 0, r.stderr
    R = ["--run", d]
    files = PACKS[pack]
    file_to_src = {}
    for f in files:
        title, dt = META[f]
        r = sh(logf, S / "log_source.py", *R, "--file", pdf_dir / f, "--title", title, "--doc-type", dt, "--fy", "FY2025-26",
               "--url", f"synthetic://company-x/{f}", "--note", "SYNTHETIC fixture")
        assert r.returncode == 0, r.stdout + r.stderr
        file_to_src[f] = r.stdout.split()[0]
    present = {C.Run(d).sources()[i]["doc_type"] for i in range(len(files))}
    for req in C.rules()["required_sources"]["required"]:
        if req["doc_type"] not in present:
            sh(logf, S / "log_source.py", *R, "--missing", req["doc_type"], "--note", f"not part of the synthetic {pack} pack")
    sh(logf, S / "extract_pages.py", *R, "--all")
    sh(logf, S / "apply_review.py", *R, "--make-cp1")
    dec = list(csv.DictReader(open(HERE / "review_decisions.csv")))
    src_dec = [f"{file_to_src[x['key']]}={x['decision']}:{x['note']}" for x in dec if x["kind"] == "source" and x["key"] in file_to_src]
    r = sh(logf, S / "apply_review.py", *R, "--cp1", "--reviewer", "fixture: review_decisions.csv", "--decide", *src_dec)
    assert r.returncode == 0, r.stdout + r.stderr
    items = json.loads((HERE / "cards.json").read_text())
    want = {"main": "K", "weak": "K", "contradictory": "KN", "buzzword": "B"}[pack]
    batch, keys = [], []
    for it in items:
        if it["file"] not in file_to_src:
            continue
        if not it.get("not_found") and it["key"][0] not in want:
            continue
        b = {k: v for k, v in it.items() if k not in ("key", "file")}
        b["source_id"] = file_to_src[it["file"]]
        b.update(prompt_id=it["indicator_id"], prompt_version="fixture",
                 model="none — hand-written synthetic fixture (no AI)", raw_output=json.dumps(it, ensure_ascii=False))
        batch.append(b)
        keys.append(it["key"])
    # page targeting first, exactly as Skill 2 requires (find_pages records the pages read)
    for pair in dict.fromkeys((b["source_id"], b["indicator_id"]) for b in batch):
        r = sh(logf, S / "find_pages.py", d, *pair)
        assert r.returncode == 0, r.stdout + r.stderr
    # a live run never reads a page find_pages did not return: drop such hand-written cards and list them
    import find_pages
    run_now, kept, kept_keys, skipped = C.Run(d), [], [], []
    for k, b in zip(keys, batch):
        if not b.get("not_found") and int(b["page_no"]) not in find_pages.allowed_pages(run_now, b["source_id"], b["indicator_id"]):
            skipped.append({"key": k, "source_id": b["source_id"], "indicator_id": b["indicator_id"], "page_no": b["page_no"],
                            "reason": "page not returned by find_pages.py (keyword miss)"})
            continue
        kept.append(b)
        kept_keys.append(k)
    batch, keys = kept, kept_keys
    (d / "fixture_skipped.json").write_text(json.dumps(skipped, indent=1))
    for s in skipped:
        logf.write(f"SKIPPED {s['key']} {s['indicator_id']} {s['source_id']} p{s['page_no']}: {s['reason']}\n")
    if pack == "main" and skipped:
        raise AssertionError(f"main pack: cards on untargeted pages {skipped}")
    bpath = d / "fixture_batch.json"
    bpath.write_text(json.dumps(batch, indent=1, ensure_ascii=False))
    r = sh(logf, S / "add_card.py", *R, "--batch", bpath, "--log", "--step", "fixture", "--model", "none — hand-written fixture")
    assert r.returncode == 0 and "REFUSED" not in r.stdout, r.stdout + r.stderr
    # key -> EV id (cards are added in batch order; not_found items create no card)
    cards = C.Run(d).cards()
    key_to_ev = {}
    ci = 0
    for k, b in zip(keys, batch):
        if b.get("not_found"):
            continue
        key_to_ev[k] = cards[ci]["id"]
        ci += 1
    (d / "fixture_keys.json").write_text(json.dumps(key_to_ev, indent=1))
    sh(logf, S / "apply_review.py", *R, "--make-cp2")
    verified = {c["id"] for c in cards if c["verified"]}
    cdec = []
    for x in dec:
        if x["kind"] != "card" or x["key"] not in key_to_ev or key_to_ev[x["key"]] not in verified:
            continue
        ev = key_to_ev[x["key"]]
        if x["decision"] == "retag":
            params = ",".join(p for p in (f"tag={x['new_tag']}" if x["new_tag"] else "", f"anchor={x['new_anchor']}" if x["new_anchor"] else "") if p)
            cdec.append(f"{ev}=retag:{params}:{x['note']}")
        else:
            cdec.append(f"{ev}={x['decision']}:{x['note']}")
    r = sh(logf, S / "apply_review.py", *R, "--cp2", "--reviewer", "fixture: review_decisions.csv", "--decide", *cdec)
    assert r.returncode == 0, r.stdout + r.stderr
    for s in ("score_miles_snow", "score_thompson", "score_structure", "score_ambidexterity", "score_kotter", "score_lewin",
              "diagnose", "select_options", "trace_check", "run_checks"):
        r = sh(logf, S / f"{s}.py", *R)
        if r.returncode not in (0, 1):
            raise SystemExit(f"{s} failed:\n{r.stdout}{r.stderr}")
    if dashboard and (S / "build_dashboard.py").exists():
        sh(logf, S / "build_dashboard.py", *R)
    logf.close()
    if not quiet:
        print((runs_dir / f"{run_id}.build.log").read_text())
    return d


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pack", default="main", choices=list(PACKS))
    ap.add_argument("--runs-dir")
    ap.add_argument("--run-id")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    d = build(a.pack, a.runs_dir, a.run_id, quiet=a.quiet)
    print(f"Built {d}")


if __name__ == "__main__":
    main()
