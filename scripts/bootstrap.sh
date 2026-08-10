#!/usr/bin/env bash
set -euo pipefail

project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"

if [[ ! -x ".venv/bin/python" ]]; then
  python3.11 -m venv .venv
fi

.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install --requirement requirements-lock.txt
.venv/bin/python -m pip install --no-deps --editable .
.venv/bin/python -m synthfinance.cli validate-config
.venv/bin/python -m synthfinance.cli doctor

printf 'Bootstrap complete: %s\n' "$project_root/.venv/bin/python"
