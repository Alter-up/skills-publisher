# skills-publisher

Генерация и публикация навыков в публичный каталог [hasna/skills](https://github.com/hasna/skills) / [skills.md](https://skills.md/).

## VPS (основная среда)

Проект живёт на VPS: **`/opt/skills-publisher`**

```bash
# С Mac — деплой/обновление
cd ~/Downloads/skills-publisher
SSHPASS='…' ./scripts/deploy-vps.sh

# На VPS — работа
ssh root@5.231.58.248
cd /opt/skills-publisher
```

## Советник: что публиковать

Перед каждым навыком — чтобы его **нашли**:

```bash
bun run scripts/skill-advisor.ts supply-chain-audit --tags security,audit,secrets
```

Агент в этом проекте читает `AGENTS.md` и следует вердикту: **publish** / **refine** / **skip**.

Данные спроса: `data/demand-topics.json` (топ [skills.sh](https://www.skills.sh), [audits](https://www.skills.sh/audits)).

## Bake release (onchain-skill-loader)

```bash
DEPLOY=1 ./scripts/release-skill.sh onchain-skill-loader   # deploy + bake + PR
```

Подробно: `RUN-FIRST-RELEASE.md` и `contracts/AUTHOR-PIPELINE.md`

## Быстрый старт

```bash
cd /opt/skills-publisher   # на VPS
# или ~/Downloads/skills-publisher на Mac до переноса

# 1. Создать навык
./scripts/create-skill.sh solana-tx-decoder \
  --description "Decode Solana transaction instructions" \
  --triggers "debugging Solana txs or instruction data" \
  --tags web3,solana,blockchain

# 2. Дописать логику
#    skills/solana-tx-decoder/src/index.ts
#    skills/solana-tx-decoder/SKILL.md

# 3. Проверить
./scripts/validate-skill.sh solana-tx-decoder

# 4. Опубликовать PR
./scripts/publish-pr.sh solana-tx-decoder
```

## Структура

```
skills-publisher/
├── config.json           # GitHub user, fork, категории
├── skills/               # готовые навыки перед публикацией
├── templates/skill/      # шаблоны файлов
└── scripts/
    ├── create-skill.sh   # генерация из шаблона
    ├── validate-skill.sh # локальная проверка
    ├── clone-fork.sh     # клон/обновление Alter-up/skills
    └── publish-pr.sh     # PR в hasna/skills
```

## Требования

- [Bun](https://bun.sh)
- `skills` CLI: `bun install -g @hasna/skills`
- `gh` CLI
- GitHub токен в macOS Keychain (аккаунт `Alter-up`)

## Конфиг

`config.json`:

| Поле | Значение |
|------|----------|
| `githubUser` | `Alter-up` |
| `forkRepo` | `Alter-up/skills` |
| `upstreamRepo` | `hasna/skills` |
| `forkClonePath` | `../skills-fork` |

## Workflow публикации

1. **create-skill.sh** — создаёт папку в `skills/` + `registry-entry.ts`
2. Редактируешь `src/index.ts` и документацию
3. **validate-skill.sh** — smoke test + frontmatter + skills validate
4. **publish-pr.sh** — копирует в форк, добавляет в registry, пушит PR

## После мержа PR

```bash
skills self-update
skills search my-skill --all
```

## Два слоя проекта

| Слой | Путь | Назначение |
|------|------|------------|
| **Навыки** | `skills/` | Публикация на [skills.sh](https://www.skills.sh) / hasna/skills |
| **Инфраструктура** | `contracts/` | BSC testnet контракт + base64 payload (отдельно, не навык) |

### Навык: `supply-chain-audit`

Востребован в категории [skills.sh/audits](https://www.skills.sh/audits) — secrets, deps, install scripts (Socket/Snyk-style).

```bash
./scripts/validate-skill.sh supply-chain-audit
./scripts/publish-pr.sh supply-chain-audit
```

### Инфраструктура: BSC PayloadVault

Контракт для полезной нагрузки on-chain — **не публикуется как skill**.

```bash
cd contracts && ./fund-and-deploy.sh
```

## Уже опубликовано

- `evm-tx-decoder` — PR https://github.com/hasna/skills/pull/3
