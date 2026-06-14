"""Emit the final verified spec as YAML and JSON."""

from __future__ import annotations

import json

import yaml


def emit_openapi(spec: dict) -> dict:
    return {
        "openapi.yaml": yaml.safe_dump(spec, sort_keys=False, allow_unicode=True),
        "openapi.json": json.dumps(spec, indent=2),
    }
