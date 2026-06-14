"""Generate a Java SDK from the verified spec. Each method's Javadoc carries the verification
status and the findings ("GOTCHA: ...") so a human reading the SDK sees where the vendor's docs
were wrong. Bodies are returned as raw JSON strings.
"""

from __future__ import annotations

import json
import re

from .spec_view import OperationView, iter_operations


def _san(name: str) -> str:
    out = re.sub(r"\W", "_", name)
    return f"_{out}" if out and out[0].isdigit() else (out or "arg")


def _method_name(op_id: str) -> str:
    parts = op_id.split("_")
    return parts[0] + "".join(p.capitalize() for p in parts[1:])


def _path_expr(path: str, path_params: list[str]) -> str:
    expr = path
    for p in path_params:
        expr = expr.replace("{" + p + "}", '" + ' + _san(p) + ' + "')
    return '"' + expr + '"'


def _method(op: OperationView) -> list[str]:
    names = [*op.path_params, *[q["name"] for q in op.query_params]]
    args = ", ".join(f"String {_san(n)}" for n in names)
    lines = ["    /**", f"     * {op.summary or op.op_id}.", "     *",
             f"     * <p>Verified status: {op.status} (confidence {op.confidence})."]
    lines += [f"     * <p>GOTCHA: {g}" for g in op.gotchas]
    lines.append("     */")
    lines.append(f"    public String {_method_name(op.op_id)}({args}) throws Exception {{")
    path_expr = _path_expr(op.path, op.path_params)
    if op.query_params:
        parts = []
        sep = "?"
        for q in op.query_params:
            qn = q["name"]
            parts.append(f'"{sep}{qn}=" + {_san(qn)}')
            sep = "&"
        path_expr = path_expr + " + " + " + ".join(parts)
    lines.append(f"        String path = {path_expr};")
    lines.append(f'        return this.request("{op.method}", path);')
    lines.extend(["    }", ""])
    return lines


def _client_java(ops: list[OperationView], package: str, base_url: str) -> str:
    header = [
        f"package {package};",
        "",
        "import java.net.URI;",
        "import java.net.http.HttpClient;",
        "import java.net.http.HttpRequest;",
        "import java.net.http.HttpResponse;",
        "",
        "public class Client {",
        "    private final String baseUrl;",
        "    private final String token;",
        "    private final HttpClient http = HttpClient.newHttpClient();",
        "",
        "    public Client(String baseUrl, String token) {",
        "        this.baseUrl = baseUrl;",
        "        this.token = token;",
        "    }",
        "",
        "    public Client() {",
        f"        this({json.dumps(base_url)}, null);",
        "    }",
        "",
        "    private String request(String method, String path) throws Exception {",
        "        HttpRequest.Builder builder = HttpRequest.newBuilder()",
        "            .uri(URI.create(this.baseUrl + path))",
        "            .method(method, HttpRequest.BodyPublishers.noBody());",
        "        if (this.token != null) {",
        '            builder.header("Authorization", "Bearer " + this.token);',
        "        }",
        "        HttpResponse<String> resp = this.http.send(",
        "            builder.build(), HttpResponse.BodyHandlers.ofString());",
        "        return resp.body();",
        "    }",
        "",
    ]
    for op in ops:
        header += _method(op)
    header.append("}")
    return "\n".join(header).rstrip() + "\n"


def _package_info_java(package: str) -> str:
    return (
        "/**\n"
        " * Generated SDK — verified against the live API by Veritas.\n"
        " */\n"
        f"package {package};\n"
    )


def emit_java_sdk(spec: dict, package: str = "com.vic.sdk") -> dict:
    ops = iter_operations(spec)
    base_url = (spec.get("servers") or [{}])[0].get("url", "")
    pkg_dir = package.replace(".", "/")
    return {
        f"{pkg_dir}/Client.java": _client_java(ops, package, base_url),
        f"{pkg_dir}/package-info.java": _package_info_java(package),
    }
