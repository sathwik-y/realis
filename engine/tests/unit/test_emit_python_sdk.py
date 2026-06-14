import ast

from _emit_fixtures import VERIFIED_SPEC

from vic.emit.python_sdk import emit_python_sdk


def test_python_sdk_compiles_and_has_methods():
    files = emit_python_sdk(VERIFIED_SPEC, package="acme_sdk")
    client = files["acme_sdk/client.py"]
    compile(client, "<client>", "exec")  # valid, importable Python
    assert "class Client:" in client
    assert "def get_users(" in client
    assert "def get_users_uid(self, uid: str" in client
    assert "GOTCHA" in client  # the finding is embedded for humans
    ast.parse(files["acme_sdk/models.py"])
    ast.parse(files["acme_sdk/__init__.py"])
