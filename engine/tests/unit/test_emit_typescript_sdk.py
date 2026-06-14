from vic.emit.spec_view import iter_operations
from vic.emit.typescript_sdk import emit_typescript_sdk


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
    out = emit_typescript_sdk(verified_spec())
    assert set(out) == {"package.json", "src/types.ts", "src/client.ts"}


def test_types_has_interface_per_operation():
    out = emit_typescript_sdk(verified_spec())
    types_ts = out["src/types.ts"]
    assert "export interface GetUsersUidResponse {" in types_ts
    assert "id: string;" in types_ts
    assert "active: boolean;" in types_ts


def test_client_class_and_method_per_operation():
    spec = verified_spec()
    out = emit_typescript_sdk(spec)
    client = out["src/client.ts"]
    assert "export class Client" in client
    assert "async getUsersUid(uid: string, limit: number): Promise<GetUsersUidResponse>" in client
    assert client.count("\n  async ") == len(iter_operations(spec))


def test_gotcha_and_status_in_jsdoc():
    out = emit_typescript_sdk(verified_spec())
    client = out["src/client.ts"]
    assert "Verified status: VERIFIED (confidence 0.91)." in client
    assert "GOTCHA: `id`: SCHEMA_DRIFT_TYPE" in client


def test_package_json_name():
    out = emit_typescript_sdk(verified_spec(), package="my-sdk")
    assert '"name": "my-sdk"' in out["package.json"]
