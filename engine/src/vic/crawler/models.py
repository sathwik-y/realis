"""Crawler data shapes."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

DEFAULT_USER_AGENT = (
    "VeritasBot/0.1 (+https://github.com/sathwik/verifying-integration-compiler)"
)


@dataclass
class CrawlConfig:
    docs_url: str
    max_depth: int = 4
    rate_limit_rps: float = 1.0
    js_rendering: bool = True
    extra_sources: list[str] = field(default_factory=list)
    session_cookies: list[dict] | None = None
    user_agent: str = DEFAULT_USER_AGENT
    max_pages: int = 200


@dataclass
class RenderedPage:
    url: str
    status: int
    html: str
    text: str
    screenshot_png: bytes
    links: list[str]
    code_samples: list[str]


@dataclass
class CrawledDocument:
    document_id: uuid.UUID
    url: str
    content_hash: str
    s3_key_html: str
    s3_key_screenshot: str
    crawl_pass: int
    text: str
    links: list[str]
    code_samples: list[str]


@dataclass
class CrawlResult:
    documents: list[CrawledDocument]
    pages_fetched: int
    blocked: bool = False
    block_reason: str | None = None

    def url_hashes(self) -> dict[str, str]:
        """{url: content_hash} — the input to a structural diff against a prior crawl."""
        return {d.url: d.content_hash for d in self.documents}
