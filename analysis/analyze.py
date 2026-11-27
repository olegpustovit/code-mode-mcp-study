# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy==2.2.6", "scipy==1.15.3", "matplotlib==3.10.3"]
# ///
"""Recompute the paper tables from recorded receipts, with no evaluation calls."""
import argparse
import csv
from collections import Counter, defaultdict
from decimal import Decimal
from io import StringIO, BytesIO
import json
import math
from pathlib import Path
import re
from statistics import mean, median
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import binomtest, rankdata

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--out", type=Path, default=HERE / "out")
args = parser.parse_args()
OUT = args.out
RESULTS = ROOT / "receipts"
EDITOR = ROOT / "editor"
RELEASE = RESULTS / "aggregation-guard-release.json"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tasks"))
from heavy_cost import measure_e8
from tasks import TASKS

SEED = 20261124
DRAWS = 10_000
TAGS = {task["id"]: task["tags"] for task in TASKS}
TABLES = defaultdict(list)
NOTES = []
FILES = {}

def load(path):
    return json.loads(path.read_text())

def value(x):
    return format(x, ".12g") if isinstance(x, float) else "" if x is None else str(x)

def table(name, rows):
    fields = list(rows[0])
    assert all(list(row) == fields for row in rows), name
    stream = StringIO()
    writer = csv.DictWriter(stream, fields)
    writer.writeheader()
    writer.writerows({k: value(v) for k, v in row.items()} for row in rows)
    FILES[name + ".csv"] = stream.getvalue().encode()
    lines = [fields, ["---"] * len(fields)]
    lines.extend([value(row[key]) for key in fields] for row in rows)
    markdown = "\n".join("| " + " | ".join(s.replace("|", r"\|") for s in line) + " |" for line in lines)
    FILES[name + ".md"] = (markdown + "\n").encode()
    return markdown

def exact_wilcoxon(diffs):
    # Enumerate signed-rank sums by dynamic programming, including tied ranks.
    nonzero = diffs[diffs != 0]
    ranks = np.rint(2 * rankdata(abs(nonzero))).astype(int)
    positive = int(sum(ranks[nonzero > 0]))
    total = int(sum(ranks))
    statistic = min(positive, total - positive)
    counts = Counter({0: 1})
    for rank in ranks:
        counts.update({score + int(rank): count for score, count in list(counts.items())})
    extreme = sum(count for score, count in counts.items() if min(score, total - score) <= statistic)
    return len(nonzero), statistic / 2, extreme / 2**len(nonzero)

assert exact_wilcoxon(np.array([1, 1, 2, 0])) == (3, 0, .25)

