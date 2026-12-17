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

    async def _get(self, path: str, params: dict) -> dict:
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                r = await client.get(
                    self.api_base.rstrip("/") + path,
                    params=params,
                    headers={"Authorization": f"Bearer {self.token}", "Accept": "application/json"},
                )
            if r.status_code == 404 and path.startswith("/related/"):
                raise NotIndexed(path)
            r.raise_for_status()
            return r.json()
        except (httpx.HTTPError, ValueError) as e:
            raise CoreUnavailable(str(e)) from e

    async def search(self, query: str, limit: int = 5) -> list[dict]:
        return (await self._get("/search", {"q": query, "limit": limit}))["results"]

    async def inbox(self, limit: int = 10) -> tuple[int, list[dict]]:
        data = await self._get("/inbox", {"limit": limit})
        return data["count"], data["notes"]

    async def related(self, path: str, limit: int = 5) -> list[dict]:
        """Unlinked neighbours of a note, by its vault-relative path."""
        return (await self._get("/related/" + quote(path), {"limit": limit}))["notes"]
