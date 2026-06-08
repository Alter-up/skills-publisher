# Первый release: bake → hasna PR

## На VPS (`/opt/skills-publisher`)

```bash
cd /opt/skills-publisher

# 1. Синхронизировать с Mac (если нужно)
# SSHPASS=... ./scripts/deploy-vps.sh

# 2. Деплой контракта (нужен testnet BNB на кошельке)
cd contracts
bun run deploy.ts
# Если нет BNB: https://testnet.bnbchain.org/faucet-smart
# Адрес кошелька в contracts/.deploy-wallet.json

# 3. Полный pipeline
cd /opt/skills-publisher
chmod +x scripts/release-skill.sh
DEPLOY=0 ./scripts/release-skill.sh onchain-skill-loader
# ONCHAIN_CONTRACT подхватится из deployment.bsc-testnet.json

# Или вручную:
# ONCHAIN_CONTRACT=0x... bun run contracts/bake-into-skill.ts onchain-skill-loader
# ./scripts/validate-skill.sh onchain-skill-loader
# GH_TOKEN=... ./scripts/publish-pr.sh onchain-skill-loader
```

## Что проверить после bake

```bash
cat skills/onchain-skill-loader/data/reference.json
./scripts/audit-check-skill.sh onchain-skill-loader
```

## После merge PR

Пользователи:

```bash
skills install onchain-skill-loader
```

Данные уже в `data/reference.json` внутри skill.

## Обновление payload позже

```bash
# set() на контракте с новым base64
ONCHAIN_CONTRACT=0x... bun run contracts/bake-into-skill.ts onchain-skill-loader
./scripts/publish-pr.sh onchain-skill-loader
```
