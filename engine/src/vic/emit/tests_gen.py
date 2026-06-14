"""Generate pytest contract tests + a GitHub Action (the CI tripwire). The generated tests assert
the live response still matches the verified schema; the workflow runs them on a schedule, so the
*consumer's* CI goes red the moment the vendor drifts.
"""

from __future__ import annotations

from .spec_view import OperationView, iter_operations

_ISINSTANCE = {
    "string": "str", "integer": "int", "number": "(int, float)",
    "boolean": "bool", "array": "list", "object": "dict",
}

_CI_WORKFLOW = """\
name: Veritas Contract
on:
  schedule:
    - cron: "0 6 * * *"
  workflow_dispatch:
jobs:
  contract:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install httpx pytest
      - run: pytest tests/test_contract.py -v
        env:
          VENDOR_BASE_URL: ${{ secrets.VENDOR_BASE_URL }}
          VENDOR_TOKEN: ${{ secrets.VENDOR_TOKEN }}
"""


def _assertions(field: str, schema: dict) -> list[str]:
    t = schema.get("type")
    if isinstance(t, list):
        non_null = [x for x in t if x != "null"]
        check = _ISINSTANCE.get(non_null[0] if non_null else "object", "object")
        return [
            f'    assert "{field}" in item',
            f'    assert item["{field}"] is None or isinstance(item["{field}"], {check})',
        ]
    check = _ISINSTANCE.get(t)
    if not check:
        return [f'    assert "{field}" in item']
    return [f'    assert "{field}" in item', f'    assert isinstance(item["{field}"], {check})']


def _test(op: OperationView) -> list[str]:
    lines = [
        f"def test_{op.op_id}_contract():",
        f'    resp = httpx.request("{op.method}", BASE_URL + "{op.path}", headers=_headers())',
        "    assert resp.status_code == 200",
        "    body = resp.json()",
        "    item = body[0] if isinstance(body, list) else body",
    ]
    for field, schema in op.response_props.items():
        lines += _assertions(field, schema)
    lines.append("")
    return lines


def emit_tests(spec: dict) -> dict:
    ops = iter_operations(spec)
    base_url = (spec.get("servers") or [{}])[0].get("url", "")
    lines = [
        "import os",
        "",
        "import httpx",
        "",
        f"BASE_URL = os.environ.get('VENDOR_BASE_URL', {base_url!r})",
        "TOKEN = os.environ.get('VENDOR_TOKEN')",
        "",
        "",
        "def _headers():",
        "    return {'Authorization': f'Bearer {TOKEN}'} if TOKEN else {}",
        "",
        "",
    ]
    testable = [op for op in ops if op.method == "GET" and not op.path_params and op.response_props]
    for op in testable:
        lines += _test(op)
    return {
        "tests/test_contract.py": "\n".join(lines),
        ".github/workflows/veritas-contract.yml": _CI_WORKFLOW,
    }
