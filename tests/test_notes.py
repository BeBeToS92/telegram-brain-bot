from datetime import datetime, timezone

from brain_bot.notes import Note, render, save

CREATED = datetime(2026, 9, 27, 21, 30, tzinfo=timezone.utc)


def test_title_uses_first_words_and_strips_unsafe_chars():
    note = Note(kind="text", body="Idea: build a #brain [bot] with / whisper and more words here", created=CREATED)
    assert note.title == "Idea build a brain bot with whisper and"


def test_title_falls_back_to_kind():
    assert Note(kind="voice", body="  ?? ", created=CREATED).title == "Voice"


def test_render_frontmatter():
    note = Note(kind="voice", body="ciao mondo", created=CREATED, language="it", duration=12.6)
    assert render(note) == (
        "---\n"
        "created: 2026-09-27T21:30:00+00:00\n"
        "source: telegram\n"
        "type: voice\n"
        "language: it\n"
        "duration: 13\n"
        "tags:\n"
        "  - inbox\n"
        "  - telegram\n"
        "---\n"
        "\n"
        "ciao mondo\n"
    )


def test_save_avoids_overwriting(tmp_path):
    note = Note(kind="text", body="same note", created=CREATED)
    first = save(note, tmp_path)
    second = save(note, tmp_path)
    assert first.name == "2026-09-27 2130 same note.md"
    assert second.name == "2026-09-27 2130 same note (2).md"
    assert first.read_text(encoding="utf-8").endswith("same note\n")
