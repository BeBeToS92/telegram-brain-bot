"""Telegram HTML for search results. Pure, so tests need no Telegram."""
import re
from html import escape
from urllib.parse import quote

_MARK = re.compile(r"</?mark>")
MAX_MESSAGE = 4000  # Telegram's hard limit is 4096


def _link(label: str, url: str) -> str:
    return f'<a href="{escape(url, quote=True)}">{label}</a>'


def _links(path: str, obsidian: str | None, public_base: str | None) -> str:
    parts = []
    if obsidian:
        parts.append(_link("Obsidian", obsidian))
    if public_base:
        parts.append(_link("web", f"{public_base.rstrip('/')}/note/{quote(path)}"))
    return " · ".join(parts)


def search_message(query: str, hits: list[dict], public_base: str | None) -> str:
    if not hits:
        return f"Nothing for “{escape(query)}”."
    blocks = []
    for h in hits:
        # The core already HTML-escapes the snippet and wraps matches in <mark>.
        snippet = _MARK.sub(lambda m: "</b>" if m.group().startswith("</") else "<b>", h.get("snippet", ""))
        lines = [f"<b>{escape(h['title'])}</b>", snippet, _links(h["path"], h.get("obsidian"), public_base)]
        blocks.append("\n".join(x for x in lines if x))
    return "\n\n".join(blocks)[:MAX_MESSAGE]


def answer_message(data: dict, public_base: str | None) -> str:
    warnings = []
    if data.get("invalid"):
        warnings.append("⚠️ Cites sources that don't exist.")
    if data.get("uncited"):
        warnings.append("⚠️ No citations: treat with suspicion.")
    sources = []
    for s in data.get("sources", []):
        links = _links(s["path"], s.get("obsidian"), public_base)
        sources.append(f"[{s['n']}] {escape(s['title'])}" + (f" — {links}" if links else ""))
    tail = "\n".join(warnings + sources)
    # Trim the raw answer, never the finished HTML: a cut tag or entity makes Telegram reject it.
    answer = data["answer"]
    room = MAX_MESSAGE - len(tail) - 2
    while len(escape(answer)) > room:
        answer = answer[: int(len(answer) * 0.9)].rstrip() + "…"
    return f"{escape(answer)}\n\n{tail}" if tail else escape(answer)


def inbox_message(count: int, notes: list[dict], public_base: str | None) -> str:
    if not count:
        return "Inbox is empty. 🎉"
    lines = [f"📥 <b>{count}</b> in the inbox"]
    for n in notes:
        links = _links(n["path"], n.get("obsidian"), public_base)
        lines.append(f"• {escape(n['title'])}" + (f" — {links}" if links else ""))
    if count > len(notes):
        lines.append(f"…and {count - len(notes)} more")
    return "\n".join(lines)[:MAX_MESSAGE]


def similar_message(name: str, notes: list[dict], public_base: str | None) -> str:
    if not notes:
        return f"Nothing resembles <b>{escape(name)}</b> yet."
    lines = [f"🧭 Similar to <b>{escape(name)}</b>"]
    for n in notes:
        links = _links(n["path"], n.get("obsidian"), public_base)
        lines.append(f"• {escape(n['title'])}" + (f" — {links}" if links else ""))
    return "\n".join(lines)[:MAX_MESSAGE]


DIFF_CHARS = 2500


def conflict_message(number: int, c: dict) -> str:
    who = f"conflict from {c['device']}" if c.get("device") else "conflict"
    head = f"{number}. <b>{escape(c['path'])}</b>\n{escape(who)}" + (f", {c['when']}" if c.get("when") else "")
    if c.get("missing"):
        head += "\nThe note itself is gone: keeping the conflict restores it."
    if c.get("diff") is None:
        return head + "\n(binary file, no diff)"
    head += f"\n+{c['added']} / -{c['removed']} lines vs current"
    diff = c["diff"]
    if len(diff) > DIFF_CHARS:
        diff = diff[:DIFF_CHARS] + "\n… (cut: check the file before choosing)"
    # Escaping can grow the text past the limit: trim the raw diff, never the finished HTML.
    while diff and len(head) + len(escape(diff)) > MAX_MESSAGE:
        diff = diff[: int(len(diff) * 0.8)]
    return f"{head}\n<pre>{escape(diff)}</pre>" if diff else head + "\nSame text, only bytes differ."


def todo_message(data: dict, needle: str = "") -> str:
    """Open tasks grouped by note. Whole lines are dropped to fit, never cut through a tag."""
    groups = data["notes"]
    if needle:
        groups = [g for g in groups if needle.lower() in f"{g['path']} {g['title']}".lower()]
    total = sum(len(g["items"]) for g in groups)
    if not total:
        return f"No open todos matching “{escape(needle)}”." if needle else "No open todos. 🎉"
    overdue = sum(1 for g in groups for i in g["items"] if i["overdue"])
    text = f"☑️ <b>{total}</b> open" + (f" ({overdue} overdue)" if overdue else "")
    shown = 0
    for g in groups:
        head = f"\n\n<b>{escape(g['title'])}</b> ({len(g['items'])})"
        for item in g["items"]:
            flag = "⚠️ " if item["overdue"] else ""
            line = f"\n• {flag}{escape(item['text'][:200])} /done_{item['key']}"
            if len(text) + len(head) + len(line) > MAX_MESSAGE - 80:
                return text + f"\n\n…and {total - shown} more. Narrow it with /todo &lt;note name&gt;"
            text += head + line
            head, shown = "", shown + 1
    return text


def notes_message(heading: str, notes: list[dict], public_base: str | None) -> str:
    lines = [heading]
    for n in notes:
        links = _links(n["path"], n.get("obsidian"), public_base)
        line = f"• {escape(n['title'])}" + (f" — {links}" if links else "")
        if sum(map(len, lines)) + len(line) > MAX_MESSAGE - 80:
            lines.append(f"…and {len(notes) - len(lines) + 1} more")
            break
        lines.append(line)
    return "\n".join(lines)
