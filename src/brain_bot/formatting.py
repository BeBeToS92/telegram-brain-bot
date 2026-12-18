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
