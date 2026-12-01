# /// script
# requires-python = ">=3.11"
# ///
"""Summarize previously selected Stage 2 receipts without grading or dispatch."""
import csv
from collections import Counter, defaultdict
from decimal import Decimal
import json
from pathlib import Path
from statistics import median

OUTPUT = Path(__file__).resolve().parent
REPO = OUTPUT.parents[1]
RUNS = REPO / "results/stage2-measured-hints"

CLIENT_NAMES = {
    "claude-opus-5.5": "Claude Opus 5.5",
    "claude-sonnet-5.5": "Claude Sonnet 5.5",
    "codex-gpt-6.1-sol": "Codex GPT-6.1-Sol",
}
ARM_NAMES = {"codemode": "Gateway", "direct": "Direct", "raw": "Direct", "host": "Built-in"}
CAUSES = ("request_limit", "turn_limit", "wrong_or_missing_result")


def read_receipts():
    manifest = json.loads((RUNS / "design.json").read_text())["manifest"]
    assignments = {
        (block["slot"], arm): tuple(block[key] for key in ("cell", "pack", "task", "wave"))
        for block in manifest["blocks"] for arm in block["arms"]
    }
    with (RUNS / "receipts.jsonl").open() as stream:
        receipts = [json.loads(line) for line in stream]
    seen = set()
    for row in receipts:
        key = row["slot"], row["arm"]
        if key in seen or assignments.get(key) != tuple(row[k] for k in ("cell", "pack", "task", "wave")):
            raise ValueError(f"duplicate or unscheduled receipt: {key}")
        seen.add(key)
    selected = [row for row in receipts if row["selected"]]
    if (len(assignments), len(receipts), len(selected)) != (990, 989, 987):
        raise ValueError("unexpected planned, terminal or selected receipt counts")
    return selected


def event_count(row):
    # The export replaces the original event identifiers with local integers.
    codex = row["cell"].startswith("codex")
    kind, identifier = ("token_count", "total") if codex else ("assistant", "id")
    return len({event[identifier] for event in row["journal"] if event["type"] == kind})


def failure_cause(row, count):
    if row["pass"]:
        return ""
    codex = row["cell"].startswith("codex")
    # Terminal reason is private. These signatures reproduce the recorded
    # cap classifications for this export, not a general exit-reason parser.
    if codex and not row["usage_complete"] and count >= 30:
        return "request_limit"
    if not codex and row["usage_complete"] and count >= 30:
        return "turn_limit"
    return "wrong_or_missing_result"


def money(value):
    return f"{value:.6f}"


def ratio(a, b):
    return f"{Decimal(str(a)) / Decimal(str(b)):.3f}" if a is not None and b else ""


