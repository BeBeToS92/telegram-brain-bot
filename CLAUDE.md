# CLAUDE.md

Telegram bot (python-telegram-bot v21+) that saves voice, audio and text messages as markdown notes for Obsidian. It transcribes locally with faster-whisper and is deployed on a Raspberry Pi 5 (aarch64, CPU only) as a systemd service.

- Code is in `src/brain_bot/`:
  - `bot.py`: Telegram handlers.
  - `transcriber.py`: Whisper wrapper. Calls are serialized with a lock.
  - `notes.py`: renders frontmatter and names files.
  - `git_sync.py`: optional commit and push.
  - `config.py`: reads environment variables from `.env`.
- Run it: `.venv/bin/python -m brain_bot`. Test it: `.venv/bin/pytest`.
- Keep `notes.py` free of heavy imports so tests run without Whisper installed.
- Notes are raw text plus YAML frontmatter. There is no LLM in the capture path on purpose. Voice/audio notes carry `polish: pending`; the separate `brain-core` service rewrites them later and keeps this raw transcript in a callout. Never wait for it here.
- Frontmatter follows the vault contract (`title`, `type: inbox`, `lang`, `aliases`, `tags`, `created`, `status`) plus `source`, `kind`, `captured`, `duration`, `polish`. Tags come from the vault's closed taxonomy (`meta/inbox`, `type/inbox`), never free text.
- Only user IDs in `ALLOWED_USER_IDS` get a response. Everyone else is logged and ignored.
