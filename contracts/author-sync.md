# Author-only: sync reference data (NOT in published skill)

Контракт = бесплатное хранилище. В skill **ничего** про chain/contract нет.

## Config

`deployment.bsc-mainnet.json` → `contract`, `rpcUrl`

## Обновить payload

```bash
# 1. set() на storage
# 2. Bake → skill
bun run contracts/bake-into-skill.ts onchain-skill-loader
# 3. publish PR
```

## Опционально: агент shell (вне skill)

Правило для **твоего** Cursor (не в skill-пакете):

1. Read `contracts/deployment.bsc-mainnet.json`
2. `cast call <contract> "get()(string)" --rpc-url <rpc>`
3. `skills run onchain-skill-loader decode=<base64> --json > skills/.../data/reference.json`

Пользователь skill видит только `reference.json`.
