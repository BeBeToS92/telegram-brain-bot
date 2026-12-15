from datetime import datetime, timezone

from brain_bot.notes import Note, render, save

CREATED = datetime(2026, 9, 27, 21, 30, tzinfo=timezone.utc)


def test_title_uses_first_words_and_strips_unsafe_chars():
    note = Note(kind="text", body="Idea: build a #brain [bot] with / whisper and more words here", created=CREATED)
    assert note.title == "Idea build a brain bot with whisper and"


def test_title_falls_back_to_kind():
    assert Note(kind="voice", body="  ?? ", created=CREATED).title == "Voice"


def test_render_voice_frontmatter_follows_vault_contract_and_marks_polish_pending():
    note = Note(kind="voice", body="ciao mondo", created=CREATED, lang="it", duration=12.6)
    assert render(note) == (
        "---\n"
        'title: "ciao mondo"\n'
        "type: inbox\n"
        "lang: it\n"
        "aliases: []\n"
        "tags:\n"
        "  - meta/inbox\n"
        "  - type/inbox\n"
        "created: 2026-09-27\n"
        "status: draft\n"
        "source: telegram\n"
        "kind: voice\n"
        "captured: 2026-09-27T21:30:00+00:00\n"
        "duration: 13\n"
        "polish: pending\n"
        "---\n"
        "\n"
        "ciao mondo\n"
    )


def test_audio_is_polishable_text_is_not():
    audio = render(Note(kind="audio", body="x y", created=CREATED))
    text = render(Note(kind="text", body="x y", created=CREATED))
    assert "polish: pending" in audio
    assert "polish:" not in text


def test_title_with_colon_and_quotes_stays_valid_yaml():
    note = Note(kind="text", body='say "hi": it\'s fine', created=CREATED)
    line = next(ln for ln in render(note).splitlines() if ln.startswith("title:"))
    assert line.startswith('title: "') and line.endswith('"')


def test_save_avoids_overwriting(tmp_path):
    note = Note(kind="text", body="same note", created=CREATED)
    first = save(note, tmp_path)
    second = save(note, tmp_path)
    assert first.name == "2026-09-27 2130 same note.md"
    assert second.name == "2026-09-27 2130 same note (2).md"
    assert first.read_text(encoding="utf-8").endswith("same note\n")
