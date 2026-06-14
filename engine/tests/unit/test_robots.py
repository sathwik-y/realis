import httpx
import respx

from vic.crawler.robots import RobotsPolicy


@respx.mock
async def test_disallow_is_respected():
    respx.get("https://docs.example.com/robots.txt").mock(
        return_value=httpx.Response(200, text="User-agent: *\nDisallow: /private\n")
    )
    policy = RobotsPolicy(user_agent="VeritasBot", rate_limit_rps=1000)
    await policy.load_host("https://docs.example.com/")
    assert policy.allowed("https://docs.example.com/public")
    assert not policy.allowed("https://docs.example.com/private/secret")


@respx.mock
async def test_missing_robots_allows_all():
    respx.get("https://docs.example.com/robots.txt").mock(return_value=httpx.Response(404))
    policy = RobotsPolicy(user_agent="VeritasBot", rate_limit_rps=1000)
    await policy.load_host("https://docs.example.com/")
    assert policy.allowed("https://docs.example.com/anything")


async def test_unknown_host_allowed_by_default():
    policy = RobotsPolicy(user_agent="VeritasBot", rate_limit_rps=1000)
    assert policy.allowed("https://never-loaded.example.com/x")
