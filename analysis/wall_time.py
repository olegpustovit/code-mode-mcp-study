# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy==2.2.6", "scipy==1.15.3"]
# ///
"""Produce the supplementary wall-time decomposition from derived per-run timing fields."""
import csv
import argparse
from collections import Counter, defaultdict
from io import StringIO
import json
from pathlib import Path
from statistics import median

import numpy as np
from scipy.stats import rankdata

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent / "receipts"
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--out", type=Path, default=HERE / "out")
OUT = parser.parse_args().out
TABLES = defaultdict(list)

def statistics(a, b):
    if not a:
        return [0, 0, None, None, None, None, None, None]
    diff = np.round(np.array(a) - b, 12)
    nonzero = diff[diff != 0]
    ranks = np.rint(2 * rankdata(abs(nonzero))).astype(int)
    total = int(sum(ranks))
    positive = int(sum(ranks[nonzero > 0]))
    w2 = min(positive, total - positive)
    counts = Counter({0: 1})
    for rank in ranks:
        counts.update({score + int(rank): count for score, count in list(counts.items())})
    p = sum(count for score, count in counts.items() if min(score, total - score) <= w2) / 2**len(ranks)
    logs = np.array([np.log(x / y) for x, y in zip(a, b) if x > 0 and y > 0])
    if not len(logs):
        return [len(a), 0, w2 / 2, p, median(diff), None, None, None]
    draws = np.random.default_rng(20261124).integers(len(logs), size=(10_000, len(logs)))
    low, high = np.exp(np.quantile(logs[draws].mean(axis=1), [.025, .975]))
    return [len(a), len(logs), w2 / 2, p, median(diff), np.exp(logs.mean()), low, high]

def cohort(study, trial, control):
    arms = {}
    for name, receipt, arm in (trial, control):
        data = json.loads((RESULTS / receipt).read_text())
        arms[name] = data, [row for row in data["rows"] if row["arm"] == arm]
    shared = set.intersection(*(set(row["task"] for row in rows) for _, rows in arms.values()))
    assert len(shared) == 38
    summaries = {}
    for name, (data, rows) in arms.items():
        raw = defaultdict(lambda: defaultdict(list))
        for row in rows:
            if row["task"] not in shared:
                continue
            metrics = {"Harness wall (s)": row["wall_s"], "MCP calls": row["mcp_calls"],
                       "Client tool calls": row["client_tool_calls"], **row["trace_timing"]}
            if study == "Codex":
                metrics["Model requests (accounting rows)"] = len(row["request_input_usage"])
            for metric, count in metrics.items():
                raw[metric][row["task"]].append(count)
        summaries[name] = {}
        for metric, tasks in raw.items():
            assert len(tasks) == 38 and all(len(repeats) == 3 for repeats in tasks.values())
            medians = {task: median(repeats) for task, repeats in tasks.items()}
            summaries[name][metric] = medians
            TABLES["wall-summary"].append([study, name, metric, len(medians), median(medians.values())])
            for task, value in sorted(medians.items()):
                TABLES["wall-task-medians"].append([study, name, task, metric, value])
    a, b = (summaries[x[0]] for x in (trial, control))
    for metric in a:
        TABLES["wall-paired"].append([study, metric] + statistics(
            [a[metric][t] for t in sorted(shared)], [b[metric][t] for t in sorted(shared)]))
    return summaries

claude = cohort("Claude", ("Gateway", "agent-efficiency-claude-final.json", "codemode"),
                ("Direct MCP", "agent-efficiency-claude-final.json", "direct"))
cohort("Codex", ("v7", "v7-standard.json", "codemode"),
       ("W2 host", "next-w2-codex-standard.json", "host"))

HEADERS = {
    "wall-summary": ["Client", "Arm", "Metric", "Tasks", "Median of task medians"],
    "wall-task-medians": ["Client", "Arm", "Task", "Metric", "Median over three receipts"],
    "wall-paired": ["Client", "Metric", "Paired n", "Ratio n", "W", "Exact p",
                    "Median paired difference", "Geometric ratio", "95% CI low", "95% CI high"],
}

