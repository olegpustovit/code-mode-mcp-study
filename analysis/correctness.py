# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["scipy==1.15.3", "numpy==2.2.6"]
# ///
"""Compute exact run- and task-level correctness summaries from receipts."""
import csv
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
import json

from scipy.stats import binomtest

HERE = Path(__file__).resolve().parent
REPLICATION = (HERE.parent / "receipts").is_dir()
RECEIPTS = HERE.parent / "receipts" if REPLICATION else HERE.parents[1] / "results"
EDITOR = HERE.parent / "editor" if REPLICATION else Path.home() / "projects/editor/evals"
SPLICE = EDITOR if REPLICATION else Path("/tmp/cm/splice")
OUT = HERE / "out"
ARMS = []
PAIRS = []

def read_csv(path, delimiter=","):
    with path.open(newline="") as file:
        return list(csv.DictReader(file, delimiter=delimiter))

def receipt(name, arm):
    rows = json.loads((RECEIPTS / name).read_text())["rows"]
    selected = [row for row in rows if row["arm"] == arm]
    assert len({(row["task"], row["repeat"]) for row in selected}) == len(selected)
    assert not any(row.get("contaminated") for row in selected)
    return name, [(row["task"], row["pass"]) for row in selected]

def exact_ci(k, n):
    ci = binomtest(k, n).proportion_ci(confidence_level=.95, method="exact")
    return ci.low, ci.high

def cohort(study, scope, arms, expected_tasks):
    grouped = {}
    for arm, (source, rows) in arms.items():
        tasks = defaultdict(list)
        for task, ok in rows:
            tasks[task].append(ok)
        assert len(tasks) == expected_tasks and all(len(v) == 3 for v in tasks.values())
        run_pass = sum(ok for _, ok in rows)
        task_pass = sum(all(v) for v in tasks.values())
        low, high = exact_ci(run_pass, len(rows))
        task_low, task_high = exact_ci(task_pass, len(tasks))
        ARMS.append(dict(study=study, scope=scope, arm=arm, source=source, run_pass=run_pass,
                         runs=len(rows), run_ci_low=low, run_ci_high=high, task_all_pass=task_pass,
                         tasks=len(tasks), task_ci_low=task_low, task_ci_high=task_high))
        grouped[arm] = tasks
    for a, b in combinations(grouped, 2):
        assert grouped[a].keys() == grouped[b].keys()
        differences = [sum(grouped[a][task]) - sum(grouped[b][task]) for task in grouped[a]]
        up = sum(x > 0 for x in differences)
        down = sum(x < 0 for x in differences)
        p = binomtest(up, up + down).pvalue if up + down else 1.0
        PAIRS.append(dict(study=study, scope=scope, arm_a=a, arm_b=b, a_more=up, b_more=down,
                          tied=len(differences) - up - down, exact_p=p))

def matching(trial, baseline, shared=True):
    tasks = {task for task, _ in baseline[1]}
    return trial[0], [(task, ok) for task, ok in trial[1] if (task in tasks) == shared]

gateway, client, direct = "Gateway code mode", "Client code mode", "Direct MCP"
claude = "agent-efficiency-claude-final.json"
a, b = receipt(claude, "codemode"), receipt(claude, "direct")
cohort("A", "Shared 38 tasks", {gateway: matching(a, b), direct: b}, 38)
cohort("A", "Full gateway", {gateway: a}, 40)
cohort("A", "Gateway-only tasks", {gateway: matching(a, b, False)}, 2)
a = receipt("v7-standard.json", "codemode")
b = receipt("next-w2-codex-standard.json", "host")
e5 = receipt("v7-e5-pinned-standard.json", "codemode")
cohort("B", "Shared 38 tasks", {gateway: matching(a, b), client: b}, 38)
cohort("B", "Full gateway", {gateway: a}, 40)
cohort("B", "Pinned E5 shared 38 tasks", {gateway: matching(e5, b), client: b}, 38)
cohort("B", "Pinned E5 full gateway", {gateway: e5}, 40)

failures = {}
for size, suffix in [(1000, "heavy"), (5000, "heavy-large")]:
    main = f"next-e8-codex-{suffix}.json"
    arms = {gateway: receipt(main, "codemode"), client: receipt(main, "host"),
            direct: receipt(f"next-e8-codex-raw-{suffix}.json", "raw")}
    cohort("C", f"{size:,} all apps", arms, 10)
    for app in ("Moneybag", "Nudge"):
        cohort("C", f"{size:,} {app}", {
            arm: (name, [(task, ok) for task, ok in rows if task.startswith(f"heavy-{app.lower()}-")])
            for arm, (name, rows) in arms.items()
        }, 5)
    if size == 5000:
        failures = {arm: Counter(task for task, ok in rows if not ok) for arm, (_, rows) in arms.items()}
