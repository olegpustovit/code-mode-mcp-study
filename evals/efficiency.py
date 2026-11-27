"""Check the agent-efficiency L4 targets without retries or missing-data defaults.

Usage: python3 evals/efficiency.py results/candidate.json
Heavy-pack cost comparison and experiment coverage are separate acceptance checks.
"""
import json
import statistics
import sys

from summarize import execute_summary


def measure(data):
    rows = data["rows"]
    code = [r for r in rows if r["arm"] == "codemode"]
    if not code:
        raise ValueError("no codemode runs")
    # Old receipts lack these measurements and cannot qualify a new release.
    searches = [size for r in code for size in r["search_result_bytes"]]
    executes = sum(r["execute_calls"] for r in code)
    if not executes:
        raise ValueError("no execute calls")
    for r in code:
        usage = r["usage"]
        if not 0 <= usage["cached_input_tokens"] <= usage["input_tokens"]:
            raise ValueError("invalid input-token accounting")
    med = lambda fn: statistics.median(fn(r) for r in code)
    values = {
        "mcp_calls": med(lambda r: r["mcp_calls"]),
        "pre_execute_calls": med(lambda r: r["pre_execute_calls"]),
        "execute_error_rate": sum(r["execute_errors"] for r in code) / executes,
        "input_tokens": med(lambda r: r["usage"]["input_tokens"]),
        "uncached_input_tokens": med(lambda r: r["usage"]["input_tokens"] - r["usage"]["cached_input_tokens"]),
        "wall_s": med(lambda r: r["wall_s"]),
        "search_median_bytes": statistics.median(searches) if searches else 0,
        "search_max_bytes": max(searches, default=0),
    }
    limits = dict(mcp_calls=3, pre_execute_calls=1, execute_error_rate=.03,
                  input_tokens=80_000, uncached_input_tokens=15_000, wall_s=18,
                  search_median_bytes=3_000, search_max_bytes=12_000)
    problems = [f"{k}: {v} exceeds {limits[k]}" for k, v in values.items() if v > limits[k]]
    for r in rows:
        if not r["pass"] or r["exit"] != 0 or r["contaminated"] or r["teardown_error"] or r["shell_commands"]:
            problems.append(f"unclean or failed run: {r['task']} {r['arm']} r{r['repeat']}")
        if r["http_429"]:
            problems.append(f"HTTP 429: {r['task']} {r['arm']} r{r['repeat']}")
    return {"pass": not problems, "runs": len(rows), "metrics": values, "problems": problems}


def measure_next(data):
    from tasks import TASKS

    rows = [row for row in data["rows"] if row["arm"] == "codemode"]
    expected = {(task["id"], repeat) for task in TASKS for repeat in range(3)}
    actual = [(row["task"], row["repeat"]) for row in rows]
    if len(actual) != len(expected) or set(actual) != expected:
        raise ValueError("next-iteration qualification requires all 40 tasks, three repeats each")
    report = execute_summary(rows)
    if not report["execute_calls"] or report["fresh_after_first_coverage"] != len(rows):
        raise ValueError("missing execute or reconciled per-request usage evidence")
    report.update(
        mcp_calls=statistics.median(row["mcp_calls"] for row in rows),
        wall_s=statistics.median(row["wall_s"] for row in rows),
        input_tokens=statistics.median(row["usage"]["input_tokens"] for row in rows),
        uncached_input_tokens=statistics.median(
            row["usage"]["input_tokens"] - row["usage"]["cached_input_tokens"] for row in rows),
        execute_error_rate=report["execute_errors"] / report["execute_calls"],
    )
    if all("final_answer_after_large_output" in row for row in rows):
        report["final_answers_after_large_output"] = sum(row["final_answer_after_large_output"] is True for row in rows)
        report["final_execute_output_coverage"] = sum(row["final_execute_output_bytes"] is not None for row in rows)
    limits = dict(mcp_calls=2, discovery_rate=.10, probe_rate=.05, wall_s=13,
                  input_tokens=40_000, execute_error_rate=.05)
    failures = [dict(task=row["task"], repeat=row["repeat"], detail=row["detail"])
                for row in rows if (not row["pass"] or row["exit"] != 0
                   or row["contaminated"] or row["teardown_error"] or row["shell_commands"]
                   or row["http_429"])]
    return {"correctness_pass": not failures, "failures": failures, "runs": len(rows),
            "metrics": report,
            "targets": {key: dict(target=value, actual=report[key], passed=report[key] <= value)
                        for key, value in limits.items()}}


def _self_check():
    row = dict(arm="codemode", task="probe", repeat=0, execute_calls=1, execute_errors=0,
               mcp_calls=2, pre_execute_calls=1, search_result_bytes=[2500], wall_s=18,
               usage=dict(input_tokens=80_000, cached_input_tokens=65_000),
               **{"pass": True, "exit": 0, "contaminated": [], "teardown_error": None,
                  "shell_commands": 0, "http_429": 0})
    assert measure({"rows": [row]})["pass"]
    for field, value in [("execute_errors", 1), ("pre_execute_calls", 2),
                         ("search_result_bytes", [12_001]), ("http_429", 1),
                         ("pass", False), ("exit", 1), ("teardown_error", "failed")]:
        assert not measure({"rows": [{**row, field: value}]})["pass"], field
    for rows in [[], [{k: v for k, v in row.items() if k != "execute_errors"}]]:
        try:
            measure({"rows": rows})
        except (ValueError, KeyError):
            pass
        else:
            raise AssertionError("missing evidence must fail")


if __name__ == "__main__":
    _self_check()
    if sys.argv[1:] == ["--self-check"]:
        print("efficiency self-check passes")
    elif sys.argv[1:2] == ["--next"]:
        result = measure_next(json.loads(open(sys.argv[2]).read()))
        print(json.dumps(result, indent=2, allow_nan=False))
        sys.exit(0 if result["correctness_pass"] else 1)
    else:
        result = measure(json.loads(open(sys.argv[1]).read()))
        print(json.dumps(result, indent=2))
        sys.exit(0 if result["pass"] else 1)
