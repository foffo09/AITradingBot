#!/usr/bin/env bash
# Push only after a green, fail-fast verification (contratto chiusura V1 2.7/4.9; linee guida V1, branch V1.1). Never force-pushes.
set -euo pipefail
cd "$(dirname "$0")/.."
branch="$(git rev-parse --abbrev-ref HEAD)"
[ "$branch" = "agents/claude-v1.1-20261216" ] || { echo "Branch inatteso: $branch" >&2; exit 1; }
[ -z "$(git status --porcelain)" ] || { echo "Modifiche non committate: commit prima del push." >&2; exit 1; }
./scripts/verifica.sh
git push origin "$branch"
