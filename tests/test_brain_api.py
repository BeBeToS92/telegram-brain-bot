from brain_bot.brain_api import MAX_MESSAGE, format_inbox, format_results

PUBLIC = "https://pi.tailnet.ts.net"


def hit(**kw):
    base = {"path": "01-Projects/A B.md", "title": "A & B", "heading": "Setup",
            "snippet": "install <mark>tailscale</mark> &lt;now&gt;"}
    base.update(kw)
    return base


def test_results_are_telegram_html():
    text = format_results("tailscale", [hit()], PUBLIC)
    assert "<b>A &amp; B</b> › Setup" in text
    assert "install <b>tailscale</b> &lt;now&gt;" in text           # mark → b, escaping preserved
    assert "<mark>" not in text
    assert f'<a href="{PUBLIC}/open/01-Projects/A%20B.md">Obsidian</a>' in text
    assert f'<a href="{PUBLIC}/note/01-Projects/A%20B.md">web</a>' in text


def test_no_results_escapes_query():
    assert format_results("<x>", [], PUBLIC) == "Nothing for “&lt;x&gt;”."


def test_results_fit_in_one_message():
    hits = [hit(snippet="word " * 300) for _ in range(20)]
    assert len(format_results("q", hits, PUBLIC)) <= MAX_MESSAGE


def test_inbox():
    text = format_inbox(3, [{"path": "00-Inbox/n.md", "title": "Buy <milk>"}], PUBLIC)
    assert text.startswith("📥 <b>3</b> in inbox")
    assert "Buy &lt;milk&gt;" in text and "…and 2 more" in text
    assert format_inbox(0, [], PUBLIC) == "📥 Inbox zero."
