"""Recount trace metrics from saved JSONL without rerunning models or graders.

Writes a new receipt, preserving the original pass/fail, timings and teardown
results. Usage: python3 evals/recount.py results/original.json results/recount.json
"""
import hashlib
import json
from pathlib import Path
import sys

from run import ROOT, parse, trace_metrics


def recount(source):
    raw = source.read_bytes()
    data = json.loads(raw)
    parser = parse
    if data.get("client") == "claude":
        from claude_client import parse as parser
    for row in data["rows"]:
        path = ROOT / "results/transcripts" / data["stamp"] / f"{row['task']}.{row['arm']}.{row['repeat']}.{row['run']}.jsonl"
        trace, _, usage, shell = parser(path.read_text())
        assert usage == row["usage"] and shell == row["shell_commands"], f"trace mismatch: {path.name}"
        row.update(trace_metrics(trace))
    data["recount"] = {"source": source.name, "source_sha256": hashlib.sha256(raw).hexdigest(),
                       "reason": "Reparse gateway execution status and distinguish client tools from MCP invocations; no regrading"}
    return data


if __name__ == "__main__":
    source, destination = map(Path, sys.argv[1:])
    data = recount(source)
    with destination.open("x") as output:
        output.write(json.dumps(data, indent=2) + "\n")
