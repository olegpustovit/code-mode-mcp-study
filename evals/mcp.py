"""Minimal MCP-over-HTTP client (stdlib only) used for seeding, grading and probes."""
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from contextvars import ContextVar

CODEMODE = os.environ.get("CODEMODE_EVAL_ENDPOINT", "https://codemode.microapps.space").rstrip("/")
TOKENS = Path(os.environ.get("EVAL_TOKEN_DIR", Path.home() / ".config/codemode"))
APPS = ("artifacts", "moneybag", "nudge")
gateway_override = ContextVar("gateway_override", default=None)


def token(name: str) -> str:
    """codemode -> eval-token; app names -> eval-sources/<app>. Files are 0600 and never logged."""
    if name == "codemode" and (gateway := gateway_override.get()):
        return gateway[1]
    path = Path(os.environ.get("CODEMODE_EVAL_TOKEN_FILE", TOKENS / "eval-token")) if name == "codemode" else TOKENS / f"eval-sources/{name}"
    return path.read_text().strip()


def url(name: str) -> str:
    if name == "codemode" and (gateway := gateway_override.get()):
        return gateway[0]
    if name == "codemode":
        return f"{CODEMODE}/mcp"
    return os.environ.get(f"EVAL_{name.upper()}_ENDPOINT", f"https://{name}.microapps.space/mcp")


class McpError(Exception):
    pass


def rpc(name: str, method: str, params: dict | None = None, *, bearer: str | None = None,
        endpoint: str | None = None, version: str = "2025-11-25", timeout: float = 90, retry_429: bool = True):
    """One stateless JSON-RPC call. Returns (http_status, headers, parsed_body_or_None)."""
    params = dict(params or {})
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
               "MCP-Protocol-Version": version, "User-Agent": "codemode-evals/0.1"}
    if version >= "2026-07-28":  # stateless era: routing headers plus per-request _meta instead of initialize
        headers["Mcp-Method"] = method
        if method == "tools/call":
            headers["Mcp-Name"] = params["name"]
        params["_meta"] = {"io.modelcontextprotocol/protocolVersion": version,
                           "io.modelcontextprotocol/clientCapabilities": {},
                           "io.modelcontextprotocol/clientInfo": {"name": "codemode-evals", "version": "0"}}
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    bearer = token(name) if bearer is None else bearer
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
    req = urllib.request.Request(endpoint or url(name), body, headers, method="POST")
    for attempt in range(6):  # honour 429 Retry-After (codemode: 60 requests/min/token)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                status, hdrs, raw = r.status, dict(r.headers), r.read().decode()
        except urllib.error.HTTPError as e:
            status, hdrs, raw = e.code, dict(e.headers), e.read().decode(errors="replace")
        if status != 429 or not retry_429 or attempt == 5:
            break
        time.sleep(min(30, float(hdrs.get("Retry-After") or hdrs.get("retry-after") or 5)))
    for line in raw.splitlines():  # SSE: last data line wins
        if line.startswith("data:"):
            raw = line[5:]
    try:
        return status, hdrs, json.loads(raw) if raw.strip() else None
    except json.JSONDecodeError:
        return status, hdrs, {"raw": raw[:500]}


def call(name: str, tool: str, args: dict | None = None, **kw):
    """tools/call returning structuredContent, else parsed JSON text, else text. Raises McpError on isError."""
    status, _, body = rpc(name, "tools/call", {"name": tool, "arguments": args or {}}, **kw)
    if status != 200 or not body or "error" in body:
        raise McpError(f"{name}.{tool}: HTTP {status} {str(body)[:300]}")
    res = body["result"]
    text = "\n".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
    if res.get("isError"):
        raise McpError(f"{name}.{tool}: {text[:500]}")
    if res.get("structuredContent") is not None:
        return res["structuredContent"]
    try:
        return json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return text


def execute(code: str, **kw):
    """Run Python through codemode `execute` with the eval token; returns the raw result dict."""
    status, _, body = rpc("codemode", "tools/call", {"name": "execute", "arguments": {"code": code}}, **kw)
    if status != 200 or not body or "error" in body:
        raise McpError(f"execute: HTTP {status} {str(body)[:300]}")
    return body["result"]


if __name__ == "__main__":
    for app in ("codemode", *APPS):
        s, _, b = rpc(app, "tools/list")
        print(app, s, len((b or {}).get("result", {}).get("tools", [])), "tools")


def nudge_rest(method: str, path: str, body=None):
    """Nudge REST (for deletes the MCP lacks), as the eval service account."""
    req = urllib.request.Request(f"https://nudge.microapps.space/api/v1{path}", method=method,
                                 data=None if body is None else json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {token('nudge')}", "User-Agent": "codemode-evals/0.1", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status


def nudge_issues(team: str) -> list:
    out, cur = [], None
    while True:
        r = call("nudge", "list_issues", {"teamId": team, "limit": 100, **({"cursor": cur} if cur else {})})["data"]
        out += r["items"] or []
        cur = r.get("nextCursor")
        if not cur:
            return out
