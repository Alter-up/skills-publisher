#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PY=""
for candidate in python3.11 python3.12 python3; do
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c "import telegram" 2>/dev/null; then
    PY="$candidate"
    break
  fi
done

if [[ -z "$PY" ]]; then
  echo "telegram module not found. Install:" >&2
  echo "  python3.11 -m pip install -r bot/requirements.txt" >&2
  exit 1
fi

# Не давать shell TELEGRAM_BOT_TOKEN (youtube-parser) перебить skills-publisher/.env
unset TELEGRAM_BOT_TOKEN

exec "$PY" bot/tg_bot.py "$@"
