"""Generate a FastMCP server that exposes each verified endpoint as a tool. The findings are
embedded in each tool's description ("GOTCHA: ..."), so the consuming agent is told where the
vendor's docs lie — the demo's payoff.
"""

from __future__ import annotations

from .codegen import py_type, san
from .spec_view import OperationView, iter_operations


def _tool_description(op: OperationView) -> str:
    parts = [op.summary or op.op_id, f"[Verified: {op.status}, confidence {op.confidence}]"]
    parts += [f"GOTCHA: {g}." for g in op.gotchas]
    return " ".join(parts).replace('"', "'")


def _tool(op: OperationView) -> list[str]:
    args = [f"{san(p)}: str" for p in op.path_params]
    args += [f"{san(q['name'])}: {py_type(q['type'])}" for q in op.query_params if q["required"]]
    args += [
        f"{san(q['name'])}: {py_type(q['type'])} | None = None"
        for q in op.query_params if not q["required"]
    ]
    path_expr = op.path
    for p in op.path_params:
        path_expr = path_expr.replace("{" + p + "}", "{" + san(p) + "}")

    lines = ["@mcp.tool()", f"def {op.op_id}({', '.join(args)}) -> dict:",
             f'    """{_tool_description(op)}"""']
    if op.query_params:
        items = ", ".join(f'"{q["name"]}": {san(q["name"])}' for q in op.query_params)
        lines.append(f"    params = {{{items}}}")
        lines.append(f'    return _request("{op.method}", f"{path_expr}", params=params)')
    else:
        lines.append(f'    return _request("{op.method}", f"{path_expr}")')
    lines.append("")
    return lines


def emit_mcp_server(spec: dict, server_name: str = "vic-mcp") -> dict:
    ops = iter_operations(spec)
    base_url = (spec.get("servers") or [{}])[0].get("url", "")
    lines = [
        "from __future__ import annotations",
        "",
        "import httpx",
        "from fastmcp import FastMCP",
        "",
        f'mcp = FastMCP("{server_name}")',
        f"_BASE_URL = {base_url!r}",
        "",
        "",
        "def _request(method, path, params=None, json=None):",
        "    with httpx.Client(base_url=_BASE_URL, timeout=30.0) as client:",
        "        resp = client.request(method, path, params=params, json=json)",
        "        resp.raise_for_status()",
        "        return resp.json()",
        "",
        "",
    ]
    for op in ops:
        lines += _tool(op)
    lines += ['if __name__ == "__main__":', "    mcp.run()", ""]
    return {
        "server.py": "\n".join(lines),
        "requirements.txt": "fastmcp>=2.0\nhttpx>=0.27\n",
        "README.md": f"# {server_name}\n\nGenerated MCP server. Tool descriptions embed verified "
                     "findings so the agent knows where the docs are wrong.\n",
    }