def save(name, records):
    with (OUTPUT / f"{name}.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def main():
    selected = read_receipts()
    cells, failures, mechanism_runs = defaultdict(list), [], []
    selected_cohorts = Counter()
    for row in selected:
        pack, cell, arm = (row[key] for key in ("pack", "cell", "arm"))
        if pack.startswith("scale-"):
            _, app, size = pack.split("-")
            selected_cohorts["sonnet scale" if cell == "claude-sonnet-5.5" else "original scale"] += 1
        elif cell == "claude-sonnet-5.5" and pack in {"github", "stripe"}:
            app, size = pack, ""
            selected_cohorts["sonnet hosted"] += 1
        else:
            continue
        count = event_count(row)
        cause = failure_cause(row, count)
        if cause:
            failures.append({
                "slot": row["slot"], "wave": row["wave"], "task": row["task"], "model": CLIENT_NAMES[cell],
                "app": app, "rows": size, "interface": ARM_NAMES[arm], "primary_cause": cause,
                "completed_usage_events": count, "usage_complete": row["usage_complete"],
            })
        if size == "5000" and arm in {"raw", "direct"}:
            mechanism_runs.append({
                "slot": row["slot"], "task": row["task"], "model": CLIENT_NAMES[cell], "app": app,
                "completed_usage_events": count, "usage_complete": row["usage_complete"],
                "limit_stop": cause in {"request_limit", "turn_limit"},
            })
        cells[cell, app, size, arm].append(row | {"cause": cause})


    assert selected_cohorts == {"original scale": 297, "sonnet scale": 120, "sonnet hosted": 120}
    cell_rows, contrasts = [], []
    stats = {}
    for (cell, app, size, arm), rows in sorted(cells.items()):
        complete = [row for row in rows if row["usage_complete"]]
        count = Counter(row["cause"] for row in rows if row["cause"])
        tokens = median(row["tokens"] for row in complete)
        cost = median(Decimal(row["cost_usd"]) for row in complete)
        stats[cell, app, size, arm] = (tokens, cost)
        cell_rows.append({
            "model": CLIENT_NAMES[cell], "app": app, "rows": size, "interface": ARM_NAMES[arm],
            "passed": sum(row["pass"] for row in rows), "runs": len(rows), "complete_usage": len(complete),
            "median_input_complete": tokens, "median_usd_complete": money(cost),
            "total_usd_complete": money(sum(Decimal(row["cost_usd"]) for row in complete)),
            "total_usd_observed": money(sum(Decimal(row["cost_usd"]) for row in rows)),
            **{cause: count[cause] for cause in CAUSES},
        })
    for (cell, app, size, arm), (tokens, cost) in stats.items():
        if arm == "codemode":
            continue
        gateway_tokens, gateway_cost = stats[cell, app, size, "codemode"]
        contrasts.append({
            "model": CLIENT_NAMES[cell], "app": app, "rows": size, "comparator": ARM_NAMES[arm],
            "gateway_over_comparator_median_input": ratio(gateway_tokens, tokens),
            "gateway_over_comparator_median_usd": ratio(gateway_cost, cost),
        })

    scale_pairs = []
    for (cell, app, size, arm), rows in sorted(cells.items()):
        if size != "1000":
            continue
        large = {(row["task"], row["wave"]): row for row in cells[cell, app, "5000", arm]}
        pairs = [(row, large[key]) for row in rows if (key := (row["task"], row["wave"])) in large]
        complete = [(small, big) for small, big in pairs if small["usage_complete"] and big["usage_complete"]]
        scale_pairs.append({
            "model": CLIENT_NAMES[cell], "app": app, "interface": ARM_NAMES[arm],
            "matched_task_waves": len(pairs), "complete_usage_pairs": len(complete),
            "passed_at_1000": sum(small["pass"] for small, _ in pairs),
            "passed_at_5000": sum(big["pass"] for _, big in pairs),
            "5000_over_1000_median_input_on_complete_pairs": ratio(
                median(big["tokens"] for _, big in complete), median(small["tokens"] for small, _ in complete)),
            "5000_over_1000_median_usd_on_complete_pairs": ratio(
                median(Decimal(big["cost_usd"]) for _, big in complete),
                median(Decimal(small["cost_usd"]) for small, _ in complete)),
        })

    per_mechanism = defaultdict(list)
    for row in mechanism_runs:
        per_mechanism[row["model"], row["app"]].append(row)
    mechanism = [{
        "model": model, "app": app, "runs": len(rows),
        "median_completed_usage_events": median(row["completed_usage_events"] for row in rows),
        "limit_stops": sum(row["limit_stop"] for row in rows),
    } for (model, app), rows in sorted(per_mechanism.items())]

    assert len(failures) == sum(row["runs"] - row["passed"] for row in cell_rows)
    assert len(mechanism_runs) == 89
    save("cells", cell_rows)
    save("ratios", contrasts)
    save("scale-pairs", scale_pairs)
    save("failures", failures)
    save("mechanism", mechanism)
    save("mechanism-runs", mechanism_runs)
    print("Selected:", dict(selected_cohorts))
    print("Failures:", dict(Counter(row["primary_cause"] for row in failures)))


if __name__ == "__main__":
    main()
