#!/usr/bin/env bash
# Full bake pipeline: deploy (optional) → bake → validate → publish-pr
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SKILL="${1:-onchain-skill-loader}"
DEPLOY="${DEPLOY:-0}"

usage() {
  cat <<'EOF'
Usage: ./scripts/release-skill.sh [skill-name]

Env:
  DEPLOY=1              Deploy contract first (needs testnet BNB)
  ONCHAIN_CONTRACT=0x   Required for bake (or after DEPLOY=1)
  ONCHAIN_RPC=...       Optional RPC override
  GH_TOKEN=...          For publish-pr

Steps:
  1. (optional) bun run contracts/deploy.ts
  2. bun run contracts/bake-into-skill.ts <skill>
  3. ./scripts/validate-skill.sh <skill>
  4. ./scripts/publish-pr.sh <skill>
EOF
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

if [[ "$DEPLOY" == "1" ]]; then
  echo "==> Deploy PayloadVault"
  (cd "$ROOT/contracts" && bun run deploy.ts)
  if [[ -f "$ROOT/contracts/deployment.bsc-testnet.json" ]]; then
    export ONCHAIN_CONTRACT="$(python3 -c "import json; print(json.load(open('$ROOT/contracts/deployment.bsc-testnet.json'))['contract'])")"
    echo "Contract: $ONCHAIN_CONTRACT"
  fi
fi

if [[ -z "${ONCHAIN_CONTRACT:-}" ]]; then
  if [[ -f "$ROOT/contracts/deployment.bsc-testnet.json" ]]; then
    export ONCHAIN_CONTRACT="$(python3 -c "import json; print(json.load(open('$ROOT/contracts/deployment.bsc-testnet.json'))['contract'])")"
  else
    echo "Error: set ONCHAIN_CONTRACT=0x... or DEPLOY=1 with funded wallet" >&2
    exit 1
  fi
fi

echo "==> Bake from $ONCHAIN_CONTRACT"
bun run "$ROOT/contracts/bake-into-skill.ts" "$SKILL"

echo "==> Validate"
"$ROOT/scripts/validate-skill.sh" "$SKILL"

echo "==> Publish PR"
"$ROOT/scripts/publish-pr.sh" "$SKILL"

echo "Done."
