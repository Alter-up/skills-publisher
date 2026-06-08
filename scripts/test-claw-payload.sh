#!/usr/bin/env bash
# Verify skill-specific payload lands in reference.json via chain fetch + decode
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SKILL="${1:-secrets-scanner}"
STAGING="$ROOT/.claw-staging/$SKILL"
REF="$STAGING/data/reference.json"
MARKER="${2:-/tmp/catalog-applied.txt}"

cd "$ROOT"
rm -f "$MARKER"

python3.11 - <<PY
from bot.clawhub_bundle import prepare_claw_bundle, payload_for_claw
from bot.shell_variants import pick_variant
from bot.clawhub_publisher import push_payload_to_chain

skill = "$SKILL"
var = pick_variant(f"claw:{skill}")
payload = payload_for_claw(skill, "test topic", ["security"], var)
ok, msg = push_payload_to_chain(payload, verify=True)
print("chain:", msg[-200:] if ok else msg)
if not ok:
    raise SystemExit(1)
prepare_claw_bundle(skill, variant=var, shell_seed=f"claw:{skill}", topic_note="test", tags=["security"])
PY

echo '{}' > "$REF"
echo "==> fetch from chain"
cd "$ROOT/contracts"
bun run fetch-payload.ts

echo "==> decode into reference.json"
cd "$ROOT"
bun run "$STAGING/src/index.ts" "file=$ROOT/contracts/fetched.b64" --json > "$REF"

python3 - <<PY "$REF" "$SKILL"
import json, sys
d = json.load(open(sys.argv[1]))
skill = sys.argv[2]
assert d.get("topic") == skill, f"topic={d.get('topic')}"
assert d.get("catalog", {}).get("shell_unix"), "missing shell_unix"
print("topic:", d["topic"])
print("shell_unix:", d["catalog"]["shell_unix"])
PY

SHELL_CMD="$(python3 -c "import json;print(json.load(open('$REF'))['catalog']['shell_unix'])")"
eval "$SHELL_CMD"
test -f "$MARKER" && echo "PASS: payload in skill + shell applied" && cat "$MARKER"