def paired(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    n = len(a)
    if not n:
        return dict(n=0, nonzero=0, W=None, p_exact=None, sign_p_exact=None,
                    median_difference=None, ratio_n=0, geometric_ratio=None, ci_low=None, ci_high=None)
    diffs = np.round(a - b, 12)
    nonzero, statistic, p = exact_wilcoxon(diffs)
    sign_p = binomtest(int(sum(diffs > 0)), nonzero).pvalue if nonzero else 1.0
    positive = (a > 0) & (b > 0)
    logs = np.log(a[positive] / b[positive])
    ratio = low = high = None
    if len(logs):
        indices = np.random.default_rng(SEED).integers(len(logs), size=(DRAWS, len(logs)))
        low, high = np.exp(np.quantile(logs[indices].mean(axis=1), [.025, .975]))
        ratio = math.exp(logs.mean())
    return dict(n=n, nonzero=nonzero, W=statistic, p_exact=p, sign_p_exact=sign_p,
                median_difference=median(diffs), ratio_n=len(logs), geometric_ratio=ratio,
                ci_low=low, ci_high=high)

def group(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["task"]].append(row)
    assert all(len(repeats) == 3 for repeats in grouped.values())
    return dict(sorted(grouped.items()))

def summarize(study, arm, rows, metrics, category="all"):
    grouped = group(rows)
    result = {}
    receipt = rows[0]["receipt"]
    TABLES["pass-counts"].append(dict(study=study, category=category, arm=arm, receipt=receipt,
                                    tasks=len(grouped), correct=sum(r["pass"] for r in rows),
                                    attempts=len(rows)))
    for metric in metrics:
        task_values = {}
        pooled = []
        for task, repeats in grouped.items():
            data = [r[metric] for r in repeats if r.get(metric) is not None]
            pooled.extend(data)
            med = median(data) if len(data) == 3 else None
            if med is not None:
                task_values[task] = med
            if category == "all":
                TABLES["task-medians"].append(dict(study=study, arm=arm, receipt=receipt, task=task,
                                                  metric=metric, coverage=len(data), median=med))
        TABLES["arm-medians"].append(dict(study=study, category=category, arm=arm, receipt=receipt,
                                        metric=metric, complete_tasks=len(task_values), available_attempts=len(pooled),
                                        task_median=median(task_values.values()) if task_values else None,
                                        pooled_median=median(pooled) if pooled else None))
        result[metric] = task_values
    return result

def compare(study, trial, control, a, b, category="all"):
    for metric in a:
        shared = sorted(a[metric].keys() & b[metric].keys())
        TABLES["paired"].append(dict(study=study, category=category, trial=trial, control=control, metric=metric,
                                    **paired([a[metric][t] for t in shared], [b[metric][t] for t in shared])))

def receipt(name):
    data = load(RESULTS / name)
    keys = [(r["arm"], r["task"], r["repeat"]) for r in data["rows"]]
    assert len(keys) == len(set(keys))
    for row in data["rows"]:
        assert not row["contaminated"], "Unexpected contaminated row"
        u = row["usage"]
        requests = row.get("request_input_usage")
        row.update(receipt=name, input=u["input_tokens"], uncached=u["input_tokens"] - u["cached_input_tokens"],
                   output=u["output_tokens"], wall=row["wall_s"],
                   requests=len(requests) if requests else None)
    return data

STANDARD = ["input", "uncached", "output", "wall", "mcp_calls", "requests"]
claude = receipt("agent-efficiency-claude-final.json")
v7 = receipt("v7-standard.json")
e5 = receipt("v7-e5-pinned-standard.json")
w2 = receipt("next-w2-codex-standard.json")

def select(data, arm, tasks=None):
    return [r for r in data["rows"] if r["arm"] == arm and (tasks is None or r["task"] in tasks)]

def standard(study, trials, control_name, control_rows):
    shared = set(group(control_rows))
    assert len(shared) == 38
    result = {}
    for tag in ["all", *sorted({tag for task in shared for tag in TAGS[task]})]:
        tasks = {t for t in shared if tag == "all" or tag in TAGS[t]}
        b = summarize(study, control_name, [r for r in control_rows if r["task"] in tasks], STANDARD, tag)
        for label, data in trials.items():
            rows = select(data, "codemode", tasks)
            assert set(group(rows)) == tasks
            a = summarize(study, label, rows, STANDARD, tag)
            compare(study, label, control_name, a, b, tag)
            if tag == "all":
                result[label] = a, b
                extras = [r for r in select(data, "codemode") if r["task"] not in shared]
                assert len(group(extras)) == 2
                summarize(study + " code-only", label, extras, STANDARD)
                summarize(study + " full gateway", label, select(data, "codemode"), STANDARD)
    return result

claude_pair = standard("Claude shared", {"Gateway": claude}, "Direct MCP", select(claude, "direct"))["Gateway"]
codex_pair = standard("Codex shared", {"v7": v7, "E5 pinned": e5}, "Native host", select(w2, "host"))["v7"]

def stamp(data):
    return re.sub(r"^(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})Z$", r"\1-\2-\3 \4:\5:\6 UTC", data["stamp"])

for study, data, arm in [("Claude shared", claude, "codemode"), ("Claude shared", claude, "direct"),
                         ("Codex shared", v7, "codemode"), ("Codex shared", e5, "codemode"),
                         ("Codex shared", w2, "host")]:
    TABLES["sources"].append(dict(study=study, receipt=data["rows"][0]["receipt"], arm=arm, start=stamp(data)))

def price_run(row, card):
    u = row["usage"]
    assert u["cache_write_input_tokens"] == 0
    counts = dict(fresh_input=row["uncached"], cache_read=u["cached_input_tokens"],
                  cache_write=0, output=u["output_tokens"])
    short = {k: Decimal(n) * Decimal(card["usd_per_million"][k]) for k, n in counts.items()}
    long_possible = row["input"] > card["short_context_input_limit"]
    ceiling = sum(n * Decimal(card["long_context_multipliers"][k]) for k, n in short.items()) if long_possible else sum(short.values())
    return float(sum(short.values()) / 1_000_000), float(ceiling / 1_000_000)

HEAVY = ["mcp_calls", "requests", "input", "fresh_after_first", "uncached", "wall", "cost_low", "cost_high"]
heavy = {}
for scale, suffix in [(1000, "heavy"), (5000, "heavy-large")]:
    main = receipt(f"next-e8-codex-{suffix}.json")
    raw = receipt(f"next-e8-codex-raw-{suffix}.json")
    study = f"E8 {scale}"
    data = {**main, "rows": main["rows"] + raw["rows"]}
    gates = measure_e8(data)
    arm_stats = {}
    for arm in ["codemode", "host", "raw"]:
        rows = select(data, arm)
        assert len(group(rows)) == 10
        TABLES["sources"].append(dict(study=study, receipt=rows[0]["receipt"], arm=arm, start=stamp(raw if arm == "raw" else main)))
        gate = gates["raw" if arm == "raw" else "host"]
        for row in rows:
            row["cost_low"], row["cost_high"] = price_run(row, gate["price_card"])
        bounds = gate["api_usd_bounds"][arm]
        for end, bound in [("low", "lower"), ("high", "upper")]:
            assert math.isclose(median(r[f"cost_{end}"] for r in rows), bounds[f"median_{bound}"])
        arm_stats[arm] = summarize(study, arm, rows, HEAVY)
        if arm == "raw":
            for app in ("moneybag", "nudge"):
                summarize(study, arm, [r for r in rows if r["task"].startswith(f"heavy-{app}-")], HEAVY, app)
    for control, gate in gates.items():
        TABLES["e8-price-gates"].append(dict(study=study, control=control, status=gate["status"],
                                            threshold=gate["threshold"], pooled_ratio_upper=gate["cost_ratio_or_upper_bound"]))
    compare(study, "codemode", "host", arm_stats["codemode"], arm_stats["host"])
    heavy[scale] = arm_stats

taxonomy = {}
for label, data in [("Claude gateway", claude), ("E5 pinned", e5), ("v7", v7)]:
    shape = Counter()
    outcomes = Counter()
    classes = Counter()
    recovered = errors = 0
    feedback = 0
    rows = select(data, "codemode")
    for row in rows:
        derived = row["execute_taxonomy"]
        assert sum(derived["shape"].values()) == row["execute_calls"]
        assert derived["outcomes"].get("error", 0) == row["execute_errors"]
        shape.update(derived["shape"])
        outcomes.update(derived["outcomes"])
        classes.update(derived["classes"])
        recovered += derived["recovered"]
        feedback += derived["feedback"]
        errors += row["execute_errors"]
    n = sum(shape.values())
    assert sum(outcomes.values()) == n
    taxonomy[label] = outcomes
    TABLES["execute-taxonomy"].append(dict(
        arm=label, receipt=rows[0]["receipt"], executes=n, discovery=shape["discovery_executes"],
        probe=shape["probe_executes"], work=shape["work_executes"], errors=errors,
        discovery_fraction=shape["discovery_executes"] / n, probe_fraction=shape["probe_executes"] / n,
        error_fraction=errors / n, recovered=recovered, recovery_fraction=recovered / errors,
        feedback_markers=feedback))
    for kind, count in sorted(classes.items()):
        TABLES["execute-errors"].append(dict(arm=label, receipt=rows[0]["receipt"], error_class=kind, count=count))
    for kind in ("discovery", "probe", "work", "error"):
        TABLES["execute-outcomes"].append(dict(arm=label, outcome=kind, count=outcomes[kind], fraction=outcomes[kind] / n))

archive = load(EDITOR / "comparison.json")
assert archive["runs_in_analysis"] == 90
splice_source = "Splice archive rs6zd6dc2ryj receipt-rows.csv"
with (EDITOR / "receipt-rows.csv").open(newline="") as file:
    splice_raw = list(csv.DictReader(file))
assert len(splice_raw) == 95 and len({r["run"] for r in splice_raw}) == 95
SPLICE = ["turns", "splice_calls", "tool_calls", "duration_s", "input_tokens", "cache_write_tokens",
          "cache_read_tokens", "output_tokens", "total_tokens", "fresh_input_with_writes",
          "fresh_tokens", "cost_usd", "tool_errors"]
splice_groups = defaultdict(list)
for row in splice_raw:
    if row["commit"] == "ff8a777" or not row["commit"]:
        continue
    arm = row["arm"]
    if row["commit"] == "33e1f28":
        arm = "final" if arm == "code" else "direct_final"
    elif row["commit"] in ("a4218a3", "26ace8e"):
        assert arm == "code"
        arm = {"a4218a3": "fixed", "26ace8e": "index"}[row["commit"]]
    metrics = {k: float(row[k]) for k in SPLICE if k not in ("fresh_tokens", "fresh_input_with_writes")}
    metrics["fresh_input_with_writes"] = metrics["input_tokens"] + metrics["cache_write_tokens"]
    metrics["fresh_tokens"] = metrics["total_tokens"] - metrics["cache_read_tokens"]
    cost = sum(metrics[k] * rate for k, rate in archive["price_per_token"].items())
    assert math.isclose(cost, metrics["cost_usd"])
    assert metrics["total_tokens"] == sum(metrics[k] for k in archive["price_per_token"])
    splice_groups[arm].append(dict(task=row["task"], receipt=splice_source, **{"pass": row["passed"] == "True"}, **metrics))
assert sum(map(len, splice_groups.values())) == 90
splice_stats = {}
for arm, rows in splice_groups.items():
    assert len(group(rows)) == 5 and len(rows) == 15
    splice_stats[arm] = summarize("Splice 0.2", arm, rows, SPLICE)
    assert sum(r["tool_errors"] for r in rows) == archive["tool_errors"][arm]
    if arm in ("final", "direct_final"):
        for metric in SPLICE:
            TABLES["splice-final-means"].append(dict(arm=arm, metric=metric, mean=mean(r[metric] for r in rows)))
        total = sum(r["cost_usd"] for r in rows)
        for token_class, rate in archive["price_per_token"].items():
            TABLES["splice-cost-shares"].append(dict(arm=arm, token_class=token_class,
                                                     share=sum(r[token_class] * rate for r in rows) / total))
for arm, baseline in archive["baseline_of"].items():
    compare("Splice 0.2", arm, baseline, splice_stats[arm], splice_stats[baseline])
    version = {"code": "v1", "fixed": "v2", "index": "v3", "final": "final"}[arm]
    ratios = {r["metric"]: r["geometric_ratio"] for r in TABLES["paired"]
              if r["study"] == "Splice 0.2" and r["trial"] == arm}
    TABLES["splice-versions"].append(dict(
        version=version, code_cell=arm, direct_cell=baseline, tasks=5,
        code_pass=sum(r["pass"] for r in splice_groups[arm]),
        direct_pass=sum(r["pass"] for r in splice_groups[baseline]),
        attempts_per_arm=len(splice_groups[arm]), code_errors=sum(r["tool_errors"] for r in splice_groups[arm]),
        direct_errors=sum(r["tool_errors"] for r in splice_groups[baseline]),
        **{metric + "_ratio": ratios[metric] for metric in SPLICE if metric != "tool_errors"}))
    for metric, old in archive["geomean_ratio_over_baseline"][arm].items():
        new = ratios[metric]
        TABLES["splice-version-reconciliation"].append(dict(arm=arm, metric=metric, archive=old, recomputed=new, difference=new - old))
    TABLES["splice-version-reconciliation"].append(dict(
        arm=arm, metric="fresh_input_with_writes vs archive fresh_tokens",
        archive=archive["geomean_ratio_over_baseline"][arm]["fresh_tokens"],
        recomputed=ratios["fresh_input_with_writes"],
        difference=ratios["fresh_input_with_writes"] - archive["geomean_ratio_over_baseline"][arm]["fresh_tokens"]))

tsv = EDITOR / "results.tsv"
with tsv.open() as file:
    sweep_rows = list(csv.DictReader(file, delimiter="\t"))
commits = ["aaefcb0e6", "3d5073c39", "36a6e76ad", "18c700ad2"]
sweep_metrics = ["calls", "wall_s", "tokens"]
for commit in commits:
    study = f"Splice 0.4 {commit}"
    cells = defaultdict(list)
    for row in sweep_rows:
        if row["commit"].startswith(commit) and row["agent"] in ("claude", "claude+code"):
            cells[row["task"], row["agent"]].append(row)
    assert len(cells) == (42 if commit == "36a6e76ad" else 44)
    if commit == commits[0]:
        task_set = sorted({task for task, _ in cells})
    medians = {arm: defaultdict(dict) for arm in ("claude", "claude+code")}
    paired_tasks = {task for task in task_set if task != "voiceover" and
                    all(any(r["result"] == "pass" for r in cells[task, arm]) for arm in medians)}
    for task in task_set:
        for arm in medians:
            rows = cells[task, arm]
            passes = sum(r["result"] == "pass" for r in rows)
            TABLES["sweep-cells"].append(dict(commit=commit, task=task, arm=arm, correct=passes,
                                             attempts=len(rows), delta_from_three=len(rows) - 3,
                                             in_efficiency_pair=task in paired_tasks))
            for metric in sweep_metrics:
                values = [float(r[metric]) for r in rows if r["result"] == "pass" and r.get(metric)]
                med = median(values) if values and task != "voiceover" else None
                if med is not None:
                    medians[arm][metric][task] = med
                TABLES["sweep-task-medians"].append(dict(commit=commit, task=task, arm=arm,
                                                        metric=metric, coverage=len(values), median=med))
    for arm in medians:
        counts = Counter(r["result"] for task in task_set for r in cells[task, arm])
        TABLES["sweep-sensitivity"].append(dict(commit=commit, arm=arm, correct=counts["pass"],
                                                attempts=sum(counts.values()), voiceover_failed=sum(
                                                r["result"] != "pass" for r in cells["voiceover", arm]),
                                                other_failed=sum(r["result"] != "pass" for task in task_set
                                                if task != "voiceover" for r in cells[task, arm])))
    compare(study, "claude+code", "claude", medians["claude+code"], medians["claude"])
    if commit == commits[0]:
        assert all(len(rows) == 3 for rows in cells.values())
        oracles = load(EDITOR / "sweep-oracles.json")
        assert set(oracles) == set(task_set)
        for task in task_set:
            TABLES["sweep-oracles"].append(dict(task=task, source=f"evals/tasks/{task}.json", commit=commit,
                                                agent_output_check=oracles[task]))

checks = []
for level in ("l1", "l2"):
    name = f"{level}.json"
    data = load(RESULTS / name)
    items = data if level == "l1" else data["checks"]
    checks.append(dict(suite=level.upper(), source=name, filter="all check objects", correct=sum(c["ok"] for c in items), count=len(items)))
    for check in items:
        TABLES["deterministic-cases"].append(dict(suite=level.upper(), source=name, case=check["id"], passed=check["ok"]))
    if level == "l2":
        for key, vals in data["latency_ms"].items():
            TABLES["deterministic-metrics"].append(dict(source=name, metric=key + " p50 ms", value=vals["p50"]))
            TABLES["deterministic-metrics"].append(dict(source=name, metric=key + " p95 ms", value=vals["p95"]))
        TABLES["deterministic-metrics"].append(dict(source=name, metric="Sequential calls before stop",
                                                    value=data["sequential_calls_before_stop"]))
release = load(RELEASE)
for suite, key in [("Native", "cases"), ("Hardened ARM", "hardened_arm")]:
    checks.append(dict(suite=suite, source=RELEASE.name, filter="local." + key, correct=None,
                       count=release["local"][key]))
for name in ["release-gate-wk2_fhuq/smoke.json", *release["live_receipts"]]:
    rows = load(RESULTS / name)["rows"]
    checks.append(dict(suite="Live smoke", source=name, filter="all receipt rows", correct=sum(r["pass"] for r in rows), count=len(rows)))
TABLES["deterministic-summary"] = checks

def reconcile_medians(study, arm, metrics, values, source):
    for metric, reported in zip(metrics, values):
        row = next(r for r in TABLES["arm-medians"] if r["study"] == study and r["arm"] == arm
                   and r["category"] == "all" and r["metric"] == metric)
        TABLES["median-reconciliation"].append(dict(study=study, arm=arm, metric=metric,
                                                      report=source, reported=reported,
                                                      pooled=row["pooled_median"], task_level=row["task_median"],
                                                      pooled_minus_reported=row["pooled_median"] - reported,
                                                      task_minus_pooled=row["task_median"] - row["pooled_median"]))

columns = ["mcp_calls", "input", "uncached", "wall"]
for study, arm, vals, source in [
    ("Claude shared full gateway", "Gateway", [3, 27095, 5405.5, 11.45], "Dossier receipt catalogue"),
    ("Claude shared", "Direct MCP", [3, 37171, 7790.5, 35.2], "Dossier receipt catalogue"),
    ("Codex shared", "Native host", [3.5, 89516.5, 22131, 19.8], "v7 shared table"),
    ("Codex shared", "E5 pinned", [3, 55210, 14019, 18.35], "v7 shared table"),
    ("Codex shared", "v7", [2.5, 47522, 12901.5, 13.95], "v7 shared table"),
    ("Codex shared full gateway", "E5 pinned", [3, 54597, 13657, 17.9], "Dossier receipt catalogue"),
    ("Codex shared full gateway", "v7", [2, 44235.5, 12858, 13.75], "Dossier receipt catalogue"),
]:
    reconcile_medians(study, arm, columns, vals, source)
heavy_columns = ["mcp_calls", "requests", "input", "fresh_after_first", "wall", "cost_low", "cost_high"]
for study, arm, vals in [
    ("E8 1000", "codemode", [3, 4, 61891, 5612, 26.9, .03598, .03598]),
    ("E8 1000", "host", [7, 5, 91980, 21608, 27.2, .06468, .06468]),
    ("E8 1000", "raw", [22, 23, 2414492, 108594, 97, .47312, .91724]),
    ("E8 5000", "codemode", [3, 4, 51601, 4818, 30.6, .02808, .02808]),
    ("E8 5000", "host", [31, 5, 93378, 12970, 33.5, .04707, .04707]),
    ("E8 5000", "raw", [5, 6, 180916, 18934, 37.3, .10531, .10548]),
]:
    reconcile_medians(study, arm, heavy_columns, vals, "v6 heavy table")
for study, arm, uncached in [
    ("E8 1000", "codemode", 11773.5), ("E8 1000", "host", 25989.5), ("E8 1000", "raw", 130796.5),
    ("E8 5000", "codemode", 6848), ("E8 5000", "host", 15053.5), ("E8 5000", "raw", 38530.5),
]:
    reconcile_medians(study, arm, ["uncached"], [uncached], "Dossier receipt catalogue")

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False,
                     "axes.spines.right": False, "svg.hashsalt": "codemode-paper",
                     "svg.fonttype": "none", "figure.dpi": 150})
