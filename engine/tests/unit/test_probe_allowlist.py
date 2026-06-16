"""The probe host allowlist: a vendor's declared host permits that host and its sibling subdomains
(docs agify.io → api.agify.io), www is ignored, and unrelated hosts are blocked."""

import pytest

from vic.core.errors import AllowlistViolation
from vic.probe.executor import ProbeExecutor
from vic.probe.models import ProbeRequest


def test_allows_exact_and_subdomain_hosts():
    ex = ProbeExecutor(allowed_hosts={"agify.io"})
    assert ex._host_allowed("agify.io")
    assert ex._host_allowed("api.agify.io")  # the real-world case that was failing


def test_allows_parent_when_declared_is_a_subdomain():
    ex = ProbeExecutor(allowed_hosts={"api.agify.io"})
    assert ex._host_allowed("agify.io")


def test_ignores_www_prefix_on_either_side():
    assert ProbeExecutor(allowed_hosts={"www.agify.io"})._host_allowed("api.agify.io")
    assert ProbeExecutor(allowed_hosts={"agify.io"})._host_allowed("www.agify.io")


def test_blocks_unrelated_and_lookalike_hosts():
    ex = ProbeExecutor(allowed_hosts={"agify.io"})
    assert not ex._host_allowed("evil.com")
    assert not ex._host_allowed("notagify.io")  # suffix without a dot boundary must not match
    assert not ProbeExecutor(allowed_hosts=set())._host_allowed("agify.io")


async def test_execute_rejects_off_allowlist_host():
    ex = ProbeExecutor(allowed_hosts={"agify.io"})
    with pytest.raises(AllowlistViolation):
        await ex.execute(ProbeRequest(method="GET", url="https://evil.com/x"))
