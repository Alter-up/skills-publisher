#!/usr/bin/env bash
# Full test: anvil → deploy → bake → skill output (no testnet BNB needed)
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(cd .. && pwd)"
SKILL="${1:-onchain-skill-loader}"
PORT=8546
ANVIL_PID=""

cleanup() { [[ -n "$ANVIL_PID" ]] && kill "$ANVIL_PID" 2>/dev/null || true; }
trap cleanup EXIT

echo "==> Start anvil :$PORT"
anvil --port "$PORT" --silent &
ANVIL_PID=$!
sleep 2

export BSC_TESTNET_RPC="http://127.0.0.1:$PORT"
export PRIVATE_KEY="0xac0974bec39a17e36ba4a670c1631403e13cc40bec57f63b7d877ad9be4bbcde"

echo "==> Compile + deploy (local)"
bun run compile
bun run deploy

CONTRACT=$(python3 -c "import json; print(json.load(open('deployment.bsc-testnet.json'))['contract'])")
echo "Local contract: $CONTRACT"

echo "==> Bake from contract"
cd "$ROOT"
ONCHAIN_CONTRACT="$CONTRACT" ONCHAIN_RPC="$BSC_TESTNET_RPC" bun run contracts/bake-into-skill.ts "$SKILL"

echo "==> Skill output"
bun run "skills/$SKILL/src/index.ts" --json | head -25

echo "==> Audit check"
"$ROOT/scripts/audit-check-skill.sh" "$SKILL"

echo ""
echo "LOCAL PIPELINE OK"
echo "BSC testnet: fund 0xeFFAc29ebCe70A94E4A8954370ebe010aB58B7dd then ./deploy-and-bake.sh"
