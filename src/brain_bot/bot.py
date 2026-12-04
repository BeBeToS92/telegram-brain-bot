import asyncio
import logging
import tempfile
from pathlib import Path

import httpx
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from .brain_api import BrainApi, format_inbox, format_results
from .config import Config
from .git_sync import commit_and_push
from .notes import Note, save
from .transcriber import Transcriber

log = logging.getLogger(__name__)

PREVIEW_CHARS = 500


def build_app(cfg: Config, transcriber: Transcriber) -> Application:
    allowed = filters.User(user_id=cfg.allowed_user_ids)

    async def store(note: Note) -> Path:
        path = await asyncio.to_thread(save, note, cfg.notes_dir)
        log.info("Saved %s", path)
        if cfg.git_sync:
            await asyncio.to_thread(commit_and_push, path)
        return path

    async def start(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        await update.effective_message.reply_text(
            "Send me a voice message or text and I'll save it as a markdown note."
        )

    async def on_text(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        msg = update.effective_message
        note = Note(kind="text", body=msg.text, created=msg.date.astimezone())
        path = await store(note)
        await msg.reply_text(f"✅ Saved {path.name}")

    async def on_audio(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        msg = update.effective_message
        media = msg.voice or msg.audio
        kind = "voice" if msg.voice else "audio"
        status = await msg.reply_text("🎙️ Transcribing…")

        try:
            tg_file = await media.get_file()
            with tempfile.TemporaryDirectory() as tmp:
                audio_path = Path(tmp) / "audio"
                await tg_file.download_to_drive(audio_path)
                result = await asyncio.to_thread(transcriber.transcribe, audio_path)
        except Exception:
            log.exception("Transcription failed")
            await status.edit_text("❌ Transcription failed, check the logs.")
            return

        if not result.text:
            await status.edit_text("🤷 No speech detected, nothing saved.")
            return

        note = Note(
            kind=kind,
            body=result.text,
            created=msg.date.astimezone(),
            language=result.language,
            duration=result.duration,
        )
        path = await store(note)
        preview = result.text[:PREVIEW_CHARS] + ("…" if len(result.text) > PREVIEW_CHARS else "")
        await status.edit_text(f"✅ Saved {path.name}\n\n{preview}")

    async def on_unauthorized(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        user = update.effective_user
        log.warning("Ignoring message from unauthorized user %s (%s)", user.id if user else "?", user.username if user else "?")

    brain = (BrainApi(cfg.brain_api_url, cfg.brain_api_token, cfg.brain_public_url)
             if cfg.brain_api_url and cfg.brain_api_token else None)

    async def reply_html(msg, text: str) -> None:
        await msg.reply_text(text, parse_mode=ParseMode.HTML, disable_web_page_preview=True)

    async def cmd_q(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        msg = update.effective_message
        query = " ".join(context.args or []).strip()
        if not query:
            await msg.reply_text("Usage: /q <search terms>")
            return
        try:
            hits = await brain.search(query, limit=5)
        except httpx.HTTPError:
            log.exception("brain-api search failed")
            await msg.reply_text("❌ Search is unavailable right now.")
            return
        await reply_html(msg, format_results(query, hits, brain.public_url))

    async def cmd_inbox(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        msg = update.effective_message
        try:
            count, notes = await brain.inbox(limit=15)
        except httpx.HTTPError:
            log.exception("brain-api inbox failed")
            await msg.reply_text("❌ Inbox is unavailable right now.")
            return
        await reply_html(msg, format_inbox(count, notes, brain.public_url))

    app = Application.builder().token(cfg.telegram_token).build()
    app.add_handler(CommandHandler("start", start, filters=allowed))
    if brain:
        app.add_handler(CommandHandler("q", cmd_q, filters=allowed))
        app.add_handler(CommandHandler("inbox", cmd_inbox, filters=allowed))
    app.add_handler(MessageHandler(allowed & (filters.VOICE | filters.AUDIO), on_audio))
    app.add_handler(MessageHandler(allowed & filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(MessageHandler(~allowed, on_unauthorized))
    return app
