import json

import yaml
from _emit_fixtures import VERIFIED_SPEC

from vic.emit.openapi_out import emit_openapi


def test_openapi_yaml_and_json_valid():
    files = emit_openapi(VERIFIED_SPEC)
    assert yaml.safe_load(files["openapi.yaml"])["openapi"] == "3.1.0"
    assert json.loads(files["openapi.json"])["paths"]["/users"]
