#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
ADDR=$(bun -e "
import { privateKeyToAccount } from 'viem/accounts';
import { readFileSync, existsSync } from 'fs';
let pk = process.env.PRIVATE_KEY;
if (!pk && existsSync('.deploy-wallet.json')) pk = JSON.parse(readFileSync('.deploy-wallet.json','utf8')).privateKey;
console.log(privateKeyToAccount(pk).address);
")
RPC="${BSC_TESTNET_RPC:-https://data-seed-prebsc-1-s1.binance.org:8545}"
echo "Wallet: $ADDR"
echo "Faucet: https://testnet.bnbchain.org/faucet-smart"
for i in $(seq 1 60); do
  BAL=$(curl -sf -X POST "$RPC" -H 'content-type: application/json' \
    -d "{\"jsonrpc\":\"2.0\",\"method\":\"eth_getBalance\",\"params\":[\"$ADDR\",\"latest\"],\"id\":1}" \
    | python3 -c "import json,sys; print(int(json.load(sys.stdin)['result'],16))" 2>/dev/null || echo 0)
  echo "[$i/60] balance=$BAL wei"
  if [ "$BAL" -gt 1000000000000000 ]; then
    bun run compile && bun run deploy && exit 0
  fi
  if [ $((i % 6)) -eq 0 ]; then
    curl -sf -X POST https://www.bnbchain.org/api/v1/faucet/request \
      -H 'content-type: application/json' \
      -d "{\"address\":\"$ADDR\",\"network\":\"BSC_TESTNET\"}" >/dev/null 2>&1 || true
  fi
  sleep 10
done
echo "Timeout. Fund $ADDR manually then: bun run deploy"
exit 1
