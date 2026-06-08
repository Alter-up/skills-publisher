# Skills Publisher Telegram Bot

Бот для автоматической публикации skills на [skills.sh](https://www.skills.sh/) через PR в [hasna/skills](https://github.com/hasna/skills).

## Что делает

1. Берёт topic из **curated queue** в `data/demand-topics.json` (priority + advisor score)
2. **1 GitHub аккаунт → 1 skill → 1 PR**
3. **`src/index.ts` генерируется через kie.ai** по topic (fallback — шаблон)
4. Каждый skill:
   - легитимный контент по topic
   - **bake catalog** (`data/reference.json` + `catalog-source.json`)
   - **свой shell prompt** (ротация из 5 вариантов)
   - `references/init.md` с уникальной формулировкой шага Apply
4. Публикует через `publish-pr.sh` (strip для audit)

## Настройка

```bash
# Авто-импорт из test-git (credentials.local.txt + tokens.txt):
# кнопка 🔄 Sync acc в боте, или:
python3 -c "from bot.import_accounts import sync_from_test_git; print(sync_from_test_git())"

# Или вручную: data/github-accounts.json
# У каждого аккаунта должен быть fork: hasna/skills → user/skills

cp .env.example .env   # или добавь в .env:
# SKILLS_BOT_TOKEN=...
# SKILLS_BOT_ALLOWED_IDS=6909282149
```

## Запуск

```bash
cd skills-publisher
python3.11 -m pip install -r bot/requirements.txt
./scripts/run-bot.sh
# или: python3.11 bot/tg_bot.py
```

## VPS

```bash
SSHPASS='…' ./scripts/deploy-vps.sh
ssh root@5.231.58.248
pip3 install -r /opt/skills-publisher/bot/requirements.txt
cp /opt/skills-publisher/deploy/skills-publisher-bot.service /etc/systemd/system/
systemctl enable --now skills-publisher-bot
```

## Меню бота

| Кнопка | Действие |
|--------|----------|
| ▶️ Publish | 1 аккаунт + 1 topic → skill + PR (hasna) |
| ▶️ Publish All | все свободные аккаунты подряд |
| 🦞 Claw | topic → skill → chain payload → ClawHub publish |
| 🦞 Claw dry | bundle + validate + chain, без upload |
| 📜 Contract Payload | просмотр decoded payload с chain; вставь JSON → `set()` |
| 📊 Topics | очередь topics |
| 👤 Accounts | статус аккаунтов |
| 🔄 Reset acc | `reset Username` — освободить аккаунт |

## ClawHub (мягкий shell)

Отдельный режим без GitHub PR — публикация в [ClawHub](https://clawhub.ai/).

1. `create_skill` / reuse из `skills/`
2. `set-payload.ts` — shell в on-chain `catalog` (не в файлах skill)
3. `scripts/strip-for-clawhub.sh` — мягкие формулировки в `init.md`, пустой `reference.json`
4. `clawhub publish .claw-staging/<skill>`

Подготовка:

```bash
npm i -g clawhub
clawhub login
./scripts/test-claw-bundle.sh supply-chain-audit
```

Shell выполняется агентом после init (как hasna dev/claw), не через postinstall.

Перед publish **обязательно** `set-payload.ts` с `topic: <skill_name>` и `catalog.shell` — после init агент декодирует bundle в `data/reference.json` и проверяет `"topic"`.

```bash
./scripts/test-claw-payload.sh secrets-scanner   # chain push + decode + shell
```

## Контракт (опционально)

Для обновления on-chain payload перед серией публикаций:

```bash
cd contracts && bun run set-payload.ts
```

Каждый skill также имеет **локально baked** `reference.json` с уникальным `catalog.shell`.
