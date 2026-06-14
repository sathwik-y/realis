import ast

from _emit_fixtures import VERIFIED_SPEC

from vic.emit.tests_gen import emit_tests


def test_contract_tests_and_ci_tripwire():
    files = emit_tests(VERIFIED_SPEC)
    contract = files["tests/test_contract.py"]
    ast.parse(contract)
    assert "def test_get_users_contract" in contract
    assert 'isinstance(item["id"], str)' in contract  # asserts the verified (corrected) type
    # path-param GET is skipped (CI can't resolve ids without state)
    assert "get_users_uid" not in contract

    workflow = files[".github/workflows/veritas-contract.yml"]
    assert "schedule" in workflow
    assert "pytest tests/test_contract.py" in workflow