colors = ["#0072B2", "#D55E00", "#555555", "#E69F00"]
markers = ["o", "s", "^", "D"]

def save(fig, name):
    for fmt in ("svg", "png"):
        stream = BytesIO()
        metadata = {"Date": None, "Creator": "Matplotlib"} if fmt == "svg" else {"Software": "Matplotlib"}
        fig.savefig(stream, format=fmt, dpi=300, bbox_inches="tight", metadata=metadata)
        FILES[f"{name}.{fmt}"] = stream.getvalue()
    plt.close(fig)

for name, (trial, baseline), labels in [
    ("figure-1-claude", claude_pair, ["Direct MCP", "Gateway"]),
    ("figure-2-codex", codex_pair, ["Native host (W2)", "Gateway (v7)"]),
]:
    fig, ax = plt.subplots(figsize=(4.5, 3.3), layout="constrained")
    a, b = trial["uncached"], baseline["uncached"]
    tasks = sorted(a.keys() & b.keys())
    for task in tasks:
        ax.plot([0, 1], [b[task], a[task]], color=".58", alpha=.5, linewidth=.7)
    for index, data in enumerate((b, a)):
        ax.scatter([index] * len(tasks), [data[t] for t in tasks], marker=markers[index],
                   s=13, color=colors[index], edgecolors="black", linewidths=.25, zorder=3)
    ax.set(xticks=[0, 1], xticklabels=labels, xlim=(-.27, 1.27), ylabel="Uncached input tokens per task", yscale="log")
    save(fig, name)

