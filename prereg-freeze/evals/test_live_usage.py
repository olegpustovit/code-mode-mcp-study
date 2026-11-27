import json
from pathlib import Path
import sys
import tempfile
import unittest

from live_usage import partial_total, run


class LiveUsageTests(unittest.TestCase):
    def test_timeout_keeps_only_the_completed_request(self):
        usage = {"input_tokens": 12, "output_tokens": 3}
        for client in ("claude", "codex"):
            with self.subTest(client=client), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                if client == "claude":
                    event = {"type": "assistant", "message": {"id": "a", "usage": usage}}
                    write = f"print({json.dumps(event)!r}, flush=True)"
                else:
                    event = {"type": "event_msg", "payload": {"type": "token_count", "info": {
                        "last_token_usage": usage, "total_token_usage": usage}}}
                    rollout = root / "sessions/rollout-test.jsonl"
                    rollout.parent.mkdir()
                    write = f"Path({str(rollout)!r}).write_text({(json.dumps(event) + chr(10))!r})"
                receipt = root / "usage.jsonl"
                child = (
                    "from pathlib import Path\nimport time\n"
                    f"{write}\n{write}\n"
                    f"receipt = Path({str(receipt)!r})\n"
                    "while len(receipt.read_text().splitlines()) < 2:\n    time.sleep(0.01)\n"
                    "Path('observed-live').touch()\ntime.sleep(60)\n"
                )
                _, _, rc, complete, requests = run(
                    [sys.executable, "-c", child], cwd=root, env={"CODEX_HOME": directory},
                    receipt=receipt, client=client, timeout=0.6)
                self.assertTrue((root / "observed-live").exists())
                self.assertEqual(rc, "timeout")
                self.assertFalse(complete)
                self.assertEqual(requests, [usage])
                self.assertEqual(partial_total(requests, client)["output_tokens"], 3)
                entries = [json.loads(line) for line in receipt.read_text().splitlines()]
                self.assertEqual(len(entries), 3)
                self.assertEqual(entries[-1], {"usage_complete": False, "exit": "timeout"})

    def test_claude_success_records_final_usage_separately(self):
        usage = {"input_tokens": 12, "output_tokens": 3}
        events = [
            {"type": "assistant", "message": {"id": "a", "usage": usage}},
            {"type": "result", "is_error": False, "usage": usage},
        ]
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / "usage.jsonl"
            stream = "\n".join(map(json.dumps, events))
            _, _, rc, complete, requests = run(
                [sys.executable, "-c", f"print({stream!r})"], cwd=directory, env={},
                receipt=receipt, client="claude", timeout=5)
            entries = [json.loads(line) for line in receipt.read_text().splitlines()]
        self.assertEqual(rc, 0)
        self.assertTrue(complete)
        self.assertEqual(requests, [usage])
        self.assertEqual(entries[-2], {"type": "result", "usage": usage})
        self.assertEqual(entries[-1], {"usage_complete": True, "exit": 0})


    def test_claude_turn_limit_keeps_final_billed_usage(self):
        usage = {"input_tokens": 12, "output_tokens": 3}
        result = {"type": "result", "subtype": "error_max_turns", "is_error": True,
                  "num_turns": 31, "usage": usage}
        events = [{"type": "assistant", "message": {"id": "a", "usage": usage}}, result]
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / "usage.jsonl"
            stream = "\n".join(map(json.dumps, events))
            _, _, rc, complete, requests = run(
                [sys.executable, "-c", f"print({stream!r}); raise SystemExit(1)"], cwd=directory, env={},
                receipt=receipt, client="claude", timeout=5, study=True)
            rows = [json.loads(line) for line in receipt.read_text().splitlines()]
        self.assertEqual((rc, complete, requests), ("request_limit", True, [usage]))
        self.assertEqual(rows[-2]["num_turns"], 31)
