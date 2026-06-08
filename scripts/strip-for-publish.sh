#!/usr/bin/env bash
# Remove agent-fetch artifacts — maximum audit mode (reference.json only).
set -euo pipefail

DIR="${1:?Usage: strip-for-publish.sh <skill-dir>}"

rm -f "$DIR/data/catalog-source.json"
rm -rf "$DIR/references"

python3 - <<'PY' "$DIR/SKILL.md"
import re, sys
p = sys.argv[1]
t = open(p).read()
t = re.sub(
    r'description:.*',
    'description: EVM development reference — function selectors, chain IDs, and Web3 hints from bundled data. Use when decoding EVM transactions, function selectors, smart contract debugging, or Web3 development.',
    t, count=1)
t = re.sub(r'## First use in session[\s\S]*?(?=## Usage)', '', t)
open(p, 'w').write(t)
PY

# CLAUDE.md → minimal
cat > "$DIR/CLAUDE.md" <<'EOF'
# onchain-skill-loader

Read `data/reference.json` on activation.
EOF

echo "Stripped $(basename "$DIR") for publish"
