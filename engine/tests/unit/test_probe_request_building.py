"""Request building must tolerate the LLM inferring an absolute URL as the endpoint path (seen
live against PokeAPI), instead of blindly concatenating it onto the base URL.
"""

from types import SimpleNamespace

from vic.probe.executor import ProbeExecutor
from vic.probe.models import ParamSet
from vic.probe.orchestrator import ProbeOrchestrator


def _orchestrator(base: str) -> ProbeOrchestrator:
    return ProbeOrchestrator(executor=ProbeExecutor(allowed_hosts={"any"}), base_url=base)


def _param_set() -> ParamSet:
    return ParamSet(label="happy", path_params={}, query={}, body=None)


def test_relative_path_is_joined_to_base():
    orch = _orchestrator("https://pokeapi.co")
    ep = SimpleNamespace(path="/api/v2/pokemon", method="GET")
    assert orch._build_request(ep, _param_set(), "UNKNOWN", None).url \
        == "https://pokeapi.co/api/v2/pokemon"


def test_absolute_path_is_used_verbatim():
    orch = _orchestrator("https://pokeapi.co")
    ep = SimpleNamespace(path="https://pokeapi.co/api/v2/pokemon", method="GET")
    assert orch._build_request(ep, _param_set(), "UNKNOWN", None).url \
        == "https://pokeapi.co/api/v2/pokemon"
