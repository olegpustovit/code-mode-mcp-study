import json
from pathlib import Path
import tempfile
import unittest

from request_usage import codex_first_request, claude_first_request, fresh_after_first


class RequestUsageTests(unittest.TestCase):
    def test_codex_cumulative_notifications_do_not_double_count(self):
        first = dict(input_tokens=100, cached_input_tokens=70)
        second = dict(input_tokens=200, cached_input_tokens=150)
        total = dict(input_tokens=300, cached_input_tokens=220)
        events = [
            {"type": "event_msg", "payload": {"type": "token_count", "info": {
                "last_token_usage": last, "total_token_usage": cumulative}}}
            for last, cumulative in [(first, first), (first, first), (second, total)]
        ]
        with tempfile.TemporaryDirectory() as home:
            root = Path(home)
            (root / "sessions").mkdir()
            (root / "sessions/rollout-test.jsonl").write_text("\n".join(map(json.dumps, events)))
            requests = codex_first_request(root)
        self.assertEqual(len(requests), 2)
        self.assertEqual(fresh_after_first(total, requests), 50)
        self.assertIsNone(fresh_after_first(total, requests[:1]))

    def test_claude_duplicate_messages_and_cache_writes(self):
        a = dict(id="a", usage=dict(input_tokens=10, cache_read_input_tokens=40))
        b = dict(id="b", usage=dict(input_tokens=20, cache_creation_input_tokens=30))
        events = [dict(type="assistant", message=m) for m in (a, b, b)]
        requests = claude_first_request("\n".join(map(json.dumps, events)))
        self.assertEqual(fresh_after_first(dict(input_tokens=100, cached_input_tokens=40,
                                                cache_write_input_tokens=30), requests), 50)
