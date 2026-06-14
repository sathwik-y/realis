"""Domain-scoped, depth-limited BFS crawl. Each fetched page is rendered, its HTML + screenshot
stored to the blob store (provenance), and returned as a CrawledDocument. The orchestrator
persists the documents; inference re-parses the stored HTML.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import uuid
from collections import deque
from urllib.parse import urldefrag, urlparse

from ..adapters.blobstore.base import BlobStore
from ..core.errors import CrawlBlocked
from .browser import PlaywrightBrowser
from .models import CrawlConfig, CrawledDocument, CrawlResult
from .robots import RobotsPolicy

_log = logging.getLogger("vic.crawler")
_BLOCK_STATUSES = {401, 403, 429}
_BLOCK_THRESHOLD = 3


class CrawlService:
    def __init__(
        self, *, browser: PlaywrightBrowser, robots: RobotsPolicy, blobstore: BlobStore
    ) -> None:
        self._browser = browser
        self._robots = robots
        self._blob = blobstore

    async def crawl(self, *, vendor_id, run_id, config: CrawlConfig) -> CrawlResult:
        seeds = [config.docs_url, *config.extra_sources]
        allowed_hosts = {urlparse(u).netloc for u in seeds}
        for url in seeds:
            await self._robots.load_host(url)
        if config.session_cookies:
            await self._browser.add_cookies(config.session_cookies)

        queue: deque[tuple[str, int]] = deque((u, 0) for u in seeds)
        visited: set[str] = set()
        seen_hashes: set[str] = set()
        documents: list[CrawledDocument] = []
        fetched = 0
        block_hits = 0

        while queue and len(documents) < config.max_pages:
            url, depth = queue.popleft()
            url = urldefrag(url).url
            if url in visited:
                continue
            visited.add(url)
            if urlparse(url).netloc not in allowed_hosts or not self._robots.allowed(url):
                continue

            await self._robots.throttle()
            try:
                page = await self._browser.render(url)
            except Exception as e:  # noqa: BLE001 — one bad page shouldn't kill the crawl
                _log.warning("render failed for %s: %s", url, e)
                continue
            fetched += 1

            if page.status in _BLOCK_STATUSES:
                block_hits += 1
                if block_hits >= _BLOCK_THRESHOLD:
                    raise CrawlBlocked(f"blocked at {url} (HTTP {page.status})")
                continue

            content_hash = hashlib.sha256(page.html.encode("utf-8", "ignore")).hexdigest()
            if content_hash in seen_hashes:  # identical page under another URL
                continue
            seen_hashes.add(content_hash)

            doc_id = uuid.uuid4()
            html_key = f"documents/{vendor_id}/{run_id}/{doc_id}.html"
            shot_key = f"documents/{vendor_id}/{run_id}/{doc_id}.png"
            html_bytes = page.html.encode("utf-8")
            await asyncio.to_thread(self._blob.put, html_key, html_bytes, "text/html")
            await asyncio.to_thread(self._blob.put, shot_key, page.screenshot_png, "image/png")

            documents.append(
                CrawledDocument(
                    document_id=doc_id,
                    url=url,
                    content_hash=content_hash,
                    s3_key_html=html_key,
                    s3_key_screenshot=shot_key,
                    crawl_pass=min(depth + 1, 3),
                    text=page.text,
                    links=page.links,
                    code_samples=page.code_samples,
                )
            )

            if depth < config.max_depth:
                for link in page.links:
                    link = urldefrag(link).url
                    if link not in visited and urlparse(link).netloc in allowed_hosts:
                        queue.append((link, depth + 1))

        return CrawlResult(documents=documents, pages_fetched=fetched)
