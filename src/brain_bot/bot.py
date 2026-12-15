import asyncio
import logging
import tempfile
from pathlib import Path

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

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
        note = Note(kind="text", body=msg.text, created=msg.date.astimezone(), lang=cfg.default_lang)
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
            lang=result.language or cfg.default_lang,
            duration=result.duration,
        )
        path = await store(note)
        preview = result.text[:PREVIEW_CHARS] + ("…" if len(result.text) > PREVIEW_CHARS else "")
        await status.edit_text(f"✅ Saved {path.name}\n\n{preview}")

    async def on_unauthorized(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        user = update.effective_user
        log.warning("Ignoring message from unauthorized user %s (%s)", user.id if user else "?", user.username if user else "?")

    app = Application.builder().token(cfg.telegram_token).build()
    app.add_handler(CommandHandler("start", start, filters=allowed))
    app.add_handler(MessageHandler(allowed & (filters.VOICE | filters.AUDIO), on_audio))
    app.add_handler(MessageHandler(allowed & filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(MessageHandler(~allowed, on_unauthorized))
    return app
