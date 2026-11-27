import json
import unittest

from run import parse, trace_metrics, mcp_flags, deferral_flags, experiment_jobs


class TraceTests(unittest.TestCase):
    def event(self, result, **changes):
        item = dict(type="mcp_tool_call", server="codemode", tool="execute", status="completed", result=result)
        item.update(changes)
        return json.dumps(dict(type="item.completed", item=item))

    def test_gateway_status_survives_dropped_error_flag(self):
        events = [self.event({"content": [{"text": json.dumps({"status": status})}]}) for status in ("completed", "failed", "timed_out")]
        trace, _, _, _ = parse("\n".join(events))
        self.assertEqual([t["error"] for t in trace], [False, True, True])
        self.assertEqual(trace_metrics(trace)["execute_errors"], 2)
        self.assertEqual(trace_metrics(trace)["pre_execute_calls"], 0)

    def test_payload_error_fields_are_data(self):
        result = {"content": [{"text": json.dumps({"status": "completed", "result": {"isError": True}})}]}
        self.assertFalse(parse(self.event(result))[0][0]["error"])
        self.assertTrue(parse(self.event({**result, "is_error": True}))[0][0]["error"])
        self.assertTrue(parse(self.event({}, error={"message": "failed"}))[0][0]["error"])

    def test_utf8_bytes_and_calls_before_execute(self):
        result = {"content": [{"text": "λ"}]}
        trace = parse(self.event(result, tool="search"))[0]
        metrics = trace_metrics(trace)
        self.assertEqual(metrics["search_result_bytes"], [len(json.dumps(result).encode())])
        self.assertEqual(metrics["pre_execute_calls"], 1)

    def test_final_answer_output_counts_only_the_last_execute_before_the_answer(self):
        message = lambda text: json.dumps(dict(type="item.completed", item=dict(type="agent_message", text=text)))
        def execute(output):
            return self.event({"structuredContent": {"status": "completed", "output": output}})

        for output, expected in [("λ" * 4096, False), ("λ" * 4096 + "x", True), ("", False), (None, None)]:
            events = [message("working"), execute("x" * 9000), execute(output),
                      self.event({}, tool="search"), message("answer"), execute("later")]
            trace, _, _, _ = parse("\n".join(events))
            metrics = trace_metrics(trace)
            self.assertEqual(metrics["final_execute_output_bytes"], len(output.encode()) if output is not None else None)
            self.assertIs(metrics["final_answer_after_large_output"], expected)
        self.assertIsNone(trace_metrics(parse(execute("x" * 9000))[0])["final_answer_after_large_output"])

    def test_client_discovery_is_separate_from_mcp_calls(self):
        trace = [dict(server="claude", tool="ToolSearch", error=False, result_bytes=10),
                 dict(server="codemode", tool="execute", error=False, result_bytes=20)]
        metrics = trace_metrics(trace)
        self.assertEqual((metrics["mcp_calls"], metrics["client_tool_calls"], metrics["total_tool_calls"]), (1, 1, 2))
        self.assertEqual(metrics["pre_execute_calls"], 1)
        self.assertFalse(trace_metrics(trace[:1])["found_mcp"])

    def test_deferral_settings_apply_to_each_configured_server(self):
        for mode, surface in [("on", "direct"), ("off", "deferred")]:
            for arm, count in [("codemode", 1), ("direct", 3)]:
                settings = [x for x in mcp_flags(arm, deferral=mode) if ".omit_tools_from=" in x]
                self.assertEqual(len(settings), count)
                self.assertTrue(all(x.endswith("=" + json.dumps([surface])) for x in settings))


if __name__ == "__main__":
    unittest.main()


class DeferralChecks(unittest.TestCase):
    def test_current_client_search_switch_and_exposure(self):
        self.assertEqual(deferral_flags("default"), [])
        for mode in ("on", "off"):
            flags = deferral_flags(mode)
            self.assertIn("features.code_mode=true", flags)
            self.assertIn("features.tool_suggest=true", flags)
            self.assertIn("features.code_mode_tool_search=" + ("true" if mode == "on" else "false"), flags)
            self.assertFalse(any('"code_mode"' in x for x in mcp_flags("codemode", deferral=mode)))


class ExperimentJobs(unittest.TestCase):
    def test_balanced_interleaving_and_default_coverage(self):
        tasks = [dict(id="a", arms=["codemode"]), dict(id="b", arms=["codemode", "direct"])]
        jobs = list(experiment_jobs(tasks, ["codemode"], 3, "compare"))
        self.assertEqual(len(jobs), 12)
        self.assertEqual([j[3] for j in jobs[:4]], ["on", "off", "off", "on"])
        for task in tasks:
            for repeat in range(3):
                self.assertEqual({j[3] for j in jobs if j[0] is task and j[2] == repeat}, {"on", "off"})
        self.assertEqual(len(list(experiment_jobs(tasks, ["codemode", "direct"], 3, "default"))), 9)


class QualifiedGatewayJobs(unittest.TestCase):
    def test_direct_arm_keeps_its_default_client_configuration(self):
        tasks = [dict(id="a", arms=["codemode", "direct"])]
        jobs = list(experiment_jobs(tasks, ["codemode", "direct"], 3, "default", "off"))
        self.assertEqual(len(jobs), 6)
        self.assertTrue(all(mode == ("off" if arm == "codemode" else "default") for _, arm, _, mode in jobs))


class MinimalGatewayChecks(unittest.TestCase):
    def test_suggestion_removal_preserves_code_mode_and_search_choice(self):
        flags = deferral_flags('off', 'off')
        self.assertIn('features.code_mode=true', flags)
        self.assertIn('features.code_mode_tool_search=false', flags)
        self.assertIn('features.tool_suggest=false', flags)
        self.assertNotIn('features.tool_suggest=true', flags)
