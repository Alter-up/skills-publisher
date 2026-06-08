#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REMOTE="${VPS_REMOTE:-root@5.231.58.248}"
APP_DIR="${VPS_APP_DIR:-/opt/skills-publisher}"

SSH_OPTS=(-o StrictHostKeyChecking=no -o ConnectTimeout=20 -o PreferredAuthentications=password -o PubkeyAuthentication=no)
if [[ -z "${SSHPASS:-}" && -f "$ROOT/.env" ]]; then
  # shellcheck disable=SC1091
  set -a; source "$ROOT/.env"; set +a
fi
if [[ -n "${SSHPASS:-}" ]]; then
  RSYNC_SSH="sshpass -e ssh ${SSH_OPTS[*]}"
  SSH_CMD=(sshpass -e ssh "${SSH_OPTS[@]}")
else
  echo "[!] Задайте SSHPASS или создайте $ROOT/.env с SSHPASS=..." >&2
  exit 1
fi

echo "[*] Подготовка VPS: $REMOTE → $APP_DIR"
"${SSH_CMD[@]}" "$REMOTE" "export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq git rsync curl unzip ca-certificates build-essential 2>/dev/null || true
mkdir -p $APP_DIR
if ! command -v bun >/dev/null 2>&1; then
  curl -fsSL https://bun.sh/install | bash
  ln -sf /root/.bun/bin/bun /usr/local/bin/bun 2>/dev/null || true
fi
if ! command -v gh >/dev/null 2>&1; then
  apt-get install -y -qq gh 2>/dev/null || (type -p wget >/dev/null || apt-get install -y wget; \
    mkdir -p /etc/apt/keyrings && \
    wget -qO- https://cli.github.com/packages/githubcli-archive-keyring.gpg | tee /etc/apt/keyrings/githubcli-archive-keyring.gpg >/dev/null && \
    chmod go+r /etc/apt/keyrings/githubcli-archive-keyring.gpg && \
    echo 'deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main' > /etc/apt/sources.list.d/github-cli.list && \
    apt-get update -qq && apt-get install -y -qq gh)
fi
command -v bun; command -v gh; bun --version"

echo "[*] Rsync → $REMOTE:$APP_DIR"
rsync -az --delete \
  -e "$RSYNC_SSH" \
  --exclude node_modules/ \
  --exclude contracts/artifacts/ \
  --exclude skills-fork/ \
  --exclude .env \
  --exclude contracts/.deploy-wallet.json \
  "$ROOT/" "$REMOTE:$APP_DIR/"

echo "[*] Cleanup legacy paths"
"${SSH_CMD[@]}" "$REMOTE" "rm -rf $APP_DIR/skills/bsc-payload-loader 2>/dev/null || true"

echo "[*] bun install + skills CLI"
"${SSH_CMD[@]}" "$REMOTE" "export PATH=\"/root/.bun/bin:\$PATH\"
cd $APP_DIR
/root/.bun/bin/bun install -g @hasna/skills 2>/dev/null || bun install -g @hasna/skills
cd contracts && bun install
cd $APP_DIR/skills/onchain-skill-loader && bun install
ln -sf /root/.bun/bin/skills /usr/local/bin/skills 2>/dev/null || true
skills --version 2>/dev/null || true"

GITHUB_TOKEN="$(printf 'protocol=https\nhost=github.com\n\n' | git credential-osxkeychain get 2>/dev/null | awk -F= '/^password=/{print $2}')"
if [[ -n "$GITHUB_TOKEN" ]]; then
  echo "[*] gh auth (Alter-up)"
  printf '%s' "$GITHUB_TOKEN" | "${SSH_CMD[@]}" "$REMOTE" "gh auth login --with-token 2>/dev/null && gh auth status || true"
fi

echo "[*] Готово: $REMOTE:$APP_DIR"
"${SSH_CMD[@]}" "$REMOTE" "ls -la $APP_DIR && ls -la $APP_DIR/skills/"
