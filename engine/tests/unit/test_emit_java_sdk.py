from vic.emit.java_sdk import emit_java_sdk
from vic.emit.spec_view import iter_operations


def verified_spec():
    return {
        "openapi": "3.1.0",
        "servers": [{"url": "https://api.example.com"}],
        "paths": {
            "/users/{uid}": {
                "get": {
                    "summary": "Get a user",
                    "parameters": [
                        {"name": "uid", "in": "path", "required": True,
                         "schema": {"type": "string"}},
                        {"name": "limit", "in": "query", "required": True,
                         "schema": {"type": "integer"}},
                    ],
                    "responses": {"200": {"content": {"application/json": {"schema": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"},
                            "active": {"type": "boolean"},
                        },
                    }}}}},
                    "x-veritas": {
                        "status": "VERIFIED",
                        "confidence": 0.91,
                        "findings": [
                            {"outcome": "SCHEMA_DRIFT_TYPE", "field": "id", "severity": "MAJOR"},
                        ],
                    },
                },
            },
        },
    }


def test_expected_files_present():
    out = emit_java_sdk(verified_spec())
    assert set(out) == {"com/vic/sdk/Client.java", "com/vic/sdk/package-info.java"}


def test_client_structure_and_method_per_operation():
    spec = verified_spec()
    out = emit_java_sdk(spec)
    java = out["com/vic/sdk/Client.java"]
    assert "package com.vic.sdk;" in java
    assert "public class Client" in java
    assert "import java.net.http.HttpClient;" in java
    assert "public String getUsersUid(String uid, String limit) throws Exception {" in java
    assert java.count("    public String ") == len(iter_operations(spec))


def test_javadoc_gotcha_and_status():
    out = emit_java_sdk(verified_spec())
    java = out["com/vic/sdk/Client.java"]
    assert "<p>Verified status: VERIFIED (confidence 0.91)." in java
    assert "<p>GOTCHA: `id`: SCHEMA_DRIFT_TYPE" in java


def test_custom_package_path():
    out = emit_java_sdk(verified_spec(), package="com.acme.api")
    assert "com/acme/api/Client.java" in out
    assert "package com.acme.api;" in out["com/acme/api/Client.java"]
