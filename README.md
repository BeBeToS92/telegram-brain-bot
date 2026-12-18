# Telegram Brain Bot

A Telegram bot that turns voice messages, audio files and text messages into markdown notes for an Obsidian vault. It
transcribes speech locally with [faster-whisper](https://github.com/SYSTRAN/faster-whisper), so audio never leaves your
machine. It's built to run on a Raspberry Pi 5.

Each message becomes one note:

```markdown
---
title: "The transcribed text"
type: inbox
lang: it
aliases: []
tags:
  - meta/inbox
  - type/inbox
created: 2026-09-27
status: draft
source: telegram
kind: voice
duration: 42
polish: pending
---

The transcribed text…
```

The frontmatter follows the vault's note contract. `kind` is `voice`, `audio` or `text`. `polish: pending` is written
for voice and audio notes only: it marks a raw transcript that has not been tidied up yet, for whatever polishes it
later (in the author's vault, a Claude Code command run at the desktop). If you don't polish notes, the key is harmless
and you can ignore it. Tags are the vault's tags; change `Note.tags` in `notes.py` if your vault uses other ones.

Files are named `YYYY-MM-DD HHMM <first words>.md`.

## Commands

Only user IDs in `ALLOWED_USER_IDS` get a reply; everyone else is logged and ignored.

| Command / message      | What it does                                                                                                                                                                                                   |
|------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| voice or audio message | Transcribes it locally and saves a note (`polish: pending`). Replies with a preview.                                                                                                                           |
| text message           | Saves it as a note as-is.                                                                                                                                                                                      |
| `/start`               | Greets you and lists the commands.                                                                                                                                                                             |
| `/q <terms>`           | Searches the vault through [brain-core](https://github.com/BeBeToS92/brain-core). Returns the top 5 notes with the matched words in bold and an Obsidian link (plus a web link if `BRAIN_PUBLIC_BASE` is set). |
| `/ask <question>`      | Answers from the vault through brain-core, with the cited notes linked.                                                                                                                                        |
| `/similar`             | Lists notes that resemble your most recent capture and are not already linked to it (brain-core `/related`).                                                                                                   |
| `/digest`              | Today's digest from brain-core, the same one it sends at 08:00.                                                                                                                                                |
| `/todo [note]`         | Open checkboxes across the vault, grouped by note. Tap `/done_<id>` (or send `/done <id>`) to tick one.                                                                                                        |
| `/conflicts`           | Syncthing conflicts with their diff and two buttons: keep current or keep conflict.                                                                                                                            |
| `/yesterday`           | Notes touched yesterday.                                                                                                                                                                                       |
| `/inbox`               | Shows how many notes are waiting in the inbox and lists the 10 newest.                                                                                                                                         |
| `/last`                | Lists the last 5 notes saved since the bot started, newest first.                                                                                                                                              |
| `/undo`                | Deletes the most recent capture (and commits the deletion when `GIT_SYNC=true`). Repeat to go further back.                                                                                                    |

Notes on the details:

- `/q` and `/inbox` need brain-core running. Set `BRAIN_API_TOKEN` (the same token as brain-core's), and
  `BRAIN_API_BASE` if it isn't on `http://127.0.0.1:8080`. Without a token they say search is not configured; if
  brain-core is down they say it is unreachable. Capturing is never affected.
- The bot also watches brain-core: every 5 minutes it reads `/healthz` and sends one message when the core goes down
  (or its scheduler stalls) and one when it is back. This needs `BRAIN_API_TOKEN` to be set. The morning digest and the
  other health alerts are sent by brain-core itself; the bot only handles their buttons.
- `/last` and `/undo` only know about notes saved by the running process; after a restart the list is empty.
- `/undo` refuses to delete a note that changed since capture (for example one already polished or edited by you), a
  note that is already gone, or any file outside `NOTES_DIR`.

## Setup

1. Create a bot with [@BotFather](https://t.me/BotFather) and copy the token.
2. Get your Telegram user ID from [@userinfobot](https://t.me/userinfobot).
3. Install:

   ```bash
   git clone <this repo> ~/telegram-brain-bot && cd ~/telegram-brain-bot
   python3 -m venv .venv
   .venv/bin/pip install -e '.[dev]'
   cp .env.example .env   # then fill it in
   ```

4. Run it: `.venv/bin/python -m brain_bot`

The first run downloads the Whisper model (about 480 MB for `small`). You don't need system ffmpeg, because
faster-whisper decodes Telegram's Opus audio through PyAV.

## Running on the Pi with systemd

```bash
sudo cp deploy/brain-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now brain-bot
journalctl -u brain-bot -f
```

Edit `User` and the paths in the unit file if yours differ from `/home/pi/telegram-brain-bot`.

## Running with Docker

Build and run directly on the Pi (native aarch64 build — no cross-compiling wheels for `ctranslate2`/`av`):

```bash
git clone <this repo> ~/telegram-brain-bot && cd ~/telegram-brain-bot
cp .env.example .env   # fill it in; leave NOTES_DIR as-is, it's overridden by compose

# point at your vault's inbox folder on the host
echo "VAULT_INBOX_PATH=/home/pi/vault/Inbox" >> .env

docker compose up -d --build
docker compose logs -f
```

The Whisper model cache lives in a named volume (`whisper-cache`), so it survives `docker compose down` and isn't
re-downloaded on every restart. If you use `GIT_SYNC=true` with an SSH remote, uncomment the `~/.ssh` and `~/.gitconfig`
mounts in `docker-compose.yml`.

To update after a `git pull`: `docker compose up -d --build`.

## Getting notes into your vault

`NOTES_DIR` can be any folder. There are two common setups:

- **Git**: point `NOTES_DIR` at the inbox folder of a git-cloned vault and set `GIT_SYNC=true`. Each note is then
  committed and pushed. On your computer, use the Obsidian Git plugin or `git pull`.
- **Syncthing**: sync `NOTES_DIR` with your vault's inbox folder. No git is needed.

## Choosing a model

| Model    | Speed on Pi 5 | Accuracy               |
|----------|---------------|------------------------|
| `base`   | fast          | ok for clear speech    |
| `small`  | ~real time    | good (default)         |
| `medium` | slow          | better, uses ~2 GB RAM |

Set `WHISPER_LANGUAGE` (for example `it`) if you always speak the same language. This skips language detection and makes
transcripts more accurate.

## Tests

```bash
.venv/bin/pytest
```

## License

[MIT](LICENSE)
