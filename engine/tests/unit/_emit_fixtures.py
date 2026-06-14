"""Shared verified-spec fixture for emitter tests."""

VERIFIED_SPEC = {
    "openapi": "3.1.0",
    "info": {"title": "Acme", "version": "1.0"},
    "servers": [{"url": "https://api.acme.test"}],
    "paths": {
        "/users": {
            "get": {
                "summary": "List users",
                "responses": {"200": {"content": {"application/json": {"schema": {
                    "type": "object",
                    "properties": {"id": {"type": "string"}, "email": {"type": "string"}},
                }}}}},
                "x-veritas": {
                    "status": "VERIFIED", "confidence": 0.93,
                    "findings": [
                        {"outcome": "SCHEMA_DRIFT_TYPE", "field": "id", "severity": "MAJOR"}
                    ],
                },
            }
        },
        "/users/{uid}": {
            "get": {
                "summary": "Get user",
                "parameters": [
                    {"name": "uid", "in": "path", "required": True, "schema": {"type": "string"}}
                ],
                "responses": {"200": {"content": {"application/json": {"schema": {
                    "type": "object", "properties": {"id": {"type": "string"}},
                }}}}},
                "x-veritas": {"status": "VERIFIED", "confidence": 0.9, "findings": []},
            }
        },
    },
}