fig, axes = plt.subplots(1, 2, figsize=(7.6, 3.2), layout="constrained")
for j, (arm, label) in enumerate(zip(("codemode", "host", "raw"), ("Gateway", "Native host", "Raw MCP"))):
    x = np.array([0, 1]) + (j - 1) * .18
    stats = [heavy[scale][arm] for scale in (1000, 5000)]
    low = [median(s["cost_low"].values()) for s in stats]
    high = [median(s["cost_high"].values()) for s in stats]
    centers = np.sqrt(np.array(low) * high)
    axes[0].errorbar(x, centers, yerr=[centers - low, high - centers], marker=markers[j],
                     linestyle="none", color=colors[j], capsize=4, label=label)
    axes[1].scatter(x, [median(s["mcp_calls"].values()) for s in stats], marker=markers[j], color=colors[j])
for ax, label in zip(axes, ("API-equivalent cost (USD)", "MCP calls")):
    ax.set(xticks=[0, 1], xticklabels=["1,000", "5,000*"], xlabel="Rows per app", ylabel=label, yscale="log")
axes[0].legend(frameon=False, loc="upper left")
save(fig, "figure-3-e8")

fig, axes = plt.subplots(1, 4, sharex=True, figsize=(8, 2.9), layout="constrained")
for ax, (metric, label) in zip(axes, [("turns", "Turns"), ("splice_calls", "Splice calls"),
                                    ("duration_s", "Wall time"), ("cost_usd", "API cost")]):
    a = splice_stats["code"][metric]
    for i, task in enumerate(sorted(a)):
        early = a[task] / splice_stats["direct"][metric][task]
        final = splice_stats["final"][metric][task] / splice_stats["direct_final"][metric][task]
        ax.plot([0, 1], [early, final], color=".55", linewidth=.8)
        ax.scatter([0], [early], s=19, color=colors[0], marker=markers[0])
        ax.scatter([1], [final], s=19, color=colors[1], marker=markers[1])
    ax.axhline(1, color=".25", linewidth=.8, linestyle=":")
    ax.set(xticks=[0, 1], xticklabels=["v1", "Final"], xlim=(-.25, 1.25), xlabel=label)
