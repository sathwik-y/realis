"""Generate a typed Python SDK from the verified spec. Each method's docstring carries the
verification status and the findings ("GOTCHA: ...") so a human reading the SDK sees where the
vendor's docs were wrong.
"""

from __future__ import annotations

from .codegen import classname as _classname
from .codegen import py_type as _py_type
from .codegen import san as _san
from .spec_view import OperationView, iter_operations


def _models_py(ops: list[OperationView]) -> str:
    lines = ["from typing import TypedDict", "", ""]
    for op in ops:
        fields = {k: v for k, v in op.response_props.items() if k.isidentifier()}
        if not fields:
            continue
        lines.append(f"class {_classname(op.op_id)}(TypedDict, total=False):")
        for field, schema in fields.items():
            lines.append(f"    {field}: {_py_type(schema.get('type', 'object'))}")
        lines.extend(["", ""])
    return "\n".join(lines).rstrip() + "\n"


def _method(op: OperationView) -> list[str]:
    args = ["self"]
    args += [f"{_san(p)}: str" for p in op.path_params]
    args += [f"{_san(q['name'])}: {_py_type(q['type'])}" for q in op.query_params if q["required"]]
    args += [
        f"{_san(q['name'])}: {_py_type(q['type'])} | None = None"
        for q in op.query_params if not q["required"]
    ]
    path_expr = op.path
    for p in op.path_params:
        path_expr = path_expr.replace("{" + p + "}", "{" + _san(p) + "}")

    lines = [f"    def {op.op_id}({', '.join(args)}):"]
    doc = [f'        """{op.summary or op.op_id}.', "",
           f"        Verified status: {op.status} (confidence {op.confidence})."]
    doc += [f"        GOTCHA: {g}" for g in op.gotchas]
    doc.append('        """')
    lines += doc
    if op.query_params:
        items = ", ".join(f'"{q["name"]}": {_san(q["name"])}' for q in op.query_params)
        lines.append(f"        params = {{{items}}}")
        lines.append(f'        return self._request("{op.method}", f"{path_expr}", params=params)')
    else:
        lines.append(f'        return self._request("{op.method}", f"{path_expr}")')
    lines.append("")
    return lines


def _client_py(ops: list[OperationView], base_url: str) -> str:
    header = [
        "from __future__ import annotations",
        "",
        "import httpx",
        "",
        "",
        "class Client:",
        '    """Generated client — verified against the live API by Veritas."""',
        "",
        f"    def __init__(self, base_url: str = {base_url!r}, *, token: str | None = None,",
        "                 timeout: float = 30.0) -> None:",
        "        self._client = httpx.Client(base_url=base_url, timeout=timeout)",
        "        self._token = token",
        "",
        "    def _headers(self) -> dict:",
        '        return {"Authorization": f"Bearer {self._token}"} if self._token else {}',
        "",
        "    def _request(self, method, path, *, params=None, json=None):",
        "        resp = self._client.request(method, path, params=params, json=json,",
        "                                    headers=self._headers())",
        "        resp.raise_for_status()",
        "        return resp.json()",
        "",
    ]
    for op in ops:
        header += _method(op)
    return "\n".join(header).rstrip() + "\n"


def emit_python_sdk(spec: dict, package: str = "vic_sdk") -> dict:
    ops = iter_operations(spec)
    base_url = (spec.get("servers") or [{}])[0].get("url", "")
    return {
        f"{package}/__init__.py": "from .client import Client\n\n__all__ = [\"Client\"]\n",
        f"{package}/models.py": _models_py(ops),
        f"{package}/client.py": _client_py(ops, base_url),
    }
