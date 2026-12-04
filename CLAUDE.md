# CLAUDE.md

Telegram bot (python-telegram-bot v21+) that saves voice, audio and text messages as markdown notes for Obsidian. It transcribes locally with faster-whisper and is deployed on a Raspberry Pi 5 (aarch64, CPU only) as a systemd service.

- Code is in `src/brain_bot/`:
  - `bot.py`: Telegram handlers.
  - `transcriber.py`: Whisper wrapper. Calls are serialized with a lock.
  - `notes.py`: renders frontmatter and names files.
  - `git_sync.py`: optional commit and push.
  - `config.py`: reads environment variables from `.env`.
  - `brain_api.py`: thin client for brain-api, used by `/q` and `/inbox`. It is only enabled when `BRAIN_API_URL` is set. Replies use Telegram HTML, not Markdown.
- Run it: `.venv/bin/python -m brain_bot`. Test it: `.venv/bin/pytest`.
- Keep `notes.py` free of heavy imports so tests run without Whisper installed.
- Notes are raw text plus YAML frontmatter. There is no LLM post-processing on purpose.
- Only user IDs in `ALLOWED_USER_IDS` get a response. Everyone else is logged and ignored.
