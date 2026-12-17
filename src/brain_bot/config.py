import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    telegram_token: str
    allowed_user_ids: frozenset[int]
    notes_dir: Path
    whisper_model: str
    whisper_compute_type: str
    whisper_language: str | None
    default_lang: str
    git_sync: bool
    # brain-core (Phase 3). Without a token the search commands answer "not configured".
    api_base: str = "http://127.0.0.1:8080"
    api_token: str = ""
    public_base: str = ""
    inbox_dir: str = "00-Inbox"    # where notes_dir sits inside the vault, for /similar


def load_config() -> Config:
    load_dotenv()

    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN is not set")

    raw_ids = os.environ.get("ALLOWED_USER_IDS", "")
    allowed = frozenset(int(x) for x in raw_ids.replace(" ", "").split(",") if x)
    if not allowed:
        raise SystemExit("ALLOWED_USER_IDS must contain at least one Telegram user id")

    notes_dir = Path(os.environ.get("NOTES_DIR", "./notes")).expanduser()
    notes_dir.mkdir(parents=True, exist_ok=True)

    return Config(
        telegram_token=token,
        allowed_user_ids=allowed,
        notes_dir=notes_dir,
        whisper_model=os.environ.get("WHISPER_MODEL", "small"),
        whisper_compute_type=os.environ.get("WHISPER_COMPUTE_TYPE", "int8"),
        whisper_language=os.environ.get("WHISPER_LANGUAGE") or None,
        default_lang=os.environ.get("DEFAULT_LANG", "it").strip().lower() or "it",
        git_sync=os.environ.get("GIT_SYNC", "false").lower() in {"1", "true", "yes"},
        api_base=os.environ.get("BRAIN_API_BASE", "http://127.0.0.1:8080").strip(),
        api_token=os.environ.get("BRAIN_API_TOKEN", "").strip(),
        public_base=os.environ.get("BRAIN_PUBLIC_BASE", "").strip(),
        inbox_dir=os.environ.get("BRAIN_INBOX_DIR", "00-Inbox").strip().strip("/"),
    )
