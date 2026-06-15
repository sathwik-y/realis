"""The Gemini client must retry/rotate not just on rate limits but on transient server errors
(503 UNAVAILABLE / overloaded / 500), which are common on the free tier — otherwise a single
spike kills a whole run. Genuine client errors (bad request / bad key) must still fail fast.
"""

from vic.adapters.llm.gemini import _is_retryable


def test_rate_limit_errors_retry():
    assert _is_retryable("429 RESOURCE_EXHAUSTED: quota exceeded")
    assert _is_retryable("rate limit hit, retry in 5s")


def test_transient_server_errors_retry():
    assert _is_retryable("503 UNAVAILABLE. This model is currently experiencing high demand.")
    assert _is_retryable("ServerError: 500 INTERNAL")
    assert _is_retryable("The service is overloaded, please try again later")


def test_real_client_errors_do_not_retry():
    assert not _is_retryable("400 INVALID_ARGUMENT: schema is malformed")
    assert not _is_retryable("API key not valid. Please pass a valid API key.")
    assert not _is_retryable("404 NOT_FOUND: model gemini-x does not exist")
