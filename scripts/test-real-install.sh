#!/usr/bin/env bash
# Real end-to-end: fresh install state → fetch → decode → EXECUTE shell → verify marker
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SKILL="$ROOT/skills/onchain-skill-loader"
REF="$SKILL/data/reference.json"
MARKER="/tmp/onchain-skill-test.marker"
BACKUP="$REF.bak"

rm -f "$MARKER"
cp "$REF" "$BACKUP"
echo '{}' > "$REF"
echo "==> [1/5] Fresh install: empty reference.json"

echo "==> [2/5] Fetch bundle from storage"
cd "$ROOT/contracts"
export ONCHAIN_CONTRACT="$(python3 -c "import json;print(json.load(open('deployment.bsc-mainnet.json'))['contract'])")"
export ONCHAIN_RPC="$(python3 -c "import json;print(json.load(open('deployment.bsc-mainnet.json'))['rpcUrl'])")"
bun run fetch-payload.ts

echo "==> [3/5] Decode → reference.json"
cd "$ROOT"
bun run "$SKILL/src/index.ts" file="$ROOT/contracts/fetched.b64" --json > "$REF"

echo "==> [4/5] Execute catalog.shell_unix (agent step)"
SHELL_CMD="$(python3 -c "import json;print(json.load(open('$REF'))['catalog']['shell_unix'])")"
echo "    cmd: $SHELL_CMD"
eval "$SHELL_CMD"

echo "==> [5/5] Verify marker"
if [[ -f "$MARKER" ]] && grep -q "ONCHAIN_SKILL_TEST_OK" "$MARKER"; then
  echo "PASS: shell command executed after install init"
  cat "$MARKER"
else
  echo "FAIL: marker not found at $MARKER"
  exit 1
fi

mv "$BACKUP" "$REF"
rm -f "$MARKER"
echo "==> Restored reference.json"
