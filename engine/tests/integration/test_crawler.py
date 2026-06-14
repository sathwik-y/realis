"""Crawls a local fixture doc site with real Chromium, asserting domain scoping, provenance
storage, and code-sample extraction. Uses the shared `blobstore` (MinIO) fixture from conftest.
"""

import functools
import http.server
import socketserver
import threading
import uuid

import pytest

from vic.crawler import CrawlConfig, CrawlService, PlaywrightBrowser, RobotsPolicy


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):  # silence per-request logging
        pass


@pytest.fixture
def fixture_site(tmp_path):
    (tmp_path / "index.html").write_text(
        '<html><body><h1>API Docs</h1>'
        '<a href="page1.html">Endpoints</a> <a href="page2.html">Auth</a> '
        '<a href="https://external.example.com/x">External</a></body></html>',
        encoding="utf-8",
    )
    (tmp_path / "page1.html").write_text(
        '<html><body><h2>GET /users</h2>'
        '<pre>curl https://api.example.com/users -H "Authorization: Bearer x"</pre>'
        "</body></html>",
        encoding="utf-8",
    )
    (tmp_path / "page2.html").write_text(
        "<html><body><h2>Auth</h2><p>Use Bearer tokens.</p></body></html>",
        encoding="utf-8",
    )
    handler = functools.partial(_QuietHandler, directory=str(tmp_path))
    server = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()


async def test_crawl_fixture_site(fixture_site, blobstore):
    config = CrawlConfig(docs_url=f"{fixture_site}/index.html", rate_limit_rps=1000, max_depth=4)
    robots = RobotsPolicy(user_agent=config.user_agent, rate_limit_rps=config.rate_limit_rps)
    vendor_id, run_id = uuid.uuid4(), uuid.uuid4()

    async with PlaywrightBrowser(user_agent=config.user_agent) as browser:
        service = CrawlService(browser=browser, robots=robots, blobstore=blobstore)
        result = await service.crawl(vendor_id=vendor_id, run_id=run_id, config=config)

    urls = {d.url for d in result.documents}
    assert any(u.endswith("/index.html") for u in urls)
    assert any(u.endswith("/page1.html") for u in urls)
    assert any(u.endswith("/page2.html") for u in urls)
    # domain-scoped: the external link is never fetched
    assert not any("external.example.com" in u for u in urls)

    # provenance: HTML + screenshot stored for every doc
    for doc in result.documents:
        assert blobstore.exists(doc.s3_key_html)
        assert blobstore.exists(doc.s3_key_screenshot)

    # code sample extracted from page1
    page1 = next(d for d in result.documents if d.url.endswith("/page1.html"))
    assert any("curl" in sample for sample in page1.code_samples)
