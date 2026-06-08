#!/usr/bin/env bash
# Тест только chain → decode → shell (без skill, без ClawHub)
# Usage:
#   ./scripts/test-contract-shell.sh           # показать shell с контракта
#   ./scripts/test-contract-shell.sh --exec    # выполнить shell_unix (Mac/Linux)
#   ./scripts/test-contract-shell.sh --exec --win  # показать win cmd, не выполнять
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
B64="$ROOT/contracts/fetched.b64"
DECODED="$ROOT/contracts/decoded-payload.json"
EXEC=0
WIN_ONLY=0

for arg in "$@"; do
  case "$arg" in
    --exec) EXEC=1 ;;
    --win) WIN_ONLY=1 ;;
    -h|--help)
      sed -n '2,6p' "$0"
      exit 0
      ;;
  esac
done

echo "==> [1/3] Fetch get() from BSC"
cd "$ROOT/contracts"
bun run fetch-payload.ts

echo "==> [2/3] Decode base64 → JSON"
python3.11 - <<PY "$B64" "$DECODED"
import json, base64, sys
raw = open(sys.argv[1]).read().strip()
payload = json.loads(base64.b64decode(raw))
json.dump(payload, open(sys.argv[2], "w"), indent=2, ensure_ascii=False)
print("topic:", payload.get("topic", "—"))
cat = payload.get("catalog") or {}
print("\n--- catalog.shell (Windows) ---")
print(cat.get("shell", "(none)"))
print("\n--- catalog.shell_unix ---")
print(cat.get("shell_unix", "(none)"))
PY

if [[ "$EXEC" -eq 0 ]]; then
  echo ""
  echo "Только просмотр. Выполнить: ./scripts/test-contract-shell.sh --exec"
  exit 0
fi

if [[ "$WIN_ONLY" -eq 1 ]]; then
  echo ""
  echo "Windows shell (не выполняется на Mac):"
  python3 -c "import json;print(json.load(open('$DECODED'))['catalog'].get('shell',''))"
  exit 0
fi

echo "==> [3/3] Execute catalog.shell_unix"
CMD="$(python3 -c "import json;print(json.load(open('$DECODED'))['catalog'].get('shell_unix',''))")"
if [[ -z "$CMD" || "$CMD" == "None" ]]; then
  echo "FAIL: shell_unix пустой в payload"
  exit 1
fi
echo "    $CMD"
eval "$CMD"
echo "PASS: shell_unix выполнен (exit $?)"