def emit(name, headers, rows):
    def field(value):
        if value is None:
            return ""
        return f"{value:.9g}" if isinstance(value, (float, np.floating)) else str(value)
    formatted = [[field(value) for value in row] for row in rows]
    stream = StringIO()
    csv.writer(stream).writerows([headers, *formatted])
    markdown = "\n".join("| " + " | ".join(row) + " |" for row in
                         [headers, ["---"] * len(headers), *formatted]) + "\n"
    for ext, data in [("csv", stream.getvalue()), ("md", markdown)]:
        path = OUT / f"{name}.{ext}"
        if path.exists():
            assert path.read_bytes() == data.encode()
        else:
            with path.open("xb") as file:
                file.write(data.encode())
    return markdown

tables = {name: emit(name, HEADERS[name], rows) for name, rows in TABLES.items()}
proxy = "CLI post-request residual plus MCP intervals (s)"
_, _, n, _, w, p, diff, ratio, low, high = next(
    row for row in TABLES["wall-paired"] if row[:2] == ["Claude", proxy])
report = f"""## H. Wall-time decomposition

All comparisons use the same 38 shared tasks and three receipt rows per arm and task as A and B. The package preserves the derived timing fields with the task, arm and repeat in each receipt. Rows tagged as warm-ups are outside the receipts. Claude tool intervals join timestamped `tool_use` and `tool_result` events on tool-use ID and merge overlaps within each attempt. These are client-observed intervals that include any dispatch and receipt overhead between the events. The completion event supplies `duration_ms`, `duration_api_ms`, `time_to_request_ms` and `num_turns`. The process-launch timestamp, absolute first model-request timestamp, and MCP initialization and listing timestamps are **NOT FOUND**. ISO timestamps identify first and last assistant events, but neither can be aligned to process launch from the available data. The CLI-relative proxy subtracts the recorded request-offset field from CLI duration, subtracts the union of all tool intervals, then adds back the MCP interval union. The separate value that retains client tools is also tabulated. Pure model time is **NOT FOUND**. The residual can include other client overhead, and API duration is presented as a separate CLI-reported field. For Codex v7 and W2 host, start, item, turn and completion events lack wall timestamps. Process-to-first-request, MCP time and residual model time are **NOT FOUND** for both arms. The receipt's request-accounting list and outer turn lifecycle supply counts only.

{tables["wall-summary"]}
For the Claude CLI-relative proxy, medians were {median(claude["Gateway"][proxy].values()):.4f} s gateway and {median(claude["Direct MCP"][proxy].values()):.4f} s direct. The paired gateway/direct ratio was **{ratio:.3f}** (95% task-bootstrap CI {low:.3f}–{high:.3f}, n={n}, W={w:g}, exact two-sided p={p:.4f}, median paired difference {diff:+.3f} s). The exact process-start-excluded ratio is **NOT FOUND**. [All paired tests](wall-paired.md) · [Per-task medians](wall-task-medians.md)

**Interpretation.** Claude gateway wall time was 11.25 s versus 35.15 s direct, but the harness wall minus recorded CLI duration was 1.153 s versus 26.479 s. The larger direct interval is outside the CLI duration counter and has no measured breakdown by startup, MCP connection/listing or shutdown. Both arms had task medians of three MCP calls, five assistant turns and one ToolSearch, and MCP call intervals occupied less than 0.3 s at the median in each arm. For direct art-budget the harness median was 32.0 s, while the CLI duration median was {claude["Direct MCP"]["CLI duration (s)"]["art-budget"]:.3f} s. The evidence supports an end-to-end wall-time difference for these runs. Its size should not be attributed to faster model execution, faster MCP calls, or the number of connected servers. The historical Codex comparison retained an end-to-end v7/host ratio of 0.704 (95% CI 0.653–0.758) and lacks a timing decomposition.

To reproduce the complete package in a clean output directory, run `uv run analysis/analyze.py --out DIR` and then `uv run analysis/wall_time.py --out DIR` with the analysis dependencies cached.
"""
path = OUT / "RESULTS.md"
base = path.read_text()
if "\n## H. Wall-time decomposition\n" in base:
    assert base.endswith(report)
else:
    with path.open("a") as file:
        file.write("\n" + report)
