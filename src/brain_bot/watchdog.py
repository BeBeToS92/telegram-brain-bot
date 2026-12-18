"""Is brain-core alive? The one health check that cannot live inside brain-core.

A dead core sends no digest, and silence looks exactly like a quiet day.
"""
import asyncio
import logging
from typing import Awaitable, Callable

log = logging.getLogger(__name__)

INTERVAL = 300.0
FIRST_DELAY = 60.0          # let the core finish booting before judging it

MESSAGES = {
    "ok": "✅ brain-core is back",
    "down": "🔴 brain-core is down: no search and no digest. Captures still work.",
    "degraded": "🔴 brain-core scheduler is stalled: no digest or alerts. Restart brain-core.",
}


class Watchdog:
    """Alerts once per transition, never once per poll."""

    def __init__(self, status: Callable[[], Awaitable[str]], send: Callable[[str], Awaitable[object]]):
        self._status, self._send = status, send
        self.state = "ok"

    async def check(self) -> None:
        current = await self._status()
        if current != self.state:
            await self._send(MESSAGES[current])
            self.state = current          # only once sent, so a failed send is retried

    async def run(self) -> None:
        await asyncio.sleep(FIRST_DELAY)
        while True:
            try:
                await self.check()
            except Exception:
                log.exception("Watchdog check failed")
            await asyncio.sleep(INTERVAL)
