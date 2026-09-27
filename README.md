# Telegram Brain Bot

A Telegram bot that turns voice messages, audio files and text messages into markdown notes for an Obsidian vault. It transcribes speech locally with [faster-whisper](https://github.com/SYSTRAN/faster-whisper), so audio never leaves your machine. It's built to run on a Raspberry Pi 5.

Each message becomes one note:

```markdown
---
created: 2026-09-27T23:30:00+02:00
source: telegram
type: voice
language: it
duration: 42
tags:
  - inbox
  - telegram
---

The transcribed text…
```

Files are named `YYYY-MM-DD HHMM <first words>.md`.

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

The first run downloads the Whisper model (about 480 MB for `small`). You don't need system ffmpeg, because faster-whisper decodes Telegram's Opus audio through PyAV.

## Running on the Pi with systemd

```bash
sudo cp deploy/brain-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now brain-bot
journalctl -u brain-bot -f
```

Edit `User` and the paths in the unit file if yours differ from `/home/pi/telegram-brain-bot`.

## Getting notes into your vault

`NOTES_DIR` can be any folder. There are two common setups:

- **Git**: point `NOTES_DIR` at the inbox folder of a git-cloned vault and set `GIT_SYNC=true`. Each note is then committed and pushed. On your computer, use the Obsidian Git plugin or `git pull`.
- **Syncthing**: sync `NOTES_DIR` with your vault's inbox folder. No git is needed.

## Choosing a model

| Model  | Speed on Pi 5 | Accuracy |
|--------|---------------|----------|
| `base` | fast          | ok for clear speech |
| `small`| ~real time    | good (default) |
| `medium` | slow        | better, uses ~2 GB RAM |

Set `WHISPER_LANGUAGE` (for example `it`) if you always speak the same language. This skips language detection and makes transcripts more accurate.

## Tests

```bash
.venv/bin/pytest
```
