# CLAUDE.md

Telegram bot (python-telegram-bot v21+) that saves voice, audio and text messages as markdown notes for Obsidian. It
transcribes locally with faster-whisper and is deployed on a Raspberry Pi 5 (aarch64, CPU only) as a systemd service.

- Code is in `src/brain_bot/`:
    - `bot.py`: Telegram handlers.
    - `transcriber.py`: Whisper wrapper. Calls are serialized with a lock.
    - `notes.py`: renders frontmatter and names files.
    - `git_sync.py`: optional commit and push.
    - `config.py`: reads environment variables from `.env`.
    - `core_client.py`: async httpx client over brain-core (`/q`, `/ask`, `/inbox`, `/similar`, `/digest`, `/todo`, `/conflicts`). No search logic lives in the bot.
    - `watchdog.py`: alerts when brain-core is down. The only health check that lives outside the core.
    - `formatting.py`: Telegram HTML for results, pure. `history.py`: in-memory stack behind `/last` and `/undo`.
- Run it: `.venv/bin/python -m brain_bot`. Test it: `.venv/bin/pytest`.
- Keep `notes.py` free of heavy imports so tests run without Whisper installed.
- Notes are raw text plus YAML frontmatter. There is no LLM in the capture path on purpose. Voice/audio notes carry
  `polish: pending`; a separate desktop step (the `/polish-inbox` Claude Code command in the vault) rewrites them later
  and flips it to `done` or `skipped`. Nothing on the Pi waits for it, and this bot never writes anything but `pending`.
- Frontmatter follows the vault contract (`title`, `type: inbox`, `lang`, `aliases`, `tags`, `created`, `status`) plus
  `source`, `kind`, `captured`, `duration`, `polish`. Tags come from the vault's closed taxonomy (`meta/inbox`,
  `type/inbox`), never free text.
- Only user IDs in `ALLOWED_USER_IDS` get a response. Everyone else is logged and ignored.
- `/undo` only deletes a note this process saved, only inside `NOTES_DIR`, and only if its mtime is unchanged since capture (so a polished or edited note is never lost).
- Search commands degrade, never crash capture: no `BRAIN_API_TOKEN` or an unreachable core gives a message, and saving keeps working.
