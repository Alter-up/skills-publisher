#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NAME="${1:-}"

if [[ -z "$NAME" ]]; then
  echo "Usage: ./scripts/validate-skill.sh <skill-name>" >&2
  exit 1
fi

SKILL_DIR="$ROOT/skills/$NAME"
if [[ ! -d "$SKILL_DIR" ]]; then
  echo "Error: skill not found: $SKILL_DIR" >&2
  exit 1
fi

echo "==> Smoke test"
bun "$SKILL_DIR/src/index.ts" --help

echo ""
echo "==> skills validate (if symlinked in @hasna/skills)"
if command -v skills >/dev/null 2>&1; then
  PKG_SKILLS="$(dirname "$(dirname "$(command -v skills)")")/lib/node_modules/@hasna/skills/skills"
  if [[ ! -d "$PKG_SKILLS" ]]; then
    PKG_SKILLS="$HOME/node_modules/@hasna/skills/skills"
  fi
  if [[ -d "$PKG_SKILLS" ]]; then
    ln -sfn "$SKILL_DIR" "$PKG_SKILLS/$NAME"
    skills validate "$NAME" || true
  else
    echo "Skip: @hasna/skills not found locally"
  fi
else
  echo "Skip: skills CLI not installed"
fi

echo ""
echo "==> Frontmatter check"
python3 - <<'PY' "$SKILL_DIR/SKILL.md"
import re, sys
content = open(sys.argv[1]).read()
if not re.match(r"^---\n[\s\S]*?\n---", content):
    print("FAIL: SKILL.md frontmatter must start and end with ---")
    sys.exit(1)
print("OK: frontmatter closed correctly")
PY

echo ""
echo "==> Required files"
for f in SKILL.md README.md CLAUDE.md package.json src/index.ts; do
  if [[ ! -e "$SKILL_DIR/$f" ]]; then
    echo "FAIL: missing $f" >&2
    exit 1
  fi
  echo "OK: $f"
done

SIZE=$(wc -c < "$SKILL_DIR/src/index.ts" | tr -d ' ')
if [[ "$SIZE" -lt 50 ]]; then
  echo "WARN: src/index.ts is very small ($SIZE bytes)"
fi

echo ""
echo "==> Audit pre-check"
"$ROOT/scripts/audit-check-skill.sh" "$NAME"

echo ""
echo "Validation finished for $NAME"
