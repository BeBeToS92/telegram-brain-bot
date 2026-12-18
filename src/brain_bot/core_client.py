"""Thin client over brain-core's HTTP API. The bot holds no search logic of its own."""
from dataclasses import dataclass
from urllib.parse import quote

import httpx


class CoreUnavailable(Exception):
    """brain-core is down, slow, or refused our token."""


class NotIndexed(Exception):
    """brain-core does not know this note (yet)."""


@dataclass(frozen=True)
class CoreClient:
    api_base: str
    token: str
    timeout: float = 10.0
    ask_timeout: float = 180.0

    async def _request(self, method: str, path: str, *, timeout: float | None = None, **kw) -> dict:
        try:
            async with httpx.AsyncClient(timeout=timeout or self.timeout) as client:
                r = await client.request(
                    method,
                    self.api_base.rstrip("/") + path,
                    headers={"Authorization": f"Bearer {self.token}", "Accept": "application/json"},
                    **kw,
                )
            if r.status_code == 404 and path.startswith("/related/"):
                raise NotIndexed(path)
            r.raise_for_status()
            return r.json()
        except (httpx.HTTPError, ValueError) as e:
            raise CoreUnavailable(str(e)) from e

    async def _get(self, path: str, params: dict) -> dict:
        return await self._request("GET", path, params=params)

    async def ask(self, question: str) -> dict:
        """RAG answer with its sources. Slow: a small model, maybe loading first."""
        return await self._request("POST", "/ask", data={"question": question}, timeout=self.ask_timeout)

    async def search(self, query: str, limit: int = 5) -> list[dict]:
        return (await self._get("/search", {"q": query, "limit": limit}))["results"]

    async def inbox(self, limit: int = 10) -> tuple[int, list[dict]]:
        data = await self._get("/inbox", {"limit": limit})
        return data["count"], data["notes"]

    async def related(self, path: str, limit: int = 5) -> list[dict]:
        """Unlinked neighbours of a note, by its vault-relative path."""
        return (await self._get("/related/" + quote(path), {"limit": limit}))["notes"]
