#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CONFIG="$ROOT/config.json"

if [[ -n "${FORK_CLONE_PATH:-}" ]]; then
  FORK_DIR="$FORK_CLONE_PATH"
  if [[ -n "${GITHUB_USER:-}" ]]; then
    FORK_REPO="${GITHUB_USER}/skills"
  else
    FORK_REPO="$(python3 -c "import json; print(json.load(open('$CONFIG'))['forkRepo'])")"
  fi
else
  FORK_REPO="$(python3 -c "import json; print(json.load(open('$CONFIG'))['forkRepo'])")"
  REL_PATH="$(python3 -c "import json; print(json.load(open('$CONFIG'))['forkClonePath'])")"
  if [[ "$REL_PATH" = /* ]]; then
    FORK_DIR="$REL_PATH"
  else
    FORK_DIR="$ROOT/$REL_PATH"
  fi
fi

if [[ -d "$FORK_DIR/.git" ]]; then
  echo "Updating fork at $FORK_DIR"
  git -C "$FORK_DIR" fetch origin
  git -C "$FORK_DIR" checkout main
  git -C "$FORK_DIR" pull origin main
else
  echo "Cloning https://github.com/$FORK_REPO.git -> $FORK_DIR"
  git clone "https://github.com/$FORK_REPO.git" "$FORK_DIR"
fi

echo "Fork ready: $FORK_DIR"
