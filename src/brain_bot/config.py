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
    git_sync: bool
    # brain-api (Phase 2 search). /q and /inbox are only registered when the URL is set.
    brain_api_url: str | None = None
    brain_api_token: str | None = None
    brain_public_url: str | None = None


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

    brain_api_url = os.environ.get("BRAIN_API_URL", "").strip() or None
    brain_api_token = os.environ.get("BRAIN_API_TOKEN", "").strip() or None
    if brain_api_url and not brain_api_token:
        raise SystemExit("BRAIN_API_URL is set but BRAIN_API_TOKEN is not")

    return Config(
        telegram_token=token,
        allowed_user_ids=allowed,
        notes_dir=notes_dir,
        whisper_model=os.environ.get("WHISPER_MODEL", "small"),
        whisper_compute_type=os.environ.get("WHISPER_COMPUTE_TYPE", "int8"),
        whisper_language=os.environ.get("WHISPER_LANGUAGE") or None,
        git_sync=os.environ.get("GIT_SYNC", "false").lower() in {"1", "true", "yes"},
        brain_api_url=brain_api_url,
        brain_api_token=brain_api_token,
        brain_public_url=os.environ.get("BRAIN_PUBLIC_URL", "").strip() or None,
    )
