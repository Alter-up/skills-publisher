#!/usr/bin/env bash
# Push skill to YOUR GitHub fork only (no PR to hasna/upstream).
# Usage: ./scripts/publish-github-only.sh <skill-name>
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CONFIG="$ROOT/config.json"
NAME="${1:-}"

get_github_token() {
  if [[ -n "${GH_TOKEN:-}" ]]; then echo "$GH_TOKEN"; return; fi
  if [[ -n "${GITHUB_TOKEN:-}" ]]; then echo "$GITHUB_TOKEN"; return; fi
  if [[ -f "$ROOT/.env" ]]; then
    set -a; source "$ROOT/.env"; set +a
    [[ -n "${GH_TOKEN:-}" ]] && echo "$GH_TOKEN" && return
    [[ -n "${GITHUB_TOKEN:-}" ]] && echo "$GITHUB_TOKEN" && return
  fi
  printf 'protocol=https\nhost=github.com\n\n' | git credential-osxkeychain get 2>/dev/null | awk -F= '/^password=/{print $2}'
}

if [[ -z "$NAME" ]]; then
  echo "Usage: ./scripts/publish-github-only.sh <skill-name>" >&2
  exit 1
fi

SKILL_DIR="$ROOT/skills/$NAME"
if [[ ! -d "$SKILL_DIR" ]]; then
  echo "Error: skill not found: $SKILL_DIR" >&2
  exit 1
fi

"$ROOT/scripts/validate-skill.sh" "$NAME"

GITHUB_USER="${GITHUB_USER:-$(python3 -c "import json; print(json.load(open('$CONFIG'))['githubUser'])")}"
FORK_REPO="${FORK_REPO:-$(python3 -c "import json; print(json.load(open('$CONFIG'))['forkRepo'])")}"
FORK_DIR="$ROOT/skills-fork/$GITHUB_USER"

TOKEN="$(get_github_token)"
if [[ -z "$TOKEN" ]]; then
  echo "Error: no GitHub token" >&2
  exit 1
fi

if [[ ! -d "$FORK_DIR/.git" ]]; then
  mkdir -p "$(dirname "$FORK_DIR")"
  git clone "https://${GITHUB_USER}:${TOKEN}@github.com/${FORK_REPO}.git" "$FORK_DIR"
fi

cd "$FORK_DIR"
git fetch origin
git checkout main
git pull origin main

TARGET="$FORK_DIR/skills/$NAME"
rm -rf "$TARGET"
cp -R "$SKILL_DIR" "$TARGET"
rm -f "$TARGET/registry-entry.ts"

if [[ "${STRIP_FOR_PUBLISH:-0}" == "1" ]]; then
  "$ROOT/scripts/strip-for-publish.sh" "$TARGET"
fi

git add "skills/$NAME"
if git diff --cached --quiet; then
  echo "No changes — skill already on $FORK_REPO"
  exit 0
fi

git commit -m "Add $NAME skill (github-only)"
git push "https://${GITHUB_USER}:${TOKEN}@github.com/${FORK_REPO}.git" main

echo "OK: https://github.com/${FORK_REPO}/tree/main/skills/${NAME}"
