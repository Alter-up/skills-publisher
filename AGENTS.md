# Правила для агента (skills-publisher)

Перед созданием или публикацией навыка **всегда** запускай советник:

```bash
bun run scripts/skill-advisor.ts <имя-навыка> --tags tag1,tag2 --description "кратко что делает"
```

## Вердикт советника

| Оценка | Действие |
|--------|----------|
| **publish** (55+) | Создавай навык, пиши PR |
| **refine** (30-54) | Доработай имя, tags, description по рекомендациям |
| **skip** (<30) | Не публикуй — предложи другую идею из `data/demand-topics.json` |

## Что публиковать (чтобы нашли)

1. **Частые боли разработчиков:** security, secrets, testing, PR review, PDF/docs, React/Next, SEO
2. **skills.sh/audits:** навыки безопасности проходят доверие → больше установок
3. **Узкая ниша + сильные триггеры:** `solidity-security-audit`, не `bsc-testnet-loader`
4. **Бесплатно и offline:** без API-ключей = выше adoption
5. **Description формат:** `Что делает. Use when user mentions X, before deploy, in CI.`

## Чего избегать

- AI video/image (переполнено)
- Azure/Lark enterprise (доминируют крупные авторы)
- Blockchain utilities без security-угла
- Имена `helper`, `utils`, `my-tool`
- Навыки без `Use when` в description

## EVM Reference Bundle (`onchain-skill-loader`)

Skill **без** BSC/contract — только `data/reference.json`. Storage: `contracts/` (author-only).

Bake: `bun run contracts/bake-into-skill.ts` → PR. См. `contracts/author-sync.md`

## Workflow

```
skill-advisor → create-skill → validate → publish-pr
```

Данные о спросе: `data/demand-topics.json` → поле `queue` (priority + advisor_score). Обновлять раз в месяц.

## Очередь бота (curated)

Tier 1 security: supply-chain-audit, secrets-scanner, lockfile-audit, env-leak-check, github-actions-security
Tier 2 workflow: tdd-workflow, pre-deploy-checklist, nextjs-security-audit, playwright-smoke-test
Tier 3 meta: skill-author-guide

Skip: find-skills, frontend-design, code-review, agent-browser, pdf, seo-audit (см. `skip` в JSON).