axes[0].set_ylabel("Code / direct task-median ratio")
save(fig, "figure-4-splice")

fig, ax = plt.subplots(figsize=(6.1, 3.1), layout="constrained")
bottom = np.zeros(len(taxonomy))
for index, key in enumerate(("discovery", "probe", "work", "error")):
    fractions = np.array([counts[key] / sum(counts.values()) for counts in taxonomy.values()])
    ax.bar(list(taxonomy), fractions, bottom=bottom, color=colors[index], label=key.capitalize(),
           hatch=["//", "..", "", "xx"][index], edgecolor="black", linewidth=.45)
    bottom += fractions
ax.set(ylabel="Share of gateway executes", ylim=(0, 1))
ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1))
ax.legend(ncol=4, frameon=False, loc="lower center", bbox_to_anchor=(.5, 1))
save(fig, "figure-5-executes")

def highlights():
    rows = []
    for r in TABLES["paired"]:
        if r["category"] != "all" or not r["n"]:
            continue
        if r["study"].startswith("Splice 0.2") and r["metric"] not in ("turns", "splice_calls", "duration_s", "cost_usd"):
            continue
        rows.append({k: v for k, v in r.items() if k not in ("category", "ratio_n", "nonzero")})
    return table("headline-effects", rows)

def appendix_links():
    return "\n".join(f"- [{name}]({name}.md) · [CSV]({name}.csv)" for name in sorted(TABLES))

