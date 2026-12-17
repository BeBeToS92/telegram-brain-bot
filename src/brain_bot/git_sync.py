import logging
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)


def commit_and_push(note_path: Path) -> None:
    """Commit a new note and push it. Failures are logged, never raised: the note is already on disk."""
    repo = note_path.parent

    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)

    try:
        git("add", note_path.name)
        git("commit", "-m", f"Add note: {note_path.stem}")
        git("pull", "--rebase", "--autostash")
        git("push")
    except subprocess.CalledProcessError as e:
        log.error("git sync failed (%s): %s", " ".join(e.cmd), e.stderr.strip())


def remove_and_push(note_path: Path) -> None:
    """Record a deleted note (`/undo`). Same contract as commit_and_push: log, never raise."""
    repo = note_path.parent

    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)

    try:
        git("add", "-A", "--", note_path.name)
        git("commit", "-m", f"Remove note: {note_path.stem}")
        git("pull", "--rebase", "--autostash")
        git("push")
    except subprocess.CalledProcessError as e:
        log.error("git sync failed (%s): %s", " ".join(e.cmd), e.stderr.strip())
