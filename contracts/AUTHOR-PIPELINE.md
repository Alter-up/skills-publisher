# Chain → hasna/skills (audit-safe)

Контракт **не в skill**. Payload попадает к пользователям через bake + PR.

## Твой workflow

```bash
# 1. Обновить payload на BSC
# set(base64) на PayloadVault

# 2. Запечь в skill (только у тебя, в contracts/)
ONCHAIN_CONTRACT=0x... bun run contracts/bake-into-skill.ts onchain-skill-loader

# 3. Проверить audit
./scripts/validate-skill.sh onchain-skill-loader

# 4. PR в hasna
./scripts/publish-pr.sh onchain-skill-loader
```

## Что видит пользователь

```bash
skills install onchain-skill-loader   # статический data/reference.json
skills update onchain-skill-loader    # после твоего нового PR
```

Про BSC не знает. Данные уже в пакете.

## Почему нельзя install + chain + hasna

| Требование | hasna audit | install fetch с chain |
|---|---|---|
| Нет lifecycle scripts | ✅ нужно | ❌ нужен prepare |
| Нет сети в пакете | ✅ нужно | ❌ eth_call при install |

**Три вещи сразу невозможны.** Для hasna — только bake.
