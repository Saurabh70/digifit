#!/usr/bin/env bash
# Creates .venv with Python 3.11 and installs DigiFit's dependencies.
set -euo pipefail
cd "$(dirname "$0")"
if command -v python3.11 >/dev/null 2>&1; then
  python3.11 -m venv .venv
  .venv/bin/pip install -q --upgrade pip
  .venv/bin/pip install -q -r requirements.txt
elif command -v uv >/dev/null 2>&1 || python3 -m uv --version >/dev/null 2>&1; then
  UV="$(command -v uv || echo 'python3 -m uv')"
  $UV python install 3.11
  $UV venv -p 3.11 .venv
  $UV pip install -p .venv/bin/python -r requirements.txt
else
  echo "Python 3.11 not found. Install it, or run: python3 -m pip install --user uv  and re-run setup.sh" >&2
  exit 1
fi
.venv/bin/python -c "import sys; assert sys.version_info[:2]==(3,11), sys.version; print('DigiFit venv ready:', sys.version.split()[0])"
