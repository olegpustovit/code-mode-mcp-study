"""Turn results/*.json (L1, L2, L3/L4) into a Markdown summary on stdout.

Usage: python3 evals/summarize.py results/l1.json results/l2.json results/evals-<stamp>.json
"""
import json
import statistics as st
import sys
from collections import defaultdict


def med(xs):
    return round(st.median(xs)) if xs else 0


def execute_summary(rows):
    names = ("discovery_executes", "probe_executes", "work_executes")
    counts = {key: sum(r[key] for r in rows) for key in names}
    executes = sum(r["execute_calls"] for r in rows)
    if sum(counts.values()) != executes:
        raise ValueError("execute classifications do not cover the recorded calls")
    fresh = [r["fresh_after_first"] for r in rows if r.get("fresh_after_first") is not None]
    return {**counts, "execute_calls": executes,
            "discovery_rate": counts["discovery_executes"] / executes if executes else None,
            "probe_rate": counts["probe_executes"] / executes if executes else None,
            "execute_errors": sum(r["execute_errors"] for r in rows),
            "execute_errors_followed_by_success": sum(r["execute_errors_followed_by_success"] for r in rows),
            "fresh_after_first_median": st.median(fresh) if fresh else None,
            "fresh_after_first_coverage": len(fresh)}


def checks_table(title, checks):
    lines = [f"### {title}: {sum(c['ok'] for c in checks)}/{len(checks)} pass", "", "| | Check | Detail |", "|---|---|---|"]
    for c in checks:
        lines.append(f"| {'✅' if c['ok'] else '❌'} | {c['rule']} | {c['detail'][:160].replace('|', '/')} |")
    return "\n".join(lines)


def agent_tables(data):
    rows = data["rows"]
    out = []
    by_arm = defaultdict(list)
    for r in rows:
        by_arm[r["arm"]].append(r)
    common = set.intersection(*({r["task"] for r in rs} for rs in by_arm.values())) if by_arm else set()
    out += ["### Arms (tasks shared by all arms)", "",
            "| Arm | Runs | pass@1 | pass^3 tasks | Median input tokens | Median uncached input | Median output | Median wall s | Median MCP calls | Tool errors |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for arm, rs in sorted(by_arm.items()):
        rs = [r for r in rs if r["task"] in common]
        if not rs:
            continue
        tasks = defaultdict(list)
        for r in rs:
            tasks[r["task"]].append(r["pass"])
        inp = [r["usage"].get("input_tokens", 0) for r in rs]
        unc = [r["usage"].get("input_tokens", 0) - r["usage"].get("cached_input_tokens", 0) for r in rs]
        out.append(f"| {arm} | {len(rs)} | {sum(r['pass'] for r in rs) / max(len(rs), 1):.0%} | "
                   f"{sum(all(v) for v in tasks.values())}/{len(tasks)} | {med(inp):,} | {med(unc):,} | "
                   f"{med([r['usage'].get('output_tokens', 0) for r in rs]):,} | {st.median([r['wall_s'] for r in rs]):.1f} | "
                   f"{med([r['mcp_calls'] for r in rs])} | {sum(r['tool_errors'] for r in rs)} |")
    for arm, rs in sorted(by_arm.items()):
        if rs and all("execute_errors_followed_by_success" in r for r in rs):
            out += ["", f"- {arm} (all tasks): " + json.dumps(execute_summary(rs))]
    out += ["", "### Per task", "", "| Task | Tags | Code mode pass | Direct pass | Code mode input tok (median) | Direct input tok (median) | Code mode wall s | Direct wall s |",
            "|---|---|---|---|---|---|---|---|"]
    by_task = defaultdict(lambda: defaultdict(list))
    for r in rows:
        by_task[r["task"]][r["arm"]].append(r)
    for task, arms in sorted(by_task.items()):
        cm, di = arms.get("codemode", []), arms.get("direct", [])
        f = lambda rs: f"{sum(r['pass'] for r in rs)}/{len(rs)}" if rs else "n/a"
        tok = lambda rs: f"{med([r['usage'].get('input_tokens', 0) for r in rs]):,}" if rs else "n/a"
        wall = lambda rs: f"{st.median([r['wall_s'] for r in rs]):.0f}" if rs else "n/a"
        tags = ", ".join((cm or di)[0]["tags"])
        out.append(f"| {task} | {tags} | {f(cm)} | {f(di)} | {tok(cm)} | {tok(di)} | {wall(cm)} | {wall(di)} |")
    fails = [r for r in rows if not r["pass"]]
    out += ["", f"### Failures ({len(fails)})", ""]
    for r in fails:
        out.append(f"- `{r['task']}` {r['arm']} r{r['repeat']} ({r['run']}): {r['detail'][:200]} — answer: {r['answer'][:160]!r}")
    contaminated = [r for r in rows if r.get("contaminated")]
    out += ["", f"Contaminated runs (calls outside the arm's MCP): {len(contaminated)}"]
    return "\n".join(out)


if __name__ == "__main__":
    l1, l2, l3 = (json.load(open(p)) for p in sys.argv[1:4])
    print(checks_table("L1 conformance", l1))
    print()
    print(checks_table("L2 sandbox and broker", l2["checks"]))
    print()
    print("Latency (ms):", json.dumps(l2["latency_ms"]))
    print()
    print(agent_tables(l3))
