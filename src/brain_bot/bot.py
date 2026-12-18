import asyncio
import logging
import tempfile
from pathlib import Path

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler,
                          filters)

from .config import Config
from .core_client import CoreClient, CoreRejected, CoreUnavailable, NotIndexed
from .formatting import (answer_message, conflict_message, inbox_message, notes_message, search_message,
                         similar_message, todo_message)
from .git_sync import commit_and_push, remove_and_push
from .history import History
from .notes import Note, save
from .transcriber import Transcriber
from .watchdog import Watchdog

log = logging.getLogger(__name__)

PREVIEW_CHARS = 500
MAX_CONFLICTS = 5
RESURFACE = {"o": "opened", "s": "snoozed", "a": "archived"}
KEEP = {"cur": "current", "con": "conflict"}


def build_app(cfg: Config, transcriber: Transcriber) -> Application:
    allowed = filters.User(user_id=cfg.allowed_user_ids)
    history = History(cfg.notes_dir)
    core = CoreClient(cfg.api_base, cfg.api_token) if cfg.api_token else None
    html = {"parse_mode": "HTML", "disable_web_page_preview": True}

    async def store(note: Note) -> Path:
        path = await asyncio.to_thread(save, note, cfg.notes_dir)
        log.info("Saved %s", path)
        history.record(path)
        if cfg.git_sync:
            await asyncio.to_thread(commit_and_push, path)
        return path

    async def start(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        await update.effective_message.reply_text(
            "Send me a voice message or text and I'll save it as a markdown note.\n\n"
            "/q <terms> search the vault\n/ask <question> answer from the vault\n/inbox what is waiting\n/similar notes like your last capture\n/last recent captures\n/undo delete the last capture\n/digest today's digest\n/todo [note] open checkboxes\n/conflicts sync conflicts\n/yesterday notes touched"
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

    async def ask_core(update: Update, call):
        """Run a core call, answering the user if the core is missing or down."""
        msg = update.effective_message
        if core is None:
            await msg.reply_text("Search is not configured (set BRAIN_API_TOKEN).")
            return None
        try:
            return await call(core)
        except CoreUnavailable:
            log.exception("brain-core request failed")
            await msg.reply_text("❌ brain-core is not reachable right now. Captures still work.")
            return None
        except CoreRejected as e:
            await msg.reply_text(f"⚠️ {e}")
            return None

    async def q(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        query = " ".join(context.args).strip()
        if not query:
            await update.effective_message.reply_text("Usage: /q <search terms>")
            return
        hits = await ask_core(update, lambda c: c.search(query, limit=5))
        if hits is not None:
            await update.effective_message.reply_text(
                search_message(query, hits, cfg.public_base or None), **html)

    async def ask(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        question = " ".join(context.args).strip()
        if not question:
            await update.effective_message.reply_text("Usage: /ask <question>")
            return
        status = await update.effective_message.reply_text("🤔 Thinking…")
        data = await ask_core(update, lambda c: c.ask(question))
        if data is None:
            await status.delete()
            return
        await status.edit_text(answer_message(data, cfg.public_base or None), **html)

    async def inbox(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        res = await ask_core(update, lambda c: c.inbox(limit=10))
        if res is not None:
            await update.effective_message.reply_text(
                inbox_message(*res, cfg.public_base or None), **html)

    async def similar(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        recent = history.last(1)
        if not recent:
            await update.effective_message.reply_text("Nothing captured since the bot started.")
            return
        name = recent[0].path.name
        rel = f"{cfg.inbox_dir}/{name}" if cfg.inbox_dir else name
        try:
            notes = await ask_core(update, lambda c: c.related(rel))
        except NotIndexed:
            await update.effective_message.reply_text(
                f"{name} is not indexed yet (or was renamed). Try again in a few seconds.")
            return
        if notes is not None:
            await update.effective_message.reply_text(
                similar_message(recent[0].path.stem, notes, cfg.public_base or None), **html)

    async def last(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        recent = history.last(5)
        if not recent:
            await update.effective_message.reply_text("Nothing captured since the bot started.")
            return
        await update.effective_message.reply_text("🕘 Recent captures (newest first):\n" + "\n".join(f"• {s.path.name}" for s in recent))

    async def undo(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        outcome, path = history.undo()
        if outcome == "deleted" and cfg.git_sync:
            await asyncio.to_thread(remove_and_push, path)
        replies = {
            "empty": "Nothing to undo.",
            "gone": f"Already gone: {path.name}" if path else "",
            "outside": "Refusing to delete a file outside the notes folder.",
            "changed": f"{path.name} was edited or polished since capture, so I left it. Delete it by hand." if path else "",
            "deleted": f"🗑️ Deleted {path.name}" if path else "",
        }
        log.info("undo: %s %s", outcome, path)
        await update.effective_message.reply_text(replies[outcome])

    async def digest(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        data = await ask_core(update, lambda c: c.digest())
        if data is None:
            return
        rows = [[InlineKeyboardButton(b["text"], callback_data=b["data"]) for b in row]
                for row in data["buttons"]]
        await update.effective_message.reply_text(
            data["text"], reply_markup=InlineKeyboardMarkup(rows) if rows else None,
            disable_web_page_preview=True)

    async def yesterday(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        data = await ask_core(update, lambda c: c.yesterday())
        if data is None:
            return
        heading = f"✍️ <b>{data['count']}</b> notes touched on {data['date']}"
        await update.effective_message.reply_text(
            notes_message(heading, data["notes"], cfg.public_base or None), **html)

    async def conflicts(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        found = await ask_core(update, lambda c: c.conflicts())
        if found is None:
            return
        msg = update.effective_message
        if not found:
            await msg.reply_text("No sync conflicts. 🎉")
            return
        for number, c in enumerate(found[:MAX_CONFLICTS], 1):
            keyboard = InlineKeyboardMarkup([[
                InlineKeyboardButton(label, callback_data=f"c:{keep}:{c['id']}:{c['rev']}")
                for label, keep in (("Keep current", "cur"), ("Keep conflict", "con"))]])
            await msg.reply_text(conflict_message(number, c), reply_markup=keyboard, **html)
        if len(found) > MAX_CONFLICTS:
            await msg.reply_text(f"…and {len(found) - MAX_CONFLICTS} more: run /conflicts again after these.")

    async def todo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        data = await ask_core(update, lambda c: c.todos())
        if data is not None:
            await update.effective_message.reply_text(
                todo_message(data, " ".join(context.args).strip()), **html)

    async def tick(update: Update, key: str) -> None:
        result = await ask_core(update, lambda c: c.done(key))
        if result is not None:
            mark = "Already done" if result["already"] else "✅ Done"
            await update.effective_message.reply_text(f"{mark}: {result['text']}\n{result['path']}")

    async def done(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if len(context.args) != 1:
            await update.effective_message.reply_text("Usage: /done <id> (the ids are listed by /todo)")
            return
        await tick(update, context.args[0])

    async def done_link(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        await tick(update, context.match.group(1))

    async def on_button(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        query = update.callback_query
        # CallbackQueryHandler takes no user filter, so the allowlist is enforced here.
        if query.from_user.id not in cfg.allowed_user_ids:
            log.warning("Ignoring button tap from unauthorized user %s", query.from_user.id)
            return
        await query.answer()
        kind, choice, *args = (query.data or "").split(":")
        if kind == "r" and choice in RESURFACE and len(args) == 1:
            result = await ask_core(update, lambda c: c.resurface(args[0], RESURFACE[choice]))
            if result is None:
                return
            if choice == "o":
                await query.message.reply_text(
                    notes_message("📖 Open:", [{**result, "title": result["path"]}], cfg.public_base or None), **html)
            else:
                await query.edit_message_reply_markup(None)
                await query.message.reply_text("💤 Snoozed for 30 days." if choice == "s"
                                               else "🗄️ Archived: it will not resurface again.")
        elif kind == "c" and choice in KEEP and len(args) == 2:
            result = await ask_core(update, lambda c: c.resolve(args[0], args[1], KEEP[choice]))
            if result is not None:
                await query.edit_message_text(
                    f"✅ {result['path']}: kept the {result['kept']} version ({result['commit']}).")

    async def on_unauthorized(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        user = update.effective_user
        log.warning("Ignoring message from unauthorized user %s (%s)", user.id if user else "?", user.username if user else "?")

    async def start_watchdog(app: Application) -> None:
        async def alert(text: str) -> None:
            for user_id in cfg.allowed_user_ids:
                await app.bot.send_message(user_id, text)

        app.bot_data["watchdog"] = asyncio.create_task(Watchdog(core.status, alert).run())

    async def stop_watchdog(app: Application) -> None:
        if task := app.bot_data.get("watchdog"):
            task.cancel()

    builder = Application.builder().token(cfg.telegram_token)
    if core is not None:                       # no brain-core configured, nothing to watch
        builder = builder.post_init(start_watchdog).post_stop(stop_watchdog)
    app = builder.build()
    app.add_handler(CommandHandler("start", start, filters=allowed))
    app.add_handler(CommandHandler("q", q, filters=allowed))
    # block=False: a slow answer must not hold up captures.
    app.add_handler(CommandHandler("ask", ask, filters=allowed, block=False))
    app.add_handler(CommandHandler("inbox", inbox, filters=allowed))
    app.add_handler(CommandHandler("similar", similar, filters=allowed))
    app.add_handler(CommandHandler("last", last, filters=allowed))
    app.add_handler(CommandHandler("undo", undo, filters=allowed))
    app.add_handler(CommandHandler("digest", digest, filters=allowed, block=False))
    app.add_handler(CommandHandler("yesterday", yesterday, filters=allowed))
    app.add_handler(CommandHandler("conflicts", conflicts, filters=allowed))
    app.add_handler(CommandHandler("todo", todo, filters=allowed))
    app.add_handler(CommandHandler("done", done, filters=allowed))
    app.add_handler(MessageHandler(allowed & filters.Regex(r"^/done_([0-9a-f]{8})\b"), done_link))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(allowed & (filters.VOICE | filters.AUDIO), on_audio))
    app.add_handler(MessageHandler(allowed & filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(MessageHandler(~allowed, on_unauthorized))
    return app
