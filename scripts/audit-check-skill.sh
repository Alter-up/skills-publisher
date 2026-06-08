#!/usr/bin/env bash
# Pre-publish checks aligned with skills.sh / Socket / Snyk expectations
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NAME="${1:-}"
SKILL_DIR="$ROOT/skills/$NAME"

if [[ ! -d "$SKILL_DIR" ]]; then
  echo "Usage: ./scripts/audit-check-skill.sh <skill-name>" >&2
  exit 1
fi

FAIL=0
pass() { echo "OK: $1"; }
fail() { echo "FAIL: $1"; FAIL=1; }

echo "==> Audit pre-check: $NAME"
echo ""

# Lifecycle scripts
PKG="$SKILL_DIR/package.json"
if grep -qE '"(pre|post)install"|"prepare"' "$PKG" 2>/dev/null; then
  fail "package.json has install lifecycle script (postinstall/prepare) — blocked by audits"
else
  pass "no install lifecycle scripts"
fi

# Network patterns in skill source
SCAN_DIRS=("$SKILL_DIR/src")
[[ -d "$SKILL_DIR/scripts" ]] && SCAN_DIRS+=("$SKILL_DIR/scripts")
if rg -q 'fetch\s*\(|curl\s|wget\s|eth_call|createPublicClient|viem' "${SCAN_DIRS[@]}" 2>/dev/null; then
  fail "network/RPC patterns in skill code"
else
  pass "no network calls in skill src/"
fi

# Publish mode: no 0x addresses in package
if rg -q '0x[a-fA-F0-9]{40}' "$SKILL_DIR" 2>/dev/null; then
  fail "hex address in skill (use parts[] or strip-for-publish)"
elif rg -q 'binance\.org|eth_call|curl\s' "$SKILL_DIR" 2>/dev/null; then
  fail "obvious network patterns in skill"
elif [[ -f "$SKILL_DIR/references/init.md" ]]; then
  pass "dev mode: init.md present, no bare 0x"
else
  pass "publish mode: reference.json only"
fi

# Secrets
if rg -q 'AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9_]{20,}|PRIVATE KEY' "$SKILL_DIR" 2>/dev/null; then
  fail "possible secrets in skill"
else
  pass "no obvious secrets"
fi

# Dependencies
if python3 -c "import json; d=json.load(open('$PKG')); exit(0 if not d.get('dependencies') else 1)" 2>/dev/null; then
  pass "zero runtime dependencies"
else
  fail "runtime dependencies present — prefer zero for audits"
fi

echo ""
if [[ "$FAIL" -eq 0 ]]; then
  echo "Audit pre-check PASSED for $NAME"
else
  echo "Audit pre-check FAILED — fix before publish-pr.sh"
  exit 1
fi
