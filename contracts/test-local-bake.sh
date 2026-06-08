#!/usr/bin/env bash
# Test bake pipeline without BSC (uses contracts/payload.json)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SKILL="${1:-onchain-skill-loader}"

echo "==> Local bake (no chain)"
bun run "$ROOT/contracts/bake-into-skill.ts" --local "$SKILL"

echo "==> Skill output"
bun run "$ROOT/skills/$SKILL/src/index.ts" --json | head -30

echo ""
echo "==> Audit check"
"$ROOT/scripts/audit-check-skill.sh" "$SKILL"

echo "Local test OK. For real chain: ./contracts/deploy-and-bake.sh"
