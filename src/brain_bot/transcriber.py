import logging
import threading
from dataclasses import dataclass
from pathlib import Path

from faster_whisper import WhisperModel

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Transcription:
    text: str
    language: str
    duration: float


class Transcriber:
    """Wraps a single faster-whisper model. Calls are serialized: the Pi has no spare cores."""

    def __init__(self, model_size: str, compute_type: str, language: str | None):
        log.info("Loading Whisper model %r (%s)…", model_size, compute_type)
        self._model = WhisperModel(model_size, device="cpu", compute_type=compute_type)
        self._language = language
        self._lock = threading.Lock()

    def transcribe(self, audio_path: Path) -> Transcription:
        with self._lock:
            segments, info = self._model.transcribe(
                str(audio_path),
                language=self._language,
                vad_filter=True,
                beam_size=5,
            )
            # segments is a lazy generator; the actual work happens here
            text = " ".join(s.text.strip() for s in segments).strip()
        return Transcription(text=text, language=info.language, duration=info.duration)
