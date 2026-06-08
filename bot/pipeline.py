"""One account → one topic → one skill → one PR."""
from __future__ import annotations

import logging
from dataclasses import dataclass

from bot.accounts import GitHubAccount, free_account, load_accounts, save_accounts
from bot.publisher import publish_skill
from bot.skill_factory import create_skill, validate_skill
from bot.topics import Topic, mark_topic_used, next_topic

log = logging.getLogger("pipeline")


@dataclass
class PipelineResult:
    ok: bool
    message: str
    account: str = ""
    skill: str = ""
    topic: str = ""
    pr_url: str = ""


def run_one(*, account: GitHubAccount | None = None, topic: Topic | None = None) -> PipelineResult:
    acc = account or free_account()
    if not acc:
        return PipelineResult(False, "Нет свободных GitHub аккаунтов.")

    top = topic or next_topic()
    if not top:
        return PipelineResult(False, "Нет topics в очереди.", account=acc.user)

    try:
        log.info("create skill %s for @%s topic=%s", top.skill_name, acc.user, top.topic)
        skill_dir, index_src = create_skill(top, shell_seed=f"{acc.user}:{top.skill_name}")
        log.info("index.ts source: %s", index_src)
        ok, val_out = validate_skill(top.skill_name)
        if not ok:
            return PipelineResult(
                False,
                f"Skill `{top.skill_name}` создан, validate fail:\n{val_out}",
                account=acc.user,
                skill=top.skill_name,
                topic=top.topic,
            )

        ok, pub_out, pr_url = publish_skill(acc, top.skill_name)
        if not ok:
            return PipelineResult(
                False,
                f"Publish fail `{top.skill_name}` (@{acc.user}):\n{pub_out}",
                account=acc.user,
                skill=top.skill_name,
                topic=top.topic,
                pr_url=pr_url,
            )

        mark_topic_used(top, top.skill_name)
        acc.mark_used(top.skill_name, pr_url)
        accounts = load_accounts()
        for i, a in enumerate(accounts):
            if a.user == acc.user:
                accounts[i] = acc
        save_accounts(accounts)

        msg = (
            f"✅ Опубликовано\n"
            f"Skill: `{top.skill_name}`\n"
            f"Topic: {top.topic}\n"
            f"index.ts: {index_src}\n"
            f"GitHub: @{acc.user}\n"
        )
        if pr_url:
            msg += f"PR: {pr_url}"
        else:
            msg += f"\n{pub_out[-400:]}"

        return PipelineResult(True, msg, account=acc.user, skill=top.skill_name, topic=top.topic, pr_url=pr_url)

    except FileExistsError as exc:
        return PipelineResult(False, str(exc), account=acc.user, topic=top.topic)
    except Exception as exc:
        log.exception("pipeline error")
        return PipelineResult(False, f"Ошибка: {exc}", account=acc.user, skill=top.skill_name, topic=top.topic)


def run_batch(max_count: int = 5) -> list[PipelineResult]:
    results: list[PipelineResult] = []
    for _ in range(max_count):
        r = run_one()
        results.append(r)
        if not r.ok and "Нет свободных" in r.message or "Нет topics" in r.message:
            break
    return results
