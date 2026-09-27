import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

# Characters Obsidian or common filesystems don't accept in note names
_UNSAFE = re.compile(r'[\\/:*?"<>|#^\[\]\n\r\t]+')
_TITLE_WORDS = 8


@dataclass
class Note:
    kind: str  # "voice", "audio" or "text"
    body: str
    created: datetime
    language: str | None = None
    duration: float | None = None
    tags: list[str] = field(default_factory=lambda: ["inbox", "telegram"])

    @property
    def title(self) -> str:
        words = _UNSAFE.sub(" ", self.body).split()[:_TITLE_WORDS]
        title = " ".join(words).strip(" .")
        return title or self.kind.capitalize()


def render(note: Note) -> str:
    lines = [
        "---",
        f"created: {note.created.isoformat(timespec='seconds')}",
        "source: telegram",
        f"type: {note.kind}",
    ]
    if note.language:
        lines.append(f"language: {note.language}")
    if note.duration is not None:
        lines.append(f"duration: {round(note.duration)}")
    lines.append("tags:")
    lines.extend(f"  - {tag}" for tag in note.tags)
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
