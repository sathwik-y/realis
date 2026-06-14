import uuid

from vic.crawler.models import CrawledDocument
from vic.inference.detection import detect


def _doc(text="", code=None):
    return CrawledDocument(uuid.uuid4(), "http://docs", "h", "k", "s", 1, text, [], code or [])


def test_base_url_and_bearer_auth():
    d = _doc(
        text="Use a Bearer token in the Authorization header.",
        code=[
            "curl https://api.example.com/v1/users -H 'Authorization: Bearer x'",
            "curl https://api.example.com/v1/orders",
        ],
    )
    result = detect([d])
    assert result.base_url == "https://api.example.com"
    assert result.auth_type == "BEARER"


def test_api_key_and_rate_limit():
    d = _doc(text="Rate limit: 100 requests per minute. Pass the X-API-Key header.")
    result = detect([d])
    assert result.auth_type == "API_KEY"
    assert any("100 requests per minute" in r for r in result.rate_limits)


def test_sandbox_url_detected():
    d = _doc(
        code=[
            "curl https://sandbox.example.com/v1/ping",
            "curl https://api.example.com/v1/ping",
            "curl https://api.example.com/v1/x",
        ]
    )
    result = detect([d])
    assert result.sandbox_url is not None and "sandbox" in result.sandbox_url
    assert result.base_url == "https://api.example.com"  # most common host wins
