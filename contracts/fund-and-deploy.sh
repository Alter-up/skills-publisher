#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
ADDR=$(bun -e "
import { privateKeyToAccount } from 'viem/accounts';
import { readFileSync, existsSync } from 'fs';
let pk = process.env.PRIVATE_KEY;
if (!pk && existsSync('.deploy-wallet.json')) pk = JSON.parse(readFileSync('.deploy-wallet.json','utf8')).privateKey;
if (!pk) throw new Error('No wallet');
console.log(privateKeyToAccount(pk).address);
")
echo "Wallet: $ADDR"
echo "Faucet: https://testnet.bnbchain.org/faucet-smart"
open "https://testnet.bnbchain.org/faucet-smart" 2>/dev/null || true
echo "Waiting for testnet BNB (poll 3 min)..."
for i in $(seq 1 36); do
  BAL=$(curl -s -X POST https://data-seed-prebsc-1-s1.binance.org:8545/ \
    -H "Content-Type: application/json" \
    -d "{\"jsonrpc\":\"2.0\",\"method\":\"eth_getBalance\",\"params\":[\"$ADDR\",\"latest\"],\"id\":1}" \
    | python3 -c "import json,sys; print(int(json.load(sys.stdin)['result'],16))" 2>/dev/null || echo 0)
  if [ "$BAL" -gt 1000000000000000 ]; then
    echo "Funded: $BAL wei"
    bun run compile
    bun run deploy
    exit 0
  fi
  sleep 5
done
echo "Timeout. Fund $ADDR then run: bun run deploy"
exit 1
