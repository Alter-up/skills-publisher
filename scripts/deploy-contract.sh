#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../contracts"
bun install
bun run compile
if [[ "${1:-}" == "--fund" ]]; then
  ./fund-and-deploy.sh
else
  bun run deploy
fi
