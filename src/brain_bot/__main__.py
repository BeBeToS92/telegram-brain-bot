import logging

from .bot import build_app
from .config import load_config
from .transcriber import Transcriber


def main() -> None:
    logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)

    cfg = load_config()
    transcriber = Transcriber(cfg.whisper_model, cfg.whisper_compute_type, cfg.whisper_language)
    app = build_app(cfg, transcriber)
    logging.info("Bot started, writing notes to %s", cfg.notes_dir)
    app.run_polling()


if __name__ == "__main__":
    main()
