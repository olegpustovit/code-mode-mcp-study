import json
import unittest
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

from claude_client import configuration, parse, invoke


class ClaudeTests(unittest.TestCase):
    def test_prompt_is_not_consumed_by_variadic_mcp_config(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "credentials"
            source.mkdir()
            (source / ".credentials.json").write_text("{}")
            with patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(source)}), patch("claude_client.subprocess.run") as call:
                invoke("test prompt", "codemode", "", {}, directory)
                self.assertEqual(call.call_args.args[0][-2:], ["--", "test prompt"])
                self.assertEqual(call.call_args.kwargs["env"]["ENABLE_CLAUDEAI_MCP_SERVERS"], "false")

    def test_config_contains_only_selected_servers_and_variable_references(self):
        self.assertEqual(set(configuration("codemode")["mcpServers"]), {"codemode"})
        self.assertEqual(set(configuration("direct")["mcpServers"]), {"artifacts", "moneybag", "nudge"})
        self.assertIn("${CODEMODE_EVAL_TOKEN}", json.dumps(configuration("codemode")))

    def test_results_correlate_by_id_and_keep_gateway_errors(self):
        events = [
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "a", "name": "mcp__codemode__execute", "input": {"code": "raise ValueError()"}}]}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "a", "content": [{"type": "text", "text": '{"status":"failed"}'}]}]}},
            {"type": "result", "result": "done", "usage": {"input_tokens": 10, "cache_read_input_tokens": 20, "cache_creation_input_tokens": 30, "output_tokens": 5}, "total_cost_usd": .01},
        ]
        trace, answer, usage, shell = parse("\n".join(map(json.dumps, events)))
        self.assertEqual((trace[0]["server"], trace[0]["tool"], trace[0]["error"]), ("codemode", "execute", True))
        self.assertEqual((answer, usage["input_tokens"], usage["cached_input_tokens"], shell), ("done", 60, 20, 0))
        self.assertEqual(usage["reported_cost_usd"], .01)

    def test_unexpected_builtins_are_not_trusted_as_mcp(self):
        event = {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "b", "name": "Bash", "input": {"command": "ignored"}}]}}
        trace, _, _, shell = parse(json.dumps(event))
        self.assertEqual(trace[0]["server"], "builtin")
        self.assertTrue(trace[0]["error"])
        self.assertEqual(shell, 1)


if __name__ == "__main__":
    unittest.main()
