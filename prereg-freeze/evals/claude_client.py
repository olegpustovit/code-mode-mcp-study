"""E7 client: isolated Claude settings, only the explicitly supplied eval MCPs.

MCP variable expansion: https://code.claude.com/docs/en/mcp
"""
import json
import os
from pathlib import Path
import subprocess

from mcp import url


def configuration(arm, pack="standard"):
    if pack == "thirdparty":
        from thirdparty import servers_for
        return {"mcpServers": {
            name: {"type": "http", "url": endpoint, "headers": {"Authorization": "Bearer ${" + variable + "}"}}
            for name, (endpoint, variable) in servers_for(arm).items()
        }}
    names = ["codemode"] if arm == "codemode" else [pack] if pack in ("nudge", "moneybag") else ["artifacts", "moneybag", "nudge"]
    return {"mcpServers": {name: {"type": "http", "url": url(name),
             "headers": {"Authorization": "Bearer ${" + ("CODEMODE_EVAL_TOKEN" if name == "codemode" else "EVAL_" + name.upper() + "_TOKEN") + "}"}}
             for name in names}}


def invoke(prompt, arm, model, env, cwd, pack="standard", *, receipt=None, timeout=600, study=False, timing=None, launch_check=None, before_spawn=None):
    root = Path(cwd)
    home = root / "claude-home"
    home.mkdir(mode=0o700)
    source = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude")) / ".credentials.json"
    if not source.is_file():
        raise RuntimeError("E7 requires an existing Claude CLI login; no credentials are created by the harness")
    (home / ".credentials.json").symlink_to(source.resolve())
    config = root / "mcp.json"
    config.touch(mode=0o600)
    content = configuration(arm, pack)
    config.write_text(json.dumps(content))
    allowed = ["ToolSearch", *[f"mcp__{name}__*" for name in content["mcpServers"]]]
    command = ["claude", "-p", "--output-format", "stream-json", "--verbose",
               "--no-session-persistence", "--restricted", "--setting-sources", "",
               "--settings", '{"disableAllHooks":true}', "--disable-slash-commands",
               "--tools", "ToolSearch", "--permission-mode", "dontAsk", "--allowedTools", ",".join(allowed),
               "--strict-mcp-config", "--mcp-config", str(config)]
    if study:
        command += ["--effort", "medium", "--max-turns", "30"]
    if model:
        command += ["--model", model]
    child_env = dict(env, CLAUDE_CONFIG_DIR=str(home), ENABLE_CLAUDEAI_MCP_SERVERS="false")
    child_env.pop("CLAUDECODE", None)
    if receipt is not None:
        from live_usage import run
        return run([*command, "--", prompt], cwd=cwd, env=child_env, receipt=receipt, client="claude", timeout=timeout, study=study, timing=timing, launch_check=launch_check, before_spawn=before_spawn)
    return subprocess.run([*command, "--", prompt], cwd=cwd, env=child_env, stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, timeout=timeout)


def parse(jsonl):
    trace, calls, answer, usage, shell = [], {}, "", {}, 0
    for line in jsonl.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "assistant":
            for block in event.get("message", {}).get("content", []):
                if block.get("type") == "text":
                    answer = block.get("text", "")
                if block.get("type") != "tool_use":
                    continue
                name = block["name"]
                parts = name.split("__", 2)
                server, tool = (parts[1], parts[2]) if len(parts) == 3 and parts[0] == "mcp" else ("claude" if name == "ToolSearch" else "builtin", name)
                row = {"server": server, "tool": tool, "arguments": block.get("input", {}), "error": True, "result_bytes": 0}
                calls[block["id"]] = row
                trace.append(row)
                shell += name in ("Bash", "PowerShell")
        elif event.get("type") == "user":
            content = event.get("message", {}).get("content", [])
            if not isinstance(content, list):
                continue
            for block in content:
                if block.get("type") != "tool_result" or block.get("tool_use_id") not in calls:
                    continue
                row = calls[block["tool_use_id"]]
                value = block.get("content", "")
                row["result_bytes"] = len(json.dumps(value).encode())
                row["error"] = bool(block.get("is_error"))
                if row["server"] == "codemode" and row["tool"] == "execute":
                    for part in value if isinstance(value, list) else [{"text": value}]:
                        try:
                            body = json.loads(part.get("text", ""))
                        except (ValueError, TypeError):
                            continue
                        if isinstance(body, dict) and body.get("status") in ("failed", "timed_out", "expired"):
                            row["error"] = True
        elif event.get("type") == "result":
            answer = event.get("result", answer)
            raw = event.get("usage") or {}
            cached, written = raw.get("cache_read_input_tokens", 0), raw.get("cache_creation_input_tokens", 0)
            usage = {"input_tokens": raw.get("input_tokens", 0) + cached + written, "cached_input_tokens": cached,
                     "cache_write_input_tokens": written, "output_tokens": raw.get("output_tokens", 0)}
            if "total_cost_usd" in event:
                usage["reported_cost_usd"] = event["total_cost_usd"]
    return trace, answer, usage, shell
