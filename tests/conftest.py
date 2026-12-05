"""Shared pytest setup.

- puts scripts/ on sys.path
- `golden(name, input, expected, actual)` records golden-test rows
- writes reports/pytest_report.json (every test's outcome + golden rows) for the
  showcase "Golden tests" table. Nothing in that file is typed by hand.
"""
import json
import pathlib
import sys
import datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "fixtures" / "company_x_synthetic"))

_GOLDEN: list[dict] = []
_RESULTS: dict[str, dict] = {}
_CURRENT = {"nodeid": None}


def golden(name, inp, expected, actual):
    _GOLDEN.append({"name": name, "input": inp, "expected": expected, "actual": actual,
                    "nodeid": _CURRENT["nodeid"]})


def pytest_runtest_setup(item):
    _CURRENT["nodeid"] = item.nodeid


def pytest_runtest_logreport(report):
    if report.when == "call" or (report.when == "setup" and report.outcome != "passed"):
        _RESULTS[report.nodeid] = {"nodeid": report.nodeid, "outcome": report.outcome,
                                   "duration": round(report.duration, 4),
                                   "message": str(report.longrepr)[-800:] if report.failed else ""}


def pytest_sessionfinish(session, exitstatus):
    if not _RESULTS:
        return
    out = ROOT / "reports" / "pytest_report.json"
    out.parent.mkdir(exist_ok=True)
    prev = {}
    if out.exists():
        try:
            prev = json.loads(out.read_text())
        except Exception:
            prev = {}
    tests = {t["nodeid"]: t for t in prev.get("tests", [])}
    tests.update(_RESULTS)
    goldens = {g["name"]: g for g in prev.get("golden", [])}
    for g in _GOLDEN:
        g = dict(g)
        g["outcome"] = _RESULTS.get(g["nodeid"], {}).get("outcome", "unknown")
        goldens[g["name"]] = g
    out.write_text(json.dumps({
        "generated_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "exitstatus": int(exitstatus),
        "summary": {k: sum(1 for t in tests.values() if t["outcome"] == k) for k in ("passed", "failed", "skipped")},
        "tests": sorted(tests.values(), key=lambda t: t["nodeid"]),
        "golden": list(goldens.values()),
    }, indent=2, default=str))


import pytest  # noqa: E402


@pytest.fixture(scope="session")
def fixture_run(tmp_path_factory):
    """A complete synthetic Company X run built in a temp folder (never touches runs/)."""
    import make_fixture_run
    d = tmp_path_factory.mktemp("fixture_runs")
    return make_fixture_run.build("main", runs_dir=d, quiet=True)


@pytest.fixture()
def fresh_copy(fixture_run, tmp_path):
    import shutil
    dst = tmp_path / fixture_run.name
    shutil.copytree(fixture_run, dst)
    return dst
