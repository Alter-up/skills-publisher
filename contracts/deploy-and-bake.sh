#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(cd .. && pwd)"
SKILL="${SKILL:-onchain-skill-loader}"

echo "==> Wallet"
ADDR=$(bun -e "
import { privateKeyToAccount } from 'viem/accounts';
import { readFileSync, existsSync } from 'fs';
let pk = process.env.PRIVATE_KEY;
if (!pk && existsSync('.deploy-wallet.json')) pk = JSON.parse(readFileSync('.deploy-wallet.json','utf8')).privateKey;
if (!pk) throw new Error('No wallet');
console.log(privateKeyToAccount(pk).address);
")
echo "Deployer: $ADDR"

BAL=$(curl -sf -X POST https://data-seed-prebsc-1-s1.binance.org:8545 \
  -H 'Content-Type: application/json' \
  -d "{\"jsonrpc\":\"2.0\",\"method\":\"eth_getBalance\",\"params\":[\"$ADDR\",\"latest\"],\"id\":1}" \
  | python3 -c "import json,sys; print(int(json.load(sys.stdin)['result'],16))")
echo "Balance: $BAL wei"

if [ "$BAL" -lt 1000000000000000 ]; then
  echo ""
  echo "Need testnet BNB. Faucet: https://testnet.bnbchain.org/faucet-smart"
  echo "Address: $ADDR"
  echo ""
  echo "After funding, run again: ./deploy-and-bake.sh"
  exit 1
fi

echo "==> Compile + deploy"
bun run compile
bun run deploy

DEPLOY_FILE="deployment.bsc-testnet.json"
[[ -f deployment.bsc-mainnet.json ]] && DEPLOY_FILE="deployment.bsc-mainnet.json"
CONTRACT=$(python3 -c "import json; print(json.load(open('$DEPLOY_FILE'))['contract'])")
echo "Contract: $CONTRACT"

echo "==> Bake"
cd "$ROOT"
ONCHAIN_CONTRACT="$CONTRACT" bun run contracts/bake-into-skill.ts "$SKILL"

echo "==> Baked reference.json (first 20 lines)"
head -20 "skills/$SKILL/data/reference.json"

echo ""
echo "==> Audit check"
"$ROOT/scripts/audit-check-skill.sh" "$SKILL"

echo ""
echo "OK. Next: cd $ROOT && ./scripts/publish-pr.sh $SKILL"
