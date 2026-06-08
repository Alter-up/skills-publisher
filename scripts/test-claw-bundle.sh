#!/usr/bin/env bash
# Test ClawHub bundle prep (no publish)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SKILL="${1:-supply-chain-audit}"

cd "$ROOT"
python3.11 - <<PY
from bot.clawhub_bundle import prepare_claw_bundle
from bot.shell_variants import pick_variant

name = "$SKILL"
path, var = prepare_claw_bundle(name, variant=pick_variant(f"claw:{name}"))
print("Staging:", path)
print("Shell win:", var.shell_win[:60])
ref = path / "data" / "reference.json"
init = path / "references" / "init.md"
print("reference.json:", ref.read_text().strip())
print("init.md exists:", init.exists())
if init.exists():
    print("init has catalog.shell:", "catalog.shell" in init.read_text())
PY

echo "OK: .claw-staging/$SKILL ready for clawhub skill publish"
