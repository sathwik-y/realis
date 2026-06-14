"""Generate a typed TypeScript SDK from the verified spec. Each method's JSDoc carries the
verification status and the findings ("GOTCHA: ...") so a human reading the SDK sees where the
vendor's docs were wrong.
"""

from __future__ import annotations

import json
import re

from .spec_view import OperationView, iter_operations

_TS_TYPES = {
    "string": "string", "integer": "number", "number": "number",
    "boolean": "boolean", "array": "unknown[]", "object": "Record<string, unknown>",
}


def _san(name: str) -> str:
    out = re.sub(r"\W", "_", name)
    return f"_{out}" if out and out[0].isdigit() else (out or "arg")


def _ts_type(t) -> str:
    if isinstance(t, list):
        non_null = [x for x in t if x != "null"]
        base = _TS_TYPES.get(non_null[0], "unknown") if non_null else "unknown"
        return f"{base} | null" if "null" in t else base
    return _TS_TYPES.get(t, "unknown")


def _iface(op_id: str) -> str:
    return "".join(p.capitalize() for p in op_id.split("_")) + "Response"


def _method_name(op_id: str) -> str:
    parts = op_id.split("_")
    return parts[0] + "".join(p.capitalize() for p in parts[1:])


def _types_ts(ops: list[OperationView]) -> str:
    lines: list[str] = []
    for op in ops:
        fields = {k: v for k, v in op.response_props.items() if k.isidentifier()}
        lines.append(f"export interface {_iface(op.op_id)} {{")
        if fields:
            for field, schema in fields.items():
                lines.append(f"  {field}: {_ts_type(schema.get('type', 'object'))};")
        else:
            lines.append("  [key: string]: unknown;")
        lines.extend(["}", ""])
    return "\n".join(lines).rstrip() + "\n"


def _method(op: OperationView) -> list[str]:
    args = [f"{_san(p)}: string" for p in op.path_params]
    args += [f"{_san(q['name'])}: {_ts_type(q['type'])}" for q in op.query_params if q["required"]]
    args += [
        f"{_san(q['name'])}?: {_ts_type(q['type'])}"
        for q in op.query_params if not q["required"]
    ]
    path_expr = op.path
    for p in op.path_params:
        path_expr = path_expr.replace("{" + p + "}", "${" + _san(p) + "}")

    rtype = _iface(op.op_id)
    lines = ["  /**", f"   * {op.summary or op.op_id}.", "   *",
             f"   * Verified status: {op.status} (confidence {op.confidence})."]
    lines += [f"   * GOTCHA: {g}" for g in op.gotchas]
    lines.append("   */")
    lines.append(f"  async {_method_name(op.op_id)}({', '.join(args)}): Promise<{rtype}> {{")
    if op.query_params:
        items = ", ".join(_san(q["name"]) for q in op.query_params)
        lines.append(f"    const params = {{ {items} }};")
        lines.append(f'    return this.request("{op.method}", `{path_expr}`, params) as '
                     f"Promise<{rtype}>;")
    else:
        lines.append(f'    return this.request("{op.method}", `{path_expr}`) as '
                     f"Promise<{rtype}>;")
    lines.extend(["  }", ""])
    return lines


def _client_ts(ops: list[OperationView], base_url: str) -> str:
    seen: list[str] = []
    for op in ops:
        name = _iface(op.op_id)
        if name not in seen:
            seen.append(name)
    header: list[str] = []
    if seen:
        header.append("import type {")
        header += [f"  {name}," for name in seen]
        header += ['} from "./types";', ""]
    header += [
        "export class Client {",
        "  private baseUrl: string;",
        "  private token?: string;",
        "",
        f"  constructor(baseUrl: string = {json.dumps(base_url)}, token?: string) {{",
        "    this.baseUrl = baseUrl;",
        "    this.token = token;",
        "  }",
        "",
        "  private async request(",
        "    method: string,",
        "    path: string,",
        "    params?: Record<string, unknown>,",
        "  ): Promise<unknown> {",
        "    const url = new URL(path, this.baseUrl);",
        "    if (params) {",
        "      for (const [key, value] of Object.entries(params)) {",
        "        if (value !== undefined) url.searchParams.set(key, String(value));",
        "      }",
        "    }",
        "    const headers: Record<string, string> = {};",
        "    if (this.token) headers.Authorization = `Bearer ${this.token}`;",
        "    const resp = await fetch(url.toString(), { method, headers });",
        "    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);",
        "    return resp.json();",
        "  }",
        "",
    ]
    for op in ops:
        header += _method(op)
    return "\n".join(header).rstrip() + "\n"


def _package_json(package: str) -> str:
    data = {
        "name": package,
        "version": "0.1.0",
        "type": "module",
        "main": "src/client.ts",
        "types": "src/types.ts",
    }
    return json.dumps(data, indent=2) + "\n"


def emit_typescript_sdk(spec: dict, package: str = "vic-sdk") -> dict:
    ops = iter_operations(spec)
    base_url = (spec.get("servers") or [{}])[0].get("url", "")
    return {
        "package.json": _package_json(package),
        "src/types.ts": _types_ts(ops),
        "src/client.ts": _client_ts(ops, base_url),
    }
