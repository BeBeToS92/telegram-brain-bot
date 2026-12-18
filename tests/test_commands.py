import os

import httpx
import pytest

from brain_bot.core_client import CoreClient, CoreUnavailable, NotIndexed
from brain_bot.formatting import answer_message, inbox_message, search_message, similar_message
from brain_bot.history import History


# -- history / undo ---------------------------------------------------------

@pytest.fixture
def notes(tmp_path):
    d = tmp_path / "inbox"
    d.mkdir()
    return d


def make(notes, name):
    p = notes / name
    p.write_text("x", encoding="utf-8")
    return p


def test_undo_deletes_newest_untouched_note(notes):
    h = History(notes)
    a, b = make(notes, "a.md"), make(notes, "b.md")
    h.record(a), h.record(b)
    assert h.undo() == ("deleted", b)
    assert a.exists() and not b.exists()
    assert [s.path for s in h.last()] == [a]


def test_undo_on_empty_stack(notes):
    assert History(notes).undo() == ("empty", None)


def test_undo_refuses_a_note_changed_since_capture(notes):
    h = History(notes)
    p = make(notes, "a.md")
    h.record(p)
    st = p.stat()
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))   # polish rewrote it
    assert h.undo() == ("changed", p)
    assert p.exists()


def test_undo_when_already_deleted(notes):
    h = History(notes)
    p = make(notes, "a.md")
    h.record(p)
    p.unlink()
    assert h.undo() == ("gone", p)
    assert h.undo() == ("empty", None)


def test_undo_never_deletes_outside_notes_dir(notes, tmp_path):
    h = History(notes)
    outside = tmp_path / "precious.md"
    outside.write_text("x")
    h.record(outside)
    assert h.undo() == ("outside", outside)
    assert outside.exists()


def test_history_is_bounded(notes):
    h = History(notes, max_entries=2)
    for n in "abc":
        h.record(make(notes, f"{n}.md"))
    assert [s.path.name for s in h.last(10)] == ["c.md", "b.md"]


# -- formatting -------------------------------------------------------------

HIT = {"path": "A & B/Note.md", "title": "Tom <&> Jerry", "snippet": "a &lt;tag&gt; <mark>match</mark> here",
       "obsidian": "obsidian://open?vault=SecondBrain&file=A%20%26%20B%2FNote.md"}


def test_search_message_escapes_title_and_converts_marks():
    msg = search_message("q", [HIT], "https://pi.example.ts.net/")
    assert "<b>Tom &lt;&amp;&gt; Jerry</b>" in msg
    assert "a &lt;tag&gt; <b>match</b> here" in msg
    assert "<mark>" not in msg
    assert 'href="obsidian://open?vault=SecondBrain&amp;file=A%20%26%20B%2FNote.md"' in msg
    assert 'href="https://pi.example.ts.net/note/A%20%26%20B/Note.md"' in msg


def test_search_message_without_public_base_has_no_web_link():
    assert ">web<" not in search_message("q", [HIT], None)


def test_search_message_no_hits_escapes_query():
    assert search_message("<x>", [], None) == "Nothing for “&lt;x&gt;”."


def test_search_message_fits_telegram_limit():
    hits = [dict(HIT, snippet="word " * 200) for _ in range(30)]
    assert len(search_message("q", hits, None)) <= 4000


def test_inbox_message():
    assert "empty" in inbox_message(0, [], None)
    msg = inbox_message(12, [{"path": "00-Inbox/x.md", "title": "Buy <milk>"}], None)
    assert "<b>12</b>" in msg and "Buy &lt;milk&gt;" in msg and "and 11 more" in msg


# -- core client ------------------------------------------------------------

def patch_transport(monkeypatch, handler):
    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient",
                        lambda **kw: real(transport=httpx.MockTransport(handler), **kw))


async def test_search_sends_bearer_and_parses(monkeypatch):
    seen = {}

    def handler(request):
        seen["auth"], seen["url"] = request.headers["authorization"], str(request.url)
        return httpx.Response(200, json={"results": [{"path": "a.md"}]})

    patch_transport(monkeypatch, handler)
    assert await CoreClient("http://core/", "tok").search("héllo", 3) == [{"path": "a.md"}]
    assert seen["auth"] == "Bearer tok"
    assert seen["url"].startswith("http://core/search?") and "limit=3" in seen["url"]


@pytest.mark.parametrize("handler", [
    lambda r: httpx.Response(401),
    lambda r: httpx.Response(200, text="not json"),
    lambda r: (_ for _ in ()).throw(httpx.ConnectError("down")),
])
async def test_core_failures_become_core_unavailable(monkeypatch, handler):
    patch_transport(monkeypatch, handler)
    with pytest.raises(CoreUnavailable):
        await CoreClient("http://core", "tok").inbox()


async def test_related_quotes_the_path(monkeypatch):
    seen = {}

    def handler(request):
        seen["path"] = request.url.raw_path.decode()
        return httpx.Response(200, json={"notes": [{"path": "a.md", "title": "A"}]})

    patch_transport(monkeypatch, handler)
    assert await CoreClient("http://core", "tok").related("00-Inbox/a #1.md") == [{"path": "a.md", "title": "A"}]
    assert seen["path"].startswith("/related/00-Inbox/a%20%231.md?")


async def test_related_unknown_note(monkeypatch):
    patch_transport(monkeypatch, lambda r: httpx.Response(404))
    with pytest.raises(NotIndexed):
        await CoreClient("http://core", "tok").related("00-Inbox/x.md")


def test_similar_message_escapes():
    assert "Nothing resembles <b>&lt;x&gt;</b>" in similar_message("<x>", [], None)
    msg = similar_message("n", [{"path": "a.md", "title": "A <b>"}], "https://pi.example")
    assert "A &lt;b&gt;" in msg and 'href="https://pi.example/note/a.md"' in msg


async def test_ask_posts_the_question(monkeypatch):
    seen = {}

    def handler(request):
        seen["method"], seen["body"] = request.method, request.content.decode()
        return httpx.Response(200, json={"answer": "a"})

    patch_transport(monkeypatch, handler)
    assert await CoreClient("http://core", "tok").ask("che cosa?") == {"answer": "a"}
    assert seen == {"method": "POST", "body": "question=che+cosa%3F"}


def test_answer_message_escapes_links_and_fits():
    data = {"answer": "<b> [1] " + "&" * 6000, "uncited": False, "invalid": [9],
            "sources": [{"n": 1, "path": "a.md", "title": "A <x>", "obsidian": "obsidian://open?file=a"}]}
    msg = answer_message(data, None)
    assert len(msg) <= 4000 and "&lt;b&gt; [1]" in msg and "A &lt;x&gt;" in msg and "don't exist" in msg
