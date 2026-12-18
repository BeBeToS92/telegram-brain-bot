import httpx

from brain_bot.core_client import CoreClient, CoreRejected
from brain_bot.formatting import MAX_MESSAGE, conflict_message, notes_message, todo_message
from brain_bot.watchdog import MESSAGES, Watchdog


async def test_watchdog_alerts_once_per_transition():
    states = iter(["ok", "down", "down", "down", "degraded", "ok", "ok"])
    sent, fail = [], [True]

    async def status():
        return next(states)

    async def send(text):
        if fail.pop() if fail else False:
            raise OSError("offline")
        sent.append(text)

    dog = Watchdog(status, send)
    await dog.check()
    try:
        await dog.check()                 # the send fails, so it is not recorded
    except OSError:
        pass
    for _ in range(5):
        await dog.check()
    assert sent == [MESSAGES["down"], MESSAGES["degraded"], MESSAGES["ok"]]


async def test_status_is_down_when_nothing_listens():
    assert await CoreClient("http://127.0.0.1:1", "t").status() == "down"


async def test_conflict_answer_reaches_the_user(monkeypatch):
    async def fake(self, method, url, **kw):
        return httpx.Response(409, json={"detail": "run /conflicts again"}, request=httpx.Request(method, url))

    monkeypatch.setattr(httpx.AsyncClient, "request", fake)
    try:
        await CoreClient("http://core", "t").resolve("a", "b", "current")
    except CoreRejected as e:
        assert str(e) == "run /conflicts again"
    else:
        raise AssertionError("expected CoreRejected")


def test_conflict_message_stays_within_the_limit():
    c = {"path": "a<b.md", "device": "ABC", "when": "2026-10-09 14:23", "added": 4, "removed": 1,
         "diff": "+<&>\n" * 2000, "missing": False}
    text = conflict_message(1, c)
    assert len(text) <= MAX_MESSAGE and text.endswith("</pre>")
    assert "a&lt;b.md" in text and "+4 / -1 lines vs current" in text


def _todos(n):
    items = [{"key": f"{i:08x}", "text": f"task <{i}>", "overdue": i == 0, "due": None, "line": i}
             for i in range(n)]
    return {"notes": [{"path": "02-Areas/Ark Nova.md", "title": "Ark Nova", "items": items}]}


def test_todo_message_groups_filters_and_truncates():
    text = todo_message(_todos(3))
    assert "<b>Ark Nova</b> (3)" in text and "⚠️ task &lt;0&gt; /done_00000000" in text
    assert "No open todos matching" in todo_message(_todos(3), "heat")
    assert "3</b> open" in todo_message(_todos(3), "ark")
    long = todo_message(_todos(600))
    assert len(long) <= MAX_MESSAGE and "more. Narrow it" in long


def test_notes_message_truncates():
    notes = [{"path": f"n{i}.md", "title": "x" * 100} for i in range(100)]
    text = notes_message("head", notes, None)
    assert len(text) <= MAX_MESSAGE and "more" in text.splitlines()[-1]
