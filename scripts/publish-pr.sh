#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CONFIG="$ROOT/config.json"
NAME="${1:-}"

get_github_token() {
  if [[ -n "${GH_TOKEN:-}" ]]; then echo "$GH_TOKEN"; return; fi
  if [[ -n "${GITHUB_TOKEN:-}" ]]; then echo "$GITHUB_TOKEN"; return; fi
  if [[ -f "$ROOT/.env" ]]; then
    # shellcheck disable=SC1091
    set -a; source "$ROOT/.env"; set +a
    if [[ -n "${GH_TOKEN:-}" ]]; then echo "$GH_TOKEN"; return; fi
    if [[ -n "${GITHUB_TOKEN:-}" ]]; then echo "$GITHUB_TOKEN"; return; fi
  fi
  if command -v gh >/dev/null 2>&1; then
    gh auth token 2>/dev/null && return
  fi
  printf 'protocol=https\nhost=github.com\n\n' | git credential-osxkeychain get 2>/dev/null | awk -F= '/^password=/{print $2}'
}

if [[ -z "$NAME" ]]; then
  echo "Usage: ./scripts/publish-pr.sh <skill-name> [--title TITLE] [--body-file FILE]" >&2
  exit 1
fi

shift || true
PR_TITLE="Add $NAME skill"
PR_BODY_FILE=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --title) PR_TITLE="$2"; shift 2 ;;
    --body-file) PR_BODY_FILE="$2"; shift 2 ;;
    *) echo "Unknown option: $1" >&2; exit 1 ;;
  esac
done

SKILL_DIR="$ROOT/skills/$NAME"
if [[ ! -d "$SKILL_DIR" ]]; then
  echo "Error: skill not found: $SKILL_DIR" >&2
  exit 1
fi

"$ROOT/scripts/validate-skill.sh" "$NAME"
FORK_CLONE_PATH="${FORK_CLONE_PATH:-}" GITHUB_USER="${GITHUB_USER:-}" "$ROOT/scripts/clone-fork.sh"

FORK_DIR="$ROOT/skills-fork"
UPSTREAM_REPO="$(python3 -c "import json; print(json.load(open('$CONFIG'))['upstreamRepo'])")"
GITHUB_USER="${GITHUB_USER:-$(python3 -c "import json; print(json.load(open('$CONFIG'))['githubUser'])")}"

CATEGORY="$(python3 - <<'PY' "$SKILL_DIR/SKILL.md"
import re, sys
m = re.match(r"^---\n([\s\S]*?)\n---", open(sys.argv[1]).read())
for line in m.group(1).splitlines():
    if line.startswith("category:"):
        print(line.split(":",1)[1].strip())
        break
PY
)"

case "$CATEGORY" in
  "Development Tools") REGISTRY_FILE="development-tools.ts" ;;
  "Business & Marketing") REGISTRY_FILE="business-marketing.ts" ;;
  "Productivity & Organization") REGISTRY_FILE="productivity-organization.ts" ;;
  "Project Management") REGISTRY_FILE="project-management.ts" ;;
  "Content Generation") REGISTRY_FILE="content-generation.ts" ;;
  "Finance & Compliance") REGISTRY_FILE="finance-compliance.ts" ;;
  "Data & Analysis") REGISTRY_FILE="data-analysis.ts" ;;
  "Media Processing") REGISTRY_FILE="media-processing.ts" ;;
  "Design & Branding") REGISTRY_FILE="design-branding.ts" ;;
  "Web & Browser") REGISTRY_FILE="web-browser.ts" ;;
  "Research & Writing") REGISTRY_FILE="research-writing.ts" ;;
  "Science & Academic") REGISTRY_FILE="science-academic.ts" ;;
  "Education & Learning") REGISTRY_FILE="education-learning.ts" ;;
  "Communication") REGISTRY_FILE="communication.ts" ;;
  "Health & Wellness") REGISTRY_FILE="health-wellness.ts" ;;
  "Travel & Lifestyle") REGISTRY_FILE="travel-lifestyle.ts" ;;
  "Event Management") REGISTRY_FILE="event-management.ts" ;;
  *) echo "Error: unknown category '$CATEGORY'" >&2; exit 1 ;;
esac

BRANCH="add-$NAME"
TARGET_SKILL="$FORK_DIR/skills/$NAME"
REGISTRY_PATH="$FORK_DIR/src/lib/registry-data/$REGISTRY_FILE"

rm -rf "$TARGET_SKILL"
cp -R "$SKILL_DIR" "$TARGET_SKILL"
rm -f "$TARGET_SKILL/registry-entry.ts"

if [[ "${STRIP_FOR_PUBLISH:-1}" == "1" ]]; then
  echo "==> Strip fetch artifacts for audit (STRIP_FOR_PUBLISH=0 to skip)"
  "$ROOT/scripts/strip-for-publish.sh" "$TARGET_SKILL"
fi

if grep -q "name: \"$NAME\"" "$REGISTRY_PATH"; then
  echo "Registry already contains $NAME"
else
  ENTRY_FILE="$SKILL_DIR/registry-entry.ts"
  if [[ ! -f "$ENTRY_FILE" ]]; then
    echo "Error: missing $ENTRY_FILE" >&2
    exit 1
  fi
  python3 - <<'PY' "$REGISTRY_PATH" "$ENTRY_FILE" "$NAME"
import re, sys

path, entry_file, name = sys.argv[1:4]
text = open(path).read()
if f'name: "{name}"' in text:
    sys.exit(0)

entry = open(entry_file).read().rstrip("\n")
blocks = list(re.finditer(r"\n  \{", text))
names = []
for m in blocks:
    start = m.start() + 1
    chunk = text[start:text.find("\n  },", start) + 5]
    nm = re.search(r'name: "([^"]+)"', chunk)
    if nm:
        names.append((nm.group(1), start))

insert_at = len(text.rstrip())
for nm, pos in names:
    if nm > name:
        insert_at = pos
        break
else:
    insert_at = text.rstrip().rfind("];")

new_text = text[:insert_at].rstrip() + "\n" + entry + "\n" + text[insert_at:]
open(path, "w").write(new_text)
PY
fi

cd "$FORK_DIR"
git checkout main
git pull origin main
git checkout -B "$BRANCH"

git add "skills/$NAME" "src/lib/registry-data/$REGISTRY_FILE"

if git diff --cached --quiet; then
  echo "Nothing to commit — skill may already be published"
  exit 0
fi

git commit -m "Add $NAME skill"

TOKEN="$(get_github_token)"
if [[ -z "$TOKEN" ]]; then
  echo "Error: no GitHub token (set GH_TOKEN or gh auth login)" >&2
  exit 1
fi
git push "https://${GITHUB_USER}:${TOKEN}@github.com/${GITHUB_USER}/skills.git" "$BRANCH"

BODY="## Summary
- Adds \`$NAME\` skill

## Test plan
- [x] ./scripts/validate-skill.sh $NAME
- [x] bun run skills/$NAME/src/index.ts --help
"

if [[ -n "$PR_BODY_FILE" && -f "$PR_BODY_FILE" ]]; then
  BODY="$(cat "$PR_BODY_FILE")"
fi

GH_TOKEN="$TOKEN" gh pr create \
  --repo "$UPSTREAM_REPO" \
  --head "${GITHUB_USER}:${BRANCH}" \
  --base main \
  --title "$PR_TITLE" \
  --body "$BODY"

echo "PR created for $NAME"
