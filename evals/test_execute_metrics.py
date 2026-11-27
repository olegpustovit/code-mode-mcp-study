import unittest

from execute_metrics import classify, metrics


class ExecuteMetricsTests(unittest.TestCase):
    def test_discovery_and_raw_probe(self):
        self.assertEqual(classify("print(await tools.search('list'))"), "discovery")
        self.assertEqual(classify("print(help(tools.app.list))"), "discovery")
        self.assertEqual(classify("print(await tools.app.list(q='seed'))"), "probe")

    def test_work_is_not_misclassified(self):
        for code in ("rows = await tools.app.list(); print(rows['items'])",
                     "print((await tools.app.list())['items'])",
                     "print(await tools.app.list(q=str(1)))",
                     "print(await tools.search('x')); await tools.app.list()",
                     "print('tools.search')", "invalid python!", None):
            self.assertEqual(classify(code), "work", code)

    def test_trace_counts_cover_every_execute(self):
        trace = [dict(server="codemode", tool="execute", arguments=args)
                 for args in ({"code": "print(await tools.search('x'))"},
                              '{"code":"print(await tools.app.list())"}',
                              {"scriptId": "saved"}, "bad json")]
        trace.append(dict(server="other", tool="execute"))
        self.assertEqual(metrics(trace), dict(discovery_executes=1, probe_executes=1, work_executes=2))