assert failures[direct] == {f"heavy-nudge-{n}": 3 for n in range(1, 6)}
assert failures[gateway] == {"heavy-moneybag-2": 1}

archive = read_csv(SPLICE / "receipt-rows.csv")
cohort("D", "Final 33e1f28", {
    label: ("receipt-rows.csv", [(r["task"], r["passed"] == "True") for r in archive
                                 if r["arm"] == arm and r["commit"] == "33e1f28"])
    for label, arm in [("Code mode", "code"), (direct, "direct")]
}, 5)
sweep = read_csv(EDITOR / "results.tsv", "\t")
cohort("E", "Final aaefcb0e6", {
    label: ("results.tsv", [(r["task"], r["result"] == "pass") for r in sweep
                            if r["agent"] == arm and r["commit"].startswith("aaefcb0e6")])
    for label, arm in [("Code mode", "claude+code"), (direct, "claude")]
}, 22)

def table(rows):
    fields = list(rows[0])
    cells = [fields, ["---"] * len(fields)]
    cells += [[f"{v:.6g}" if isinstance(v, float) else str(v) for v in row.values()] for row in rows]
    return "\n".join("| " + " | ".join(line) + " |" for line in cells)

failure_rows = [dict(arm=arm, task=task, failed_runs=n)
                for arm, counts in failures.items() for task, n in sorted(counts.items())]
notes = """Run intervals are two-sided 95% Clopper–Pearson intervals on recorded run success. They are descriptive because the binomial interval treats repeated attempts as independent. Task intervals use one binary outcome per task, success on all three attempts, and the same exact interval. They describe the share under a task-level binomial model and do not establish generalization beyond these task packs. The paired test conditions on discordance, counts which arm had more passes out of three, and uses an exact two-sided binomial sign test. If there are no discordant tasks, the table gives p=1 by convention. Neither the intervals nor the tests establish equivalence.

Study A matches gateway rows on the direct task IDs. Study B matches gateway rows on the W2 task IDs and reports the full gateway separately. Study C takes all scored rows at each scale or matches the task-ID app prefix. Study D selects both arms at 33e1f28. Study E selects both agent labels at aaefcb0e6 and counts all six voiceover failures. No correctness result was excluded based on cause."""
audit = """**Grader self-tests.** In the source evaluation checkout, `evals/test_tasks.py` directly exercises the standard `mb-bulk-payees` grader with six outputs: one accepted and five known-incorrect outputs expected to be rejected (missing, null, extra, wrong JSON shape, and prose). `evals/heavy.py` `self_check()` compares ten heavy expected-answer values (five per application) and two aggregation outputs with fixture expectations. It also checks digest order invariance and fixture/prompt shape. `evals/test_heavy.py` invokes that same self-check for the large profile. These heavy assertions exercise expected-answer construction. The heavy self-check contains zero deliberately incorrect submissions passed to the heavy grader. Runner, classifier, and cost-gate tests exercise other mechanisms. These are source-inspection counts."""
report = "# Correctness uncertainty\n\n" + notes + "\n\n## Arm counts and intervals\n\n" + table(ARMS)
report += "\n\n## Paired task discordance\n\n" + table(PAIRS)
report += "\n\n## Failed tasks at 5,000 rows per application\n\n" + table(failure_rows) + "\n\n" + audit + "\n"
fields = list(dict.fromkeys([*ARMS[0], *PAIRS[0], *failure_rows[0]]))
with (OUT / "correctness.csv").open("w", newline="") as file:
    writer = csv.DictWriter(file, ["record_type", *fields])
    writer.writeheader()
    for kind, rows in [("arm", ARMS), ("pair", PAIRS), ("failure", failure_rows)]:
        writer.writerows(dict(record_type=kind, **row) for row in rows)
(OUT / "correctness.md").write_text(report)
heading = "## I. Correctness uncertainty"
section = f"""\n\n{heading}

The [correctness tables](correctness.md) give pass counts, exact run intervals, the share of tasks with all three runs passing and its exact interval, and paired task discordance. The run intervals ignore within-task clustering. The paired test uses each task once and compares the direction of the difference in its pass counts.

At 5,000 rows per application, all 15 Direct MCP failures are the three repeats of each of `heavy-nudge-1` through `heavy-nudge-5`. Gateway code mode failed once on `heavy-moneybag-2`. {audit}

Reproduce with `uv run --offline --python 3.12 correctness.py` from the analysis script directory, with dependencies cached.
"""
path = OUT / "RESULTS.md"
existing = path.read_text()
if f"\n{heading}\n" in existing:
    assert existing.endswith(section)
else:
    with path.open("a") as file:
        file.write(section)
