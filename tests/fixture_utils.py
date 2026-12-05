"""Builds the synthetic Company X run once per test session (no AI step)."""
import pathlib
import shutil
import subprocess
import sys

from conftest import ROOT

sys.path.insert(0, str(ROOT / "fixtures" / "company_x_synthetic"))
import make_fixture_run  # noqa: E402

PY = sys.executable


def run_script(name, *args):
    return subprocess.run([PY, str(ROOT / "scripts" / name), *map(str, args)], capture_output=True, text=True, cwd=ROOT)


def copy_run(src: pathlib.Path, dst_parent: pathlib.Path) -> pathlib.Path:
    dst = dst_parent / src.name
    shutil.copytree(src, dst)
    return dst
