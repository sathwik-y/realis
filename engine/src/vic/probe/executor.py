"""HTTP probe executor with the sandbox safety rails: host allowlist, strict TLS, no
cross-domain redirects, and 429 auto-throttle. In tests an httpx ASGITransport points at an
in-process fake vendor (no network).
"""

from __future__ import annotations

import asyncio
import base64
import time
from urllib.parse import urlparse

import httpx

from ..core.errors import AllowlistViolation
from .models import ProbeRequest, ProbeResponse


def apply_auth(headers: dict, auth_type: str, credential: str | None) -> dict:
    out = dict(headers)
    if not credential:
        return out
    if auth_type == "BEARER" or auth_type == "OAUTH2":
        out["Authorization"] = f"Bearer {credential}"
    elif auth_type == "API_KEY":
        out["X-API-Key"] = credential
    elif auth_type == "BASIC":
        out["Authorization"] = "Basic " + base64.b64encode(credential.encode()).decode()
    return out


class ProbeExecutor:
    def __init__(
        self,
        *,
        allowed_hosts: set[str],
        transport: httpx.AsyncBaseTransport | None = None,
        timeout: float = 30.0,
        max_retry_after: float = 5.0,
        verify_tls: bool = True,
    ) -> None:
        self._allowed = allowed_hosts
        self._transport = transport
        self._timeout = timeout
        self._max_retry_after = max_retry_after
        self._verify = verify_tls

    @staticmethod
    def _norm(host: str) -> str:
        return host[4:] if host.startswith("www.") else host

    def _host_allowed(self, host: str) -> bool:
        """A probe host is allowed if it equals, or is a sub/parent-domain of, any declared host
        (the vendor's docs/sandbox/prod hosts). So docs on agify.io permits probing api.agify.io,
        while unrelated hosts stay blocked. www. is ignored on both sides."""
        h = self._norm(host)
        for declared in self._allowed:
            d = self._norm(declared)
            if h == d or h.endswith("." + d) or d.endswith("." + h):
                return True
        return False

    async def execute(self, req: ProbeRequest) -> ProbeResponse:
        host = urlparse(req.url).netloc
        if not self._host_allowed(host):
            raise AllowlistViolation(f"{host} is not in the allowlist {sorted(self._allowed)}")

        kwargs: dict = {"timeout": self._timeout, "follow_redirects": False}
        if self._transport is not None:
            kwargs["transport"] = self._transport
        else:
            kwargs["verify"] = self._verify

        async with httpx.AsyncClient(**kwargs) as client:
            for attempt in range(2):
                start = time.monotonic()
                try:
                    resp = await client.request(
                        req.method, req.url, headers=req.headers, params=req.query, json=req.body
                    )
                except httpx.HTTPError as e:
                    latency = int((time.monotonic() - start) * 1000)
                    return ProbeResponse(0, {}, None, latency, str(e))
                latency = int((time.monotonic() - start) * 1000)
                if resp.status_code == 429 and attempt == 0:
                    await asyncio.sleep(self._retry_after(resp))
                    continue
                return ProbeResponse(
                    resp.status_code, dict(resp.headers), self._parse(resp), latency
                )

    def _retry_after(self, resp: httpx.Response) -> float:
        raw = resp.headers.get("Retry-After", "")
        delay = float(raw) if raw.isdigit() else 1.0
        return min(delay, self._max_retry_after)

    @staticmethod
    def _parse(resp: httpx.Response) -> object:
        if "json" in resp.headers.get("content-type", ""):
            try:
                return resp.json()
            except ValueError:
                return resp.text
        return resp.text