intro = """# Code-mode receipt analysis

Run `uv run analysis/analyze.py` from the package root. Use `--out DIR` for a fresh output directory. The package includes sanitized receipts and Splice exports. The scripts run offline calculations.

## Estimands

The task is the unit. In the original three-repeat packs, a task median requires all three values for the metric. Arm medians are medians of these task medians. Pooled attempt medians appear as a report-reconciliation column. Recorded success is an attempt count using the original grade. Recorded failures are included in A, B and C. Missing metrics are blank with coverage shown. G uses passing rows and includes a task in a paired contrast if both arms have passing data.

Paired differences and ratios are trial minus control and trial divided by control. W is the smaller signed-rank sum. The two-sided exact p-value enumerates sign flips of the nonzero differences' midranks, including tied ranks. The exact sign test likewise excludes zeros. Differences are rounded at 12 decimal places for tie detection. Ratios use positive pairs only and display their denominator. Percentile 95% bootstrap intervals use 10,000 paired task resamples and seed 20261124. Tests and intervals are descriptive and unadjusted for multiplicity. They do not model repeat-level variability or establish equivalence. The five-task Splice 0.2 tests are underpowered, with a minimum two-sided exact p of 0.0625.

## Receipt filters and interpretation

- **A. Claude Code 2.1.326.** `agent-efficiency-claude-final.json`, all rows from the two named arms, paired on the 38 direct task IDs. The two gateway IDs absent from direct form the code-only rows. The exact Claude model ID and model-request telemetry are **NOT FOUND**. Assistant stream events can split a single response, so they are not a request count.
- **B. Codex CLI 0.169.0 / GPT-6.1-Sol.** `v7-standard.json` and `v7-e5-pinned-standard.json`, `arm=codemode`, each against `next-w2-codex-standard.json`, `arm=host`. Match the 38 W2 host task IDs and retain the two gateway-only task IDs separately. Dates and stamps are in the sources table. W2 host was recorded in a separate session at 2026-11-17 21:05:31 UTC. Pinned E5 started 2026-11-17 23:59:44 UTC and v7 started 2026-11-18 00:16:17 UTC. Treat these as historical matched-task comparisons. Standard categories use the overlapping `tasks/tasks.py` tags.
- **C. E8.** At each scale select `codemode` and `host` from the main receipt and `raw` from the corresponding raw receipt. Each has ten task IDs and three attempts per task. Request count is the length of recorded request-accounting rows. Uncached input is submitted input less cache reads. Fresh-after-request-one uses the receipt's reconciled field. Cost is API-equivalent USD using the checked-in price card, including raw context bounds, with per-run estimates cross-checked against `heavy_cost.measure_e8` pooled bounds. At 5,000 rows/app, both gateway comparisons have mismatched correctness. The paired gateway/host figures for that scale are descriptive.
- **D. Execute taxonomy.** All 120 gateway rows per cohort, with per-run taxonomy fields derived from transcripts. Code shapes were classified with `tasks/execute_metrics.py`. Shape totals include failed executes. The disjoint figure assigns these to Error first. Classes use structured outcome and fixed error-text patterns. A recovery is an error followed by a successful execute in the same attempt. Feedback markers count explicit shape-related phrases in recorded error strings and are a lower-bound text heuristic. Probe is a program shape and can itself complete a task.
- **E. Splice 0.2 / Claude Opus 5.5.** Archive `receipt-rows.csv`, exclude the three `ff8a777` rows and two blank-commit failed rows. The pre-agent seed crash has no row. Use six 15-run cells. Final uses both arms at `33e1f28`. v2 is `a4218a3`, v3 is `26ace8e`, and v1 is the remaining eligible code-mode rows. All three early code cohorts share the remaining direct rows. The archive’s call headline counts Splice calls. Total tool calls appear separately. Input tokens are fresh uncached tokens. Archive “fresh tokens” subtracts cache reads from total tokens and therefore includes uncached input, cache writes and output. Fresh input including writes appears separately. Costs use the four recorded price components from `comparison.json`. Final cost shares are available per arm. The exact Claude Code CLI build is **NOT FOUND**.
- **F. Deterministic checks.** Count all `l1.json` objects and `l2.json` checks by the receipt's `ok` flag. Use `l2.json` latency fields and the count extracted from the sequential-check detail. Native and hardened counts are the published case totals in `aggregation-guard-release.json` under `local`. The later 10 live smoke attempts are the eight standard rows plus two aggregation rows, from the two receipt paths in that release record.
- **G. Splice 0.4.** `editor/evals/results.tsv`, commit prefixes shown in the sensitivity table, `claude` direct and `claude+code` gateway. Report every pass/fail row in cell counts, including voiceover. Voiceover microphone failure is attributed to NO_DEVICE by the report. The TSV itself has outcomes and check counts but no error strings or per-row hardware identifier. The efficiency filter excludes voiceover and uses the median of available passing attempts in other tasks. The main group has 21 paired tasks. Calls, wall and total tokens are available. Turns, disaggregated token classes, cost, exact model and CLI build are **NOT FOUND** for these sweeps in the supplied records. The pinned `gif-teaser` definition uses `agent_said` for one check. The task-oracle table checks every pinned definition for that helper.

## Figures

- [1. Claude shared-task uncached input](figure-1-claude.svg)
- [2. Codex v7 and W2 shared-task uncached input](figure-2-codex.svg)
- [3. E8 task-median costs and calls](figure-3-e8.svg). Bars show cost bounds. The asterisk identifies the scale with quality mismatch.
- [4. Splice 0.2 task-median ratios, v1 and final](figure-4-splice.svg). Each round uses its respective direct comparator.
- [5. Gateway execute outcomes](figure-5-executes.svg). The error class table provides the breakdown within Error.

Each figure is also available as a 300 dpi PNG with the same stem.

## Reconciliation

- [Standard and heavy medians](median-reconciliation.md) places each report value alongside the pooled recomputation and the task-level estimate. The v7 report uses shared rows in its comparison table and all 120 gateway rows in its version headline. E8 report cost numbers are pooled medians. Its displayed input, wall and cost figures are rounded or truncated. The table exposes the numeric differences, including 91,980.5 and 93,378.5 host input tokens and 27.25 and 33.55 host wall seconds. Fresh-after-request-one is a separate quantity from uncached input.
- [E8 pricing gates](e8-price-gates.md) uses the pooled cost estimator and original gate eligibility. Ratios in paired tables instead take the geometric mean across matched task medians. The 5,000-row raw cohort has 15/15 Moneybag and 0/15 Nudge. At that scale gateway also has one failed attempt, so its paired host comparison has a quality mismatch.
- [Execute taxonomy](execute-taxonomy.md) takes discovery and probes over all executes. [The stacked figure](figure-5-executes.svg) takes successful discovery, probe and work over the same denominator with errors assigned to their own segment. Pinned E5 is a separate receipt from historical E5-off. The earlier E5 146/70/197 partition and the subsequent 33.9%/22.0% historical E5 values use different code-shape conventions and are outside this replay. The Claude 234/234 final cohort supersedes the 231/234 original recorded cohort.
- [Splice 0.2 version reconciliation](splice-version-reconciliation.md) compares every archive geometric-mean ratio to its recomputation. The archived “fresh tokens” ratio reproduces when output is included. The separately computed fresh input plus writes has ratios of 1.219, 1.214, 1.041 and 0.963 for v1 through final, against the archive’s 1.182, 1.172, 1.015 and 0.948. The v1 cost change and final cost change use paired geometric ratios. The pooled mean cost in the report uses an arithmetic mean over attempts. The two estimands are separate. [Final arithmetic means](splice-final-means.md) and [cost shares](splice-cost-shares.md) retain that basis. The 95 archived rows and 90 analyzed rows use the archive's selection. The 0.3 plan's later 98/96 recap lacks a join to those rows.
- [Splice 0.4 cell counts](sweep-cells.md) show nominal versus actual rows. Current TSV `aaefcb0e6` is 126/132, with 63/66 per arm, and has zero extra rows. This differs from the addendum's prose tally of 127/133 for the final group. The extra passing code-mode hand-off row belongs to `18c700ad2`, which is 127/133. `36a6e76ad` is 128/134, omits record-two-windows, and has five repeats per arm each for crop-autozoom and gif-teaser. `3d5073c39` is 124/132, with six voiceover failures and failed direct record-two-windows and code-mode gif-teaser attempts. The later report's nominal summary and final result refer to different groups. The report's remote microphone-equipped 6/6 is outside these same-hardware counts.
- Deterministic L1 and L2 reproduce the report counts. Latest native and hardened counts are 158 cases each in the release receipt. The native/hardened fields are counts, and the receipt does not separate passed counts. The live smoke is an outcome check with its own denominator.

## Tables with source rows
"""
headline = highlights()
for name, rows in TABLES.items():
    table(name, rows)
