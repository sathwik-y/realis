import ast

from _emit_fixtures import VERIFIED_SPEC

from vic.emit.mcp_server import emit_mcp_server


def test_mcp_server_parses_and_embeds_gotchas():
    files = emit_mcp_server(VERIFIED_SPEC, server_name="acme-mcp")
    server = files["server.py"]
    ast.parse(server)
    assert "@mcp.tool()" in server
    assert "def get_users(" in server
    assert "def get_users_uid(uid: str" in server
    # the finding rides in the tool description, so the consuming agent sees the gotcha
    assert "GOTCHA: `id`: SCHEMA_DRIFT_TYPE" in server
    assert "requirements.txt" in files
