"""Thin client for brain-api (/q and /inbox). No second copy of the search logic.

The formatting functions are pure so they're testable without Telegram or a server.
Output is Telegram HTML: note text is full of `*`, `_` and `[`, which break
Telegram's Markdown parser, while brain-api snippets are already HTML-escaped.
"""

import html
import re
from urllib.parse import quote

import httpx

MAX_MESSAGE = 4000          # Telegram's hard limit is 4096
_MARK = re.compile(r"</?mark>")


class BrainApi:
    def __init__(self, base_url: str, token: str, public_url: str | None = None, timeout: float = 10):
        self.base_url = base_url.rstrip("/")
        self.public_url = (public_url or base_url).rstrip("/")
        self._headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
        self._timeout = timeout

    async def _get(self, path: str, params: dict) -> dict:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            r = await client.get(f"{self.base_url}{path}", params=params, headers=self._headers)
            r.raise_for_status()
            return r.json()

    async def search(self, query: str, limit: int = 5) -> list[dict]:
        return (await self._get("/search", {"q": query, "limit": limit}))["results"]

    async def inbox(self, limit: int = 15) -> tuple[int, list[dict]]:
        data = await self._get("/inbox", {"limit": limit})
        return data["count"], data["notes"]


def _links(path: str, public_url: str) -> str:
    p = quote(path)
    # https → /open/ → obsidian:// : Telegram only reliably linkifies http(s) URLs.
    return (f'<a href="{html.escape(public_url)}/open/{p}">Obsidian</a> · '
            f'<a href="{html.escape(public_url)}/note/{p}">web</a>')


def _fit(blocks: list[str], sep: str = "\n\n") -> str:
    out, size = [], 0
    for b in blocks:
        if size + len(b) + len(sep) > MAX_MESSAGE:
            break
        out.append(b)
        size += len(b) + len(sep)
    return sep.join(out)


def format_results(query: str, hits: list[dict], public_url: str) -> str:
    if not hits:
        return f"Nothing for “{html.escape(query)}”."
    blocks = []
    for h in hits:
        title = html.escape(h["title"])
        heading = f" › {html.escape(h['heading'])}" if h.get("heading") else ""
        # snippet is HTML-escaped by brain-api; only <mark> needs translating.
        snippet = _MARK.sub(lambda m: m.group(0).replace("mark", "b"), h.get("snippet") or "")
        blocks.append(f"<b>{title}</b>{heading}\n{snippet}\n{_links(h['path'], public_url)}")
    return _fit(blocks)


def format_inbox(count: int, notes: list[dict], public_url: str) -> str:
    if not count:
        return "📥 Inbox zero."
    lines = [f"📥 <b>{count}</b> in inbox"]
    for n in notes:
        lines.append(f'• <a href="{html.escape(public_url)}/note/{quote(n["path"])}">{html.escape(n["title"])}</a>')
    if count > len(notes):
        lines.append(f"…and {count - len(notes)} more")
    return _fit(lines, sep="\n")
