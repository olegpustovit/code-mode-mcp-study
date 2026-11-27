"""E2/E3 prompt ablations, applied only by the disposable candidate proxy."""
import json


def surface(body, manifest, playbook, inline="on"):
    result = body.get("result") or {}
    if "instructions" in result:
        lines = result["instructions"].splitlines()
        if manifest == "description":
            assert lines[0].startswith("Connected sources ("), "manifest format changed"
            lines = lines[1:]
        if playbook == "off":
            lines = [line[line.index("This /mcp resource"):] if line.startswith("Discover with await tools.search") else line for line in lines]
        elif inline == "off":
            lines = ["Discover with the MCP search tool; use print(help(tool)), asyncio.gather and .all(), and return only the answer. Catch ToolError and PermissionError. " + line[line.index("This /mcp resource"):] if line.startswith("Discover with await tools.search") else line for line in lines]
        result["instructions"] = "\n".join(lines)
    for tool in result.get("tools", []):
        if inline == "off" and tool["name"] == "search" and "await tools.search" in tool["description"]:
            _, separator, tail = tool["description"].partition("This search")
            assert separator, "search guidance format changed"
            tool["description"] = separator + tail
        if tool["name"] != "execute":
            continue
        lines = tool["description"].splitlines()
        if manifest == "instructions":
            assert lines[-1].startswith("Connected sources ("), "manifest format changed"
            lines.pop()
        if playbook == "off":
            assert lines[0].startswith("Use one execute per step;"), "playbook format changed"
            lines = ["Run Python code or a saved scriptId with args."] + [line for line in lines if line.startswith(("Limits:", "Connected sources ("))]
        elif inline == "off":
            lines = ["Discover with the MCP search tool; print(help(tool)) for full signatures." if line.startswith("Discover with await tools.search") else line for line in lines]
        tool["description"] = "\n".join(lines)
    return body


def request(body, inline):
    params = body.get("params") or {}
    args = params.get("arguments") or {}
    if inline == "off" and body.get("method") == "tools/call" and params.get("name") == "execute" and isinstance(args.get("code"), str):
        # shortcut: this prelude consumes 20 source bytes; use a compiled variant for source-boundary experiments.
        args["code"] = "tools.search = None\n" + args["code"]
    return body


def response(raw, content_type, manifest, playbook, inline="on"):
    if manifest == "both" and playbook == "on" and inline == "on":
        return raw
    if "text/event-stream" in content_type:
        return b"\n".join(b"data: " + json.dumps(surface(json.loads(line[5:]), manifest, playbook, inline)).encode() if line.startswith(b"data:") else line for line in raw.split(b"\n"))
    return json.dumps(surface(json.loads(raw), manifest, playbook, inline)).encode()


def _self_check():
    manifest = "Connected sources (1 tools): nudge (1: list_issues)"
    contract = "Use one execute per step; provide Python code or a saved scriptId with args.\nDiscover with await tools.search(query)\nUse asyncio.gather\nUse memo.get/set\nCatch ToolError\nLimits: 100 calls\n" + manifest
    fixture = {"result": {"instructions": manifest + "\nDiscover with await tools.search(query). This /mcp resource is scoped.",
                          "tools": [{"name": "execute", "description": contract}, {"name": "search", "description": "unchanged"}]}}
    raw = json.dumps(fixture).encode()
    for placement in ("instructions", "description", "both"):
        for playbook in ("on", "off"):
            result = json.loads(response(raw, "application/json", placement, playbook))["result"]
            description = result["tools"][0]["description"]
            assert (manifest in description) == (placement != "instructions")
            assert (manifest in result["instructions"]) == (placement != "description")
            assert ("gather" in description) == (playbook == "on")
            assert "Limits: 100 calls" in description and "This /mcp resource" in result["instructions"]
            assert result["tools"][1] == fixture["result"]["tools"][1]
    assert response(raw, "application/json", "both", "on") is raw
    event = b"event: message\ndata: " + raw + b"\n\n"
    transformed = response(event, "text/event-stream", "instructions", "off")
    assert transformed.startswith(b"event: message\ndata: ") and transformed.endswith(b"\n\n")
    no_inline = json.loads(response(raw, "application/json", "both", "on", "off"))
    assert "await tools.search" not in json.dumps(no_inline)
    assert "MCP search tool" in no_inline["result"]["instructions"]
    code = {"method": "tools/call", "params": {"name": "execute", "arguments": {"code": "return 1"}}}
    assert request(code, "off")["params"]["arguments"]["code"] == "tools.search = None\nreturn 1"
    script = {"method": "tools/call", "params": {"name": "execute", "arguments": {"scriptId": "id", "args": {"x": 1}}}}
    assert request(script, "off")["params"]["arguments"] == {"scriptId": "id", "args": {"x": 1}}
    search = {"result": {"tools": [{"name": "search", "description": "Prefer await tools.search('x'). This search browses tools."}]}}
    assert surface(search, "both", "on", "off")["result"]["tools"][0]["description"] == "This search browses tools."


if __name__ == "__main__":
    _self_check()
    print("surface ablation self-check passes")
