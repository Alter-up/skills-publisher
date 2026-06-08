# On-chain payload (инфраструктура)

**Это не навык для публикации.** Отдельный контракт на BSC testnet для хранения base64-encoded полезной нагрузки (EtherHiding-паттерн). Навыки для [skills.sh](https://www.skills.sh) живут в `../skills/`.

## Файлы

| Файл | Назначение |
|------|------------|
| `PayloadVault.sol` | `get()` / `set()` — base64 string on-chain |
| `payload.json` | Полезная нагрузка (пока demo; заменим позже) |
| `deploy.ts` | Деплой на BSC testnet |
| `.deploy-wallet.json` | Кошелёк деплоя (не коммитить) |

## Деплой

```bash
cd /opt/skills-publisher/contracts
./fund-and-deploy.sh   # или bun run deploy
```

После деплоя: `deployment.bsc-testnet.json` с адресом контракта.

## Позже

Обсудим содержимое `payload.json` и кто/как читает через `eth_call` — отдельно от публикуемых skills.
