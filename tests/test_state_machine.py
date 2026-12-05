"""Every script checks run.json status and refuses when it is wrong (spec 4.1)."""
import common as C
import new_run
from conftest import golden
from fixture_utils import run_script


def test_diagnose_before_cp2_refuses(tmp_path):
    run = new_run.create("Test Co", "retail", "large", "private", runs_dir=tmp_path)
    p = run_script("diagnose.py", "--run", run.dir)
    golden("State guard", "run diagnose.py before CP2", "refuses", f"exit {p.returncode}: {p.stderr.strip()[:80]}")
    assert p.returncode == 2 and "REFUSED" in p.stderr


def test_other_refusals(tmp_path):
    run = new_run.create("Test Co", "retail", "large", "private", runs_dir=tmp_path)
    for script, args in [("score_miles_snow.py", []), ("add_card.py", ["--source", "SRC-001"]),
                         ("apply_review.py", ["--cp1", "--reviewer", "x"]), ("apply_review.py", ["--cp2", "--reviewer", "x"]),
                         ("select_options.py", []), ("trace_check.py", []), ("run_checks.py", [])]:
        p = run_script(script, "--run", run.dir, *args)
        assert p.returncode == 2 and "REFUSED" in p.stderr, (script, p.stdout, p.stderr)


def test_checkpoints_are_the_only_way_through(fixture_run):
    run = C.Run(fixture_run)
    hist = run.meta["history"]
    by = {h["to"]: h["by"] for h in hist}
    assert by["EXTRACTING"].startswith("apply_review.py --cp1")
    assert by["SCORING"].startswith("apply_review.py --cp2")
    order = [h["to"] for h in hist]
    for a, b in zip(["CREATED", "SOURCING", "CP1_PENDING", "EXTRACTING", "CP2_PENDING", "SCORING", "DIAGNOSING"],
                    ["SOURCING", "CP1_PENDING", "EXTRACTING", "CP2_PENDING", "SCORING", "DIAGNOSING", None]):
        assert a in order
        if b:
            assert order.index(a) < order.index(b)


def test_cp1_requires_every_source_decided(tmp_path):
    import shutil
    from conftest import ROOT
    run = new_run.create("Test Co", "retail", "large", "private", runs_dir=tmp_path)
    pdf = ROOT / "fixtures/company_x_synthetic/pdfs/company_x_brsr_fy26.pdf"
    assert run_script("log_source.py", "--run", run.dir, "--file", pdf, "--title", "t", "--doc-type", "brsr", "--fy", "FY2025-26").returncode == 0
    assert run_script("apply_review.py", "--run", run.dir, "--make-cp1").returncode == 0
    p = run_script("apply_review.py", "--run", run.dir, "--cp1", "--reviewer", "me", "--decide")
    assert p.returncode != 0 and "no decision" in (p.stdout + p.stderr)
    p = run_script("apply_review.py", "--run", run.dir, "--cp1", "--decide", "SRC-001=approve")
    assert p.returncode != 0 and "--reviewer" in (p.stdout + p.stderr)
    assert C.Run(run.dir).meta["status"] == "CP1_PENDING"
