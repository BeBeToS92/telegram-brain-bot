"""Thin client over brain-core's HTTP API. The bot holds no search logic of its own."""
from dataclasses import dataclass
from urllib.parse import quote

import httpx


class CoreUnavailable(Exception):
    """brain-core is down, slow, or refused our token."""


class NotIndexed(Exception):
    """brain-core does not know this note (yet)."""


class CoreRejected(Exception):
    """brain-core understood and said no: stale, already resolved or unknown. The text is for the user."""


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
            if r.status_code in (404, 409):
                raise CoreRejected(r.json().get("detail", "Not found"))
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

    # -- ambient (Phase 6) ---------------------------------------------------

    async def status(self) -> str:
        """/healthz is public. Anything but a sane answer counts as down."""
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                r = await client.get(self.api_base.rstrip("/") + "/healthz")
                r.raise_for_status()
                return "degraded" if r.json()["status"] != "ok" else "ok"
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return "down"

    async def digest(self) -> dict:
        # May ask restic, which talks to the off-site repository.
        return await self._request("GET", "/digest", timeout=120.0)

    async def yesterday(self) -> dict:
        return await self._get("/yesterday", {})

    async def conflicts(self) -> list[dict]:
        return (await self._get("/conflicts", {}))["conflicts"]

    async def resolve(self, ident: str, rev: str, keep: str) -> dict:
        return await self._request("POST", f"/conflicts/{quote(ident)}", data={"rev": rev, "keep": keep},
                                   timeout=60.0)

    async def todos(self) -> dict:
        return await self._get("/todo", {})

    async def done(self, key: str) -> dict:
        return await self._request("POST", f"/todo/{quote(key)}/done")

    async def resurface(self, ident: str, action: str) -> dict:
        return await self._request("POST", f"/resurface/{quote(ident)}", data={"action": action})