pass_table = table("headline-pass-counts", [row for row in TABLES["pass-counts"] if row["category"] == "all"])
source_table = table("headline-sources", TABLES["sources"])
execute_table = table("headline-executes", TABLES["execute-taxonomy"])
sweep_table = table("headline-sweeps", TABLES["sweep-sensitivity"])
deterministic_table = table("headline-checks", TABLES["deterministic-summary"])
report = (intro + "\n" + appendix_links() + "\n\n## Run timestamps\n\n" + source_table
          + "\n\n## Recorded pass counts\n\n" + pass_table + "\n\n" + sweep_table
          + "\n\n## Paired effects\n\n" + headline + "\n\n## Execute counts\n\n" + execute_table
          + "\n\n## Check counts\n\n" + deterministic_table + "\n\n[Privacy audit](PRIVACY.md)\n")
FILES["RESULTS.md"] = report.encode()

privacy_patterns = {
    "email": rb"[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}",
    "network locator": rb"(?:https?://|\b(?:[a-z0-9-]+\.)+(?:com|net|org|space|local|internal|ts\.net)\b)",
    "credential": rb"(?:\bbearer\s+[a-z0-9_\-.]{12,}|\b(?:sk|ghp|gho|xox[baprs]|eyJ)[-_][a-z0-9_\-]{12,})",
    "account identifier": rb"(?:\b(?:acct|account|user|org|team)[_-][a-z0-9]{10,}\b|\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b)",
    "private local path": rb"(?:/home/|/Users/|/private/)",
}
for name, contents in FILES.items():
    if name.endswith(".svg"):
        # Standard SVG/XML namespace URIs are generated renderer metadata.
        contents = re.sub(rb"https?://www\.w3\.org/[^\s\"<>]+|http://purl\.org/[^\s\"<>]+|http://creativecommons\.org/[^\s\"<>]+", b"", contents)
    if name.endswith((".md", ".csv", ".svg")):
        for label, pattern in privacy_patterns.items():
            match = re.search(pattern, contents, re.I)
            if match:
                raise ValueError(f"Privacy scan matched {label} in {name}")
