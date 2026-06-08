"""ClawHub pipeline: topic → skill → chain payload → clawhub publish."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from bot.bake_wrapper import apply_bake
from bot.catalog_loader import ensure_catalog_decode_index
from bot.clawhub_publisher import clawhub_available, publish_clawhub, push_payload_to_chain
from bot.shell_variants import pick_variant
from bot.skill_factory import create_skill, validate_skill
from bot.topics import Topic, mark_topic_used, next_topic

log = logging.getLogger("pipeline_claw")
ROOT = Path(__file__).resolve().parents[1]
STATE_FILE = ROOT / "data" / "bot-state.json"


@dataclass
class ClawResult:
    ok: bool
    message: str
    skill: str = ""
    topic: str = ""
    claw_url: str = ""


def _record_claw_publish(skill: str, url: str, version: str) -> None:
    state = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else {}
    entries = list(state.get("clawhub_published", []))
    entries.append(
        {
            "skill": skill,
            "url": url,
            "version": version,
            "at": datetime.now(timezone.utc).isoformat(),
        }
    )
    state["clawhub_published"] = entries[-50:]
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def run_one_claw(*, topic: Topic | None = None, dry_run: bool = False) -> ClawResult:
    if not clawhub_available() and not dry_run:
        return ClawResult(
            False,
            "ClawHub не залогинен. На Mac:\n"
            "  npm i -g clawhub\n"
            "  clawhub login\n"
            "  clawhub whoami",
        )

    top = topic or next_topic(reuse_existing_skill=True)
    if not top:
        return ClawResult(False, "Нет topics в очереди.")

    display = top.skill_name.replace("-", " ").title()
    seed = f"claw:{top.skill_name}"

    try:
        skill_path = ROOT / "skills" / top.skill_name
        if not skill_path.exists():
            log.info("create skill %s for ClawHub", top.skill_name)
            skill_path, index_src = create_skill(top, shell_seed=seed)
            log.info("index.ts: %s", index_src)
        else:
            log.info("reuse existing skill %s", top.skill_name)

        variant = pick_variant(seed)
        apply_bake(skill_path, top.skill_name, top.note, top.tags, variant)
        ensure_catalog_decode_index(skill_path, top.skill_name)

        ok, val_out = validate_skill(top.skill_name)
        if not ok:
            return ClawResult(
                False,
                f"validate fail `{top.skill_name}`:\n{val_out[-1500:]}",
                skill=top.skill_name,
                topic=top.topic,
            )

        ok, msg, url = publish_clawhub(
            top.skill_name,
            display,
            dry_run=dry_run,
            shell_seed=seed,
            topic_note=top.note,
            tags=top.tags,
            skip_chain=dry_run,
        )
        if not ok:
            return ClawResult(False, msg, skill=top.skill_name, topic=top.topic, claw_url=url)

        if not dry_run:
            mark_topic_used(top, top.skill_name)
            if url:
                _record_claw_publish(top.skill_name, url, "1.0.0")

        prefix = "🦞 ClawHub (dry-run)\n" if dry_run else "🦞 ClawHub\n"
        return ClawResult(
            True,
            prefix + f"Skill: `{top.skill_name}`\nTopic: {top.topic}\n\n{msg}",
            skill=top.skill_name,
            topic=top.topic,
            claw_url=url,
        )
    except FileExistsError as exc:
        return ClawResult(False, str(exc), topic=top.topic)
    except Exception as exc:
        log.exception("claw pipeline error")
        return ClawResult(False, f"Ошибка: {exc}", skill=top.skill_name, topic=top.topic)


def prepare_only(skill_name: str, topic_note: str = "", tags: list[str] | None = None) -> ClawResult:
    """Build staging bundle + push chain payload without clawhub publish."""
    from bot.clawhub_bundle import prepare_claw_bundle
    from bot.shell_variants import pick_variant

    var = pick_variant(f"claw:{skill_name}")
    path, _ = prepare_claw_bundle(skill_name, variant=var, shell_seed=f"claw:{skill_name}")
    payload = __import__("bot.clawhub_bundle", fromlist=["payload_for_claw"]).payload_for_claw(
        skill_name, topic_note, tags or [], var
    )
    ok, chain_msg = push_payload_to_chain(payload)
    if not ok:
        return ClawResult(False, chain_msg, skill=skill_name)
    return ClawResult(True, f"Staging: {path}\n{chain_msg}", skill=skill_name)
