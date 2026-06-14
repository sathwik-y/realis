"""Headless Chromium wrapper (Playwright). Renders JS-heavy doc sites and extracts the bits the
inference phase needs: full HTML, visible text, a screenshot (provenance), links, code samples.
"""

from __future__ import annotations

from playwright.async_api import async_playwright

from .models import RenderedPage

_LINKS_JS = "els => els.map(e => e.href)"
_CODE_JS = "els => els.map(e => e.innerText)"


class PlaywrightBrowser:
    def __init__(
        self, *, user_agent: str, headless: bool = True, nav_timeout_ms: int = 30000
    ) -> None:
        self._ua = user_agent
        self._headless = headless
        self._timeout = nav_timeout_ms
        self._pw = None
        self._browser = None
        self._context = None

    async def __aenter__(self) -> PlaywrightBrowser:
        self._pw = await async_playwright().start()
        self._browser = await self._pw.chromium.launch(headless=self._headless)
        self._context = await self._browser.new_context(user_agent=self._ua)
        return self

    async def __aexit__(self, *exc) -> None:
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._pw:
            await self._pw.stop()

    async def add_cookies(self, cookies: list[dict]) -> None:
        await self._context.add_cookies(cookies)

    async def render(self, url: str) -> RenderedPage:
        page = await self._context.new_page()
        try:
            resp = await page.goto(url, wait_until="networkidle", timeout=self._timeout)
            status = resp.status if resp else 0
            html = await page.content()
            try:
                text = await page.inner_text("body")
            except Exception:
                text = ""
            screenshot = await page.screenshot(full_page=True)
            links = await page.eval_on_selector_all("a[href]", _LINKS_JS)
            code = await page.eval_on_selector_all("pre, code", _CODE_JS)
            return RenderedPage(
                url=url,
                status=status,
                html=html,
                text=text,
                screenshot_png=screenshot,
                links=links,
                code_samples=[c for c in code if c and c.strip()],
            )
        finally:
            await page.close()