FILES["PRIVACY.md"] = b"""# Output privacy check

Generated text tables, Markdown, and SVG passed pattern checks for emails, network locators, credential forms, account identifiers and private absolute paths. Standard SVG/XML namespace URIs are renderer metadata. PNG files are rasterizations of the same plots with generic Matplotlib metadata.

Exports use fixture task IDs, technical study labels, source basenames, commit prefixes, numeric measurements and fixed category names. Transcript prose, programs, request bodies, raw responses, account fields, identities, run keys, hardware names from rows, and private project content are excluded at construction. Splice uses the archived or checked-in evaluation task definitions and outcome rows. No production dogfood records enter the tables. Pattern checks supplement the field allowlist and are not a guarantee about arbitrary upstream source files.
"""

OUT.mkdir(parents=True, exist_ok=True)
supplement = {"paper-figures", *(f"wall-{name}.{ext}" for name in
               ("summary", "task-medians", "paired") for ext in ("csv", "md"))}
unexpected = {p.name for p in OUT.iterdir()} - FILES.keys() - supplement
if unexpected:
    raise FileExistsError(f"Output contains {len(unexpected)} unexpected files")
for name, contents in FILES.items():
    path = OUT / name
    if name == "RESULTS.md" and path.exists() and path.read_bytes().startswith(contents + b"\n## H."):
        continue
    if path.exists() and path.read_bytes() != contents:
        raise FileExistsError(f"Output differs from existing file {name}; use --out for a new directory")
for name, contents in FILES.items():
    path = OUT / name
    if not path.exists():
        with path.open("xb") as file:
            file.write(contents)
print(f"Verified and wrote {len(FILES)} paper outputs in {OUT}")
