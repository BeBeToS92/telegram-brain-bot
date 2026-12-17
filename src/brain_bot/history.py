"""Remembers what this process saved, so /last can show it and /undo can take it back.

In memory on purpose: /undo is for "oops, that was a mistake" seconds after capture, not an audit
log. After a restart the stack is empty and /undo says so.
"""
import logging
from collections import deque
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

MAX_ENTRIES = 20


@dataclass(frozen=True)
class Saved:
    path: Path
    mtime_ns: int


class History:
    def __init__(self, notes_dir: Path, max_entries: int = MAX_ENTRIES):
        self._notes_dir = notes_dir.resolve()
        self._stack: deque[Saved] = deque(maxlen=max_entries)

    def record(self, path: Path) -> None:
        self._stack.append(Saved(path, path.stat().st_mtime_ns))

    def last(self, n: int = 5) -> list[Saved]:
        """Newest first."""
        return list(reversed(self._stack))[:n]

    def undo(self) -> tuple[str, Path | None]:
        """Delete the newest saved note. Returns (outcome, path).

        Outcomes: `empty`, `gone` (already removed), `changed` (edited or polished since capture,
        left alone so no edit is lost), `outside` (never delete beyond notes_dir), `deleted`.
        A refused entry stays on the stack only for `changed`.
        """
        if not self._stack:
            return "empty", None
        saved = self._stack[-1]
        path = saved.path
        if not path.exists():
            self._stack.pop()
            return "gone", path
        if not path.resolve().is_relative_to(self._notes_dir):
            self._stack.pop()
            return "outside", path
        if path.stat().st_mtime_ns != saved.mtime_ns:
            return "changed", path
        path.unlink()
        self._stack.pop()
        return "deleted", path
