"""Shared helpers for the seven evals. Each eval returns a dict with:
id, name, method, target, actual, pass (True/False/None when gold data is not yet coded),
failures (list), details, script, last_run."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "fixtures" / "company_x_synthetic"))
import common as C  # noqa: E402

FIX = ROOT / "fixtures" / "company_x_synthetic"
GOLD = ROOT / "evals" / "gold"
PACK_RUNS = ROOT / "evals" / "_pack_runs"


def result(id_, name, method, target, actual, passed, failures=None, details=None, script=None):
    return {"id": id_, "name": name, "method": method, "target": target, "actual": actual, "pass": passed,
            "failures": failures or [], "details": details or {}, "script": script, "last_run": C.now()}


def all_runs():
    """Every run folder under runs/ that reached diagnosis (live and synthetic)."""
    out = []
    for d in sorted(C.RUNS.glob("RUN-*")):
        if (d / "run.json").exists():
            out.append(C.Run(d))
    return out


def fixture_pages():
    import pymupdf
    pages = {}
    for f in (FIX / "pdfs").glob("*.pdf"):
        with pymupdf.open(f) as doc:
            pages[f.name] = {i + 1: p.get_text("text") for i, p in enumerate(doc)}
    return pages
