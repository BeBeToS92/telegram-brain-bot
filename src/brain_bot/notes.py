import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

# Characters Obsidian or common filesystems don't accept in note names
_UNSAFE = re.compile(r'[\\/:*?"<>|#^\[\]\n\r\t]+')
_TITLE_WORDS = 8

# Kinds that carry a raw Whisper transcript worth rewriting (see brain-core's polish job).
POLISHABLE = frozenset({"voice", "audio"})


@dataclass
class Note:
    kind: str  # "voice", "audio" or "text"
    body: str
    created: datetime
    lang: str = "it"  # note language: detected by Whisper for audio, a configured default for text
    duration: float | None = None
    tags: list[str] = field(default_factory=lambda: ["meta/inbox", "type/inbox"])

    @property
    def title(self) -> str:
        words = _UNSAFE.sub(" ", self.body).split()[:_TITLE_WORDS]
        title = " ".join(words).strip(" .")
        return title or self.kind.capitalize()


def render(note: Note) -> str:
    """Vault frontmatter contract (title, type, lang, aliases, tags, created, status) plus capture keys.

    `polish: pending` is the whole contract with brain-core: it rewrites the body of
    voice/audio notes once and keeps this raw transcript in a callout. Text is never polished.
    """
    lines = [
        "---",
        f"title: {json.dumps(note.title, ensure_ascii=False)}",
        "type: inbox",
        f"lang: {note.lang}",
        "aliases: []",
        "tags:",
        *(f"  - {tag}" for tag in note.tags),
        f"created: {note.created:%Y-%m-%d}",
        "status: draft",
        "source: telegram",
        f"kind: {note.kind}",
        f"captured: {note.created.isoformat(timespec='seconds')}",
    ]
    if note.duration is not None:
        lines.append(f"duration: {round(note.duration)}")
    if note.kind in POLISHABLE:
        lines.append("polish: pending")
    lines.append("---")
    return "\n".join(lines) + f"\n\n{note.body.strip()}\n"


def save(note: Note, notes_dir: Path) -> Path:
    stem = f"{note.created:%Y-%m-%d %H%M} {note.title}"
    path = notes_dir / f"{stem}.md"
    n = 2
    while path.exists():
        path = notes_dir / f"{stem} ({n}).md"
        n += 1
    path.write_text(render(note), encoding="utf-8")
    return path
