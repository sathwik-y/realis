"""robots.txt compliance + polite rate limiting. One parser cached per host."""

from __future__ import annotations

import asyncio
import time
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx


class RobotsPolicy:
    def __init__(self, *, user_agent: str, rate_limit_rps: float) -> None:
        self._ua = user_agent
        self._min_interval = 1.0 / rate_limit_rps if rate_limit_rps > 0 else 0.0
        self._parsers: dict[str, RobotFileParser] = {}
        self._last_request = 0.0

    async def load_host(self, base_url: str) -> None:
        host = self._host(base_url)
        if host in self._parsers:
            return
        parser = RobotFileParser()
        parsed = urlparse(base_url)
        robots_url = f"{parsed.scheme}://{host}/robots.txt"
        try:
            async with httpx.AsyncClient(timeout=10, headers={"User-Agent": self._ua}) as client:
                resp = await client.get(robots_url)
            parser.parse(resp.text.splitlines() if resp.status_code == 200 else [])
        except httpx.HTTPError:
            parser.parse([])  # unreachable robots.txt → allow all
        self._parsers[host] = parser

    def allowed(self, url: str) -> bool:
        parser = self._parsers.get(self._host(url))
        return True if parser is None else parser.can_fetch(self._ua, url)

    async def throttle(self) -> None:
        if self._min_interval <= 0:
            return
        wait = self._min_interval - (time.monotonic() - self._last_request)
        if wait > 0:
            await asyncio.sleep(wait)
        self._last_request = time.monotonic()

    @staticmethod
    def _host(url: str) -> str:
        return urlparse(url).netloc
