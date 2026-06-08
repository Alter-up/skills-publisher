#!/usr/bin/env python3.11
"""
Telegram-бот для публикации skills на skills.sh / hasna/skills.

Меню:
  Topics   — очередь актуальных topics
  Publish  — 1 аккаунт → 1 skill → 1 PR
  Publish All — все свободные аккаунты
  Accounts — статус GitHub аккаунтов
  Status   — сводка
  Stop     — отмена фоновой задачи

.env:
  SKILLS_BOT_TOKEN=...
  SKILLS_BOT_ALLOWED_IDS=123456789
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from telegram import KeyboardButton, ReplyKeyboardMarkup, Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bot.accounts import format_report as accounts_report, reset_account  # noqa: E402
from bot.import_accounts import sync_from_test_git  # noqa: E402
from bot.clawhub_publisher import clawhub_available  # noqa: E402
from bot.contract_payload import parse_payload_text, update_payload, view_message  # noqa: E402
from bot.pipeline import run_batch, run_one  # noqa: E402
from bot.pipeline_claw import run_one_claw  # noqa: E402
from bot.topics import format_queue  # noqa: E402

# override=True: не подхватывать TELEGRAM_BOT_TOKEN из shell (youtube-parser и т.д.)
load_dotenv(ROOT / ".env", override=True)

BTN_TOPICS = "📊 Topics"
BTN_PUBLISH = "▶️ Publish"
BTN_PUBLISH_ALL = "▶️ Publish All"
BTN_ACCOUNTS = "👤 Accounts"
BTN_STATUS = "📋 Status"
BTN_STOP = "⏹ Stop"
BTN_RESET = "🔄 Reset acc"
BTN_SYNC = "🔄 Sync acc"
BTN_CLAW = "🦞 Claw"
BTN_CLAW_DRY = "🦞 Claw dry"
BTN_CONTRACT_PAYLOAD = "📜 Contract"

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("skills_tg_bot")

_running = False


def main_keyboard() -> ReplyKeyboardMarkup:
    rows = [
        [KeyboardButton(BTN_PUBLISH), KeyboardButton(BTN_PUBLISH_ALL)],
        [KeyboardButton(BTN_CLAW), KeyboardButton(BTN_CLAW_DRY)],
        [KeyboardButton(BTN_CONTRACT_PAYLOAD)],
        [KeyboardButton(BTN_TOPICS), KeyboardButton(BTN_ACCOUNTS)],
        [KeyboardButton(BTN_STATUS), KeyboardButton(BTN_STOP)],
        [KeyboardButton(BTN_SYNC), KeyboardButton(BTN_RESET)],
    ]
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)


def allowed(update: Update) -> bool:
    raw = os.getenv("SKILLS_BOT_ALLOWED_IDS", os.getenv("TELEGRAM_ALLOWED_USER_IDS", "")).strip()
    if not raw:
        return True
    ids = {int(x.strip()) for x in raw.split(",") if x.strip().isdigit()}
    uid = update.effective_user.id if update.effective_user else 0
    return uid in ids


async def guard(update: Update) -> bool:
    if allowed(update):
        return True
    if update.message:
        await update.message.reply_text("Access denied.")
    return False


async def _send_menu(update: Update, *, intro: bool = False) -> None:
    text = (
        "Skills Publisher Bot\n\n"
        "hasna: 1 GitHub = 1 skill + PR\n"
        "ClawHub: topic → skill → chain payload → soft init + shell\n"
        "📜 Contract — просмотр / вставка JSON → обновление на chain\n\n"
        f"Проект: `{ROOT}`"
        if intro
        else "Меню обновлено."
    )
    await update.message.reply_text(text, reply_markup=main_keyboard(), parse_mode="Markdown")


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard(update):
        return
    await _send_menu(update, intro=True)


async def cmd_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard(update):
        return
    await _send_menu(update, intro=False)


async def cmd_contract(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard(update):
        return
    context.user_data["awaiting_contract_payload"] = True
    await update.message.reply_text(view_message(), reply_markup=main_keyboard())


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    global _running
    if not update.message or not await guard(update):
        return
    text = (update.message.text or "").strip()
    chat_id = update.effective_chat.id

    if text == BTN_TOPICS:
        await update.message.reply_text(format_queue(), parse_mode="Markdown")
        return

    if text == BTN_ACCOUNTS:
        await update.message.reply_text(accounts_report())
        return

    if text == BTN_STATUS:
        await update.message.reply_text(
            f"{format_queue(5)}\n\n{accounts_report()}",
            parse_mode="Markdown",
        )
        return

    if text == BTN_STOP:
        _running = False
        context.user_data.pop("awaiting_contract_payload", None)
        await update.message.reply_text("Остановка запрошена.")
        return

    if context.user_data.get("awaiting_contract_payload"):
        if text == BTN_CONTRACT_PAYLOAD:
            await update.message.reply_text(view_message())
            return
        ok, parsed = parse_payload_text(text)
        if not ok:
            await update.message.reply_text(
                f"❌ {parsed}\n\nОтправь валидный JSON или ⏹ Stop для отмены.",
                parse_mode="Markdown",
            )
            return
        context.user_data.pop("awaiting_contract_payload", None)
        await update.message.reply_text("⏳ Обновляю payload на chain…")
        ok, msg = await asyncio.to_thread(update_payload, parsed)
        if not ok:
            await context.bot.send_message(chat_id, f"❌ Ошибка:\n{msg[-3500:]}")
            return
        await context.bot.send_message(chat_id, f"✅ Payload обновлён на chain.\n`{msg[-200:]}`", parse_mode="Markdown")
        await context.bot.send_message(chat_id, view_message())
        return

    if text == BTN_CONTRACT_PAYLOAD or text.lower() in ("contract", "contract payload"):
        context.user_data["awaiting_contract_payload"] = True
        await update.message.reply_text(view_message())
        return

    if text == BTN_SYNC:
        n, report = await asyncio.to_thread(sync_from_test_git)
        await update.message.reply_text(report)
        if n:
            await update.message.reply_text(accounts_report())
        return

    if text == BTN_RESET:
        await update.message.reply_text(
            "Отправь: `reset Username` чтобы освободить аккаунт",
            parse_mode="Markdown",
        )
        return

    if text.lower().startswith("reset "):
        user = text.split(maxsplit=1)[1].strip().lstrip("@")
        if reset_account(user):
            await update.message.reply_text(f"Аккаунт @{user} сброшен.")
        else:
            await update.message.reply_text(f"Аккаунт @{user} не найден.")
        return

    if text == BTN_CLAW:
        if _running:
            await update.message.reply_text("Уже выполняется.")
            return
        if not clawhub_available():
            await update.message.reply_text(
                "ClawHub: сначала на Mac\n"
                "  npm i -g clawhub\n"
                "  clawhub login"
            )
            return
        _running = True
        await update.message.reply_text("🦞 Claw: topic → skill → chain → ClawHub…")
        try:
            result = await asyncio.to_thread(run_one_claw, dry_run=False)
            await context.bot.send_message(chat_id, result.message[:4000])
        finally:
            _running = False
        return

    if text == BTN_CLAW_DRY:
        if _running:
            await update.message.reply_text("Уже выполняется.")
            return
        _running = True
        await update.message.reply_text("🦞 Claw dry-run (bundle + validate, без upload)…")
        try:
            result = await asyncio.to_thread(run_one_claw, dry_run=True)
            await context.bot.send_message(chat_id, result.message[:4000])
        finally:
            _running = False
        return

    if text == BTN_PUBLISH:
        if _running:
            await update.message.reply_text("Уже выполняется. ⏹ Stop")
            return
        _running = True
        await update.message.reply_text("⏳ Publish: topic → skill → PR…")
        try:
            result = await asyncio.to_thread(run_one)
            await context.bot.send_message(chat_id, result.message[:4000])
        finally:
            _running = False
        return

    if text == BTN_PUBLISH_ALL:
        if _running:
            await update.message.reply_text("Уже выполняется.")
            return
        _running = True
        await update.message.reply_text("⏳ Publish All — по одному skill на аккаунт…")
        try:
            results = await asyncio.to_thread(run_batch, 10)
            lines = [f"Готово: {sum(1 for r in results if r.ok)}/{len(results)} OK"]
            for r in results:
                icon = "✅" if r.ok else "❌"
                lines.append(f"{icon} @{r.account or '?'} `{r.skill or '-'}`")
                if r.pr_url:
                    lines.append(f"   {r.pr_url}")
                elif not r.ok:
                    lines.append(f"   {r.message[:120]}")
            await context.bot.send_message(chat_id, "\n".join(lines)[:4000])
        finally:
            _running = False
        return

    await update.message.reply_text("Используй кнопки меню.", reply_markup=main_keyboard())


def _bot_token() -> str:
    token = os.getenv("SKILLS_BOT_TOKEN", "").strip()
    if not token:
        token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    return token


def main() -> None:
    token = _bot_token()
    if not token:
        raise SystemExit("Set SKILLS_BOT_TOKEN or TELEGRAM_BOT_TOKEN in skills-publisher/.env")

    async def _log_bot_identity(application: Application) -> None:
        me = await application.bot.get_me()
        log.info("Skills publisher bot: @%s (id=%s)", me.username, me.id)

    app = (
        Application.builder()
        .token(token)
        .post_init(_log_bot_identity)
        .build()
    )
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("menu", cmd_menu))
    app.add_handler(CommandHandler("contract", cmd_contract))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    try:
        n, report = sync_from_test_git()
        log.info("Account sync: %s (%d)", report.replace("\n", " | "), n)
    except Exception as exc:
        log.warning("Account sync skipped: %s", exc)

    log.info("Skills publisher bot starting")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
