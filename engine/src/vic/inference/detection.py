"""Detect base URL, sandbox URL, auth flow, and rate limits from crawled content (heuristics)."""

from __future__ import annotations

import re
from collections import Counter

from ..crawler.models import CrawledDocument
from .models import DetectionResult

_URL_RE = re.compile(r"https?://[a-zA-Z0-9.\-]+(?::\d+)?")
_RATE_RE = re.compile(r"\d+\s+requests?\s+per\s+(?:second|minute|hour)", re.IGNORECASE)
_SANDBOX_RE = re.compile(r"sandbox|/test|test\.|dev\.", re.IGNORECASE)


def detect(documents: list[CrawledDocument]) -> DetectionResult:
    hosts: Counter[str] = Counter()
    blob_parts: list[str] = []
    for doc in documents:
        blob_parts.append(doc.text)
        for sample in doc.code_samples:
            blob_parts.append(sample)
            for url in _URL_RE.findall(sample):
                hosts[url] += 1
    blob = "\n".join(blob_parts)

    base_url = hosts.most_common(1)[0][0] if hosts else None
    sandbox_url = next((h for h in hosts if _SANDBOX_RE.search(h)), None)

    auth = "UNKNOWN"
    if re.search(r"\boauth\s*2?\b", blob, re.IGNORECASE):
        auth = "OAUTH2"
    elif re.search(r"bearer\s", blob, re.IGNORECASE):
        auth = "BEARER"
    elif re.search(r"x-api-key|api[_-]?key", blob, re.IGNORECASE):
        auth = "API_KEY"
    elif re.search(r"\bbasic\s+auth", blob, re.IGNORECASE):
        auth = "BASIC"

    rate_limits = list(dict.fromkeys(_RATE_RE.findall(blob)))
    return DetectionResult(
        base_url=base_url, sandbox_url=sandbox_url, auth_type=auth, rate_limits=rate_limits
    )
