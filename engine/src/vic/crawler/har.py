"""HAR fallback. When a docs site blocks the crawler (WAF/login wall), the user can export a HAR
from their browser; we extract the HTML responses from it as documents instead.
"""

from __future__ import annotations

import json
from pathlib import Path


def load_har_pages(har_path: str | Path) -> list[tuple[str, str]]:
    """Return [(url, html), ...] for every HTML response in a HAR file."""
    data = json.loads(Path(har_path).read_text(encoding="utf-8"))
    pages: list[tuple[str, str]] = []
    for entry in data.get("log", {}).get("entries", []):
        response = entry.get("response", {})
        content = response.get("content", {})
        mime = content.get("mimeType", "")
        text = content.get("text")
        if text and "html" in mime.lower():
            url = entry.get("request", {}).get("url", "")
            pages.append((url, text))
    return pages
