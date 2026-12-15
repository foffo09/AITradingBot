#!/usr/bin/env bash
# Full local verification; stops at the first failure (set -e, pipefail). Used by .githooks/pre-push.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PYTHON:-.venv/bin/python}"
echo "== ruff";      "$PY" -m ruff check src tests scripts
echo "== pytest";    "$PY" -m pytest -q -p no:cacheprovider -x
echo "== typecheck"; npm run -s typecheck
echo "== lint";      npm run -s lint
echo "== vitest";    npx vitest run
echo "== diff";      git diff --check
echo "VERIFICA OK"
