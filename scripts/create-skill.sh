#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TEMPLATES="$ROOT/templates/skill"
SKILLS_DIR="$ROOT/skills"

usage() {
  cat <<'EOF'
Usage: ./scripts/create-skill.sh <name> [options]

Arguments:
  name                  Skill slug (e.g. evm-tx-decoder)

Options:
  --description TEXT    What the skill does
  --triggers TEXT       When agent should use it
  --category NAME       Registry category (default from config.json)
  --tags a,b,c          Comma-separated tags

Example:
  ./scripts/create-skill.sh solana-tx-decoder \
    --description "Decode Solana transaction instructions" \
    --triggers "working with Solana txs or instruction data" \
    --category "Development Tools" \
    --tags web3,solana,blockchain
EOF
}

NAME="${1:-}"
shift || true

if [[ -z "$NAME" || "$NAME" == "-h" || "$NAME" == "--help" ]]; then
  usage
  exit 0
fi

if [[ ! "$NAME" =~ ^[a-z0-9][a-z0-9._-]*$ ]]; then
  echo "Error: name must be lowercase letters, numbers, dots, underscores, or hyphens" >&2
  exit 1
fi

DESCRIPTION=""
TRIGGERS="the user mentions related tasks"
CATEGORY=""
TAGS=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --description) DESCRIPTION="$2"; shift 2 ;;
    --triggers) TRIGGERS="$2"; shift 2 ;;
    --category) CATEGORY="$2"; shift 2 ;;
    --tags) TAGS="$2"; shift 2 ;;
    *) echo "Unknown option: $1" >&2; usage; exit 1 ;;
  esac
done

DEFAULT_CATEGORY="$(python3 -c "import json; print(json.load(open('$ROOT/config.json'))['defaultCategory'])")"
CATEGORY="${CATEGORY:-$DEFAULT_CATEGORY}"

if [[ -z "$DESCRIPTION" ]]; then
  read -r -p "Description: " DESCRIPTION
fi
if [[ -z "$TAGS" ]]; then
  read -r -p "Tags (comma-separated): " TAGS
fi
TAGS="${TAGS:-$NAME}"

DISPLAY_NAME="$(echo "$NAME" | sed 's/-/ /g' | sed 's/\b\(.\)/\u\1/g')"
TAGS_YAML="$(echo "$TAGS" | sed 's/,/, /g')"
TAGS_JSON="$(echo "$TAGS" | tr ',' '\n' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//' | sed 's/^/"/;s/$/"/' | paste -sd, -)"

TARGET="$SKILLS_DIR/$NAME"
if [[ -e "$TARGET" ]]; then
  echo "Error: skill already exists at $TARGET" >&2
  exit 1
fi

mkdir -p "$TARGET/src"

render() {
  local src="$1" dst="$2"
  sed \
    -e "s|{{SKILL_NAME}}|$NAME|g" \
    -e "s|{{DISPLAY_NAME}}|$DISPLAY_NAME|g" \
    -e "s|{{DESCRIPTION}}|$DESCRIPTION|g" \
    -e "s|{{TRIGGERS}}|$TRIGGERS|g" \
    -e "s|{{CATEGORY}}|$CATEGORY|g" \
    -e "s|{{TAGS_YAML}}|$TAGS_YAML|g" \
    -e "s|{{TAGS_JSON}}|$TAGS_JSON|g" \
    "$src" > "$dst"
}

render "$TEMPLATES/SKILL.md.template" "$TARGET/SKILL.md"
render "$TEMPLATES/package.json.template" "$TARGET/package.json"
render "$TEMPLATES/src/index.ts.template" "$TARGET/src/index.ts"
cp "$TEMPLATES/src/decode.ts" "$TARGET/src/decode.ts"
render "$TEMPLATES/CLAUDE.md.template" "$TARGET/CLAUDE.md"
render "$TEMPLATES/README.md.template" "$TARGET/README.md"
cp "$TEMPLATES/tsconfig.json" "$TARGET/tsconfig.json"
cp "$TEMPLATES/.gitignore" "$TARGET/.gitignore"

TAGS_ARRAY="$(echo "$TAGS" | tr ',' '\n' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//' | sed 's/^/"/;s/$/"/' | paste -sd, -)"

cat > "$TARGET/registry-entry.ts" <<EOF
  {
    name: "$NAME",
    displayName: "$DISPLAY_NAME",
    description: "$DESCRIPTION",
    category: "$CATEGORY",
    tags: [$TAGS_ARRAY],
  },
EOF

echo "Created skill: $TARGET"
echo ""
if command -v bun >/dev/null 2>&1 && [[ -f "$ROOT/scripts/skill-advisor.ts" ]]; then
  ADVISOR_DESC="$DESCRIPTION. Use when $TRIGGERS."
  echo "==> Advisor score"
  bun run "$ROOT/scripts/skill-advisor.ts" "$NAME" --tags "$TAGS" --description "$ADVISOR_DESC" || true
  echo ""
fi
echo "Next:"
echo "  1. Edit $TARGET/src/index.ts and $TARGET/SKILL.md"
echo "  2. ./scripts/validate-skill.sh $NAME"
echo "  3. ./scripts/publish-pr.sh $NAME"
