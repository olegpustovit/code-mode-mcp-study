# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy==2.2.6", "scipy==1.15.3"]
# ///
"""Review existing study records. Replication uses a sanitized trace reduction."""
import ast
from collections import Counter, defaultdict
import csv
from itertools import groupby
import json
from pathlib import Path
import re
from statistics import median

import numpy as np
from scipy.stats import rankdata, t

HERE = Path(__file__).resolve().parent
REPLICA = (HERE.parent / "receipts").is_dir()
ROOT = HERE.parent if REPLICA else HERE.parents[1]
RECEIPTS = ROOT / ("receipts" if REPLICA else "results")
ARCHIVE = ROOT / "editor" if REPLICA else Path("/tmp/cm/splice")
EVALS = ROOT / ("tasks" if REPLICA else "evals")
OUT = HERE / "out"
TRACE_FACTS = OUT / "review-J-trace-facts.json"
G, C, M = "Gateway code mode", "Client code mode", "Direct MCP"

def json_file(path):
    return json.loads(path.read_text())

def receipt(name, arm, label):
    data = json_file(RECEIPTS / (name + ".json"))
    rows = [r for r in data["rows"] if r["arm"] == arm]
    return label, data, rows

def shared(trial, control):
    label, data, rows = trial
    ids = {r["task"] for r in control[2]}
    return label, data, [r for r in rows if r["task"] in ids]

a_direct = receipt("agent-efficiency-claude-final", "direct", M)
a_gateway = shared(receipt("agent-efficiency-claude-final", "codemode", G), a_direct)
b_host = receipt("next-w2-codex-standard", "host", C)
b_gateway = shared(receipt("v7-standard", "codemode", G), b_host)
cohorts = {"A": [a_gateway, a_direct], "B": [b_gateway, b_host]}
for size, suffix in [(1000, "heavy"), (5000, "heavy-large")]:
    name = f"next-e8-codex-{suffix}"
    cohorts[f"C {size}"] = [receipt(name, "codemode", G), receipt(name, "host", C),
                            receipt(f"next-e8-codex-raw-{suffix}", "raw", M)]

def blocks(events):
    for e in events:
        content = e.get("message", {}).get("content", [])
        if isinstance(content, list):
            yield from content

def body(value):
    try:
        data = json.loads(value)
        return data if isinstance(data, dict) else {}
    except (ValueError, TypeError):
        return {}

def wire_calls(events, client):
    if client == "claude":
        uses = {b["id"]: b for b in blocks(events) if b.get("type") == "tool_use"}
        for b in blocks(events):
            if b.get("type") != "tool_result":
                continue
            u = uses[b["tool_use_id"]]
            parts = u["name"].split("__", 2)
            if len(parts) == 3 and parts[0] == "mcp":
                content = b.get("content", [])
                yield parts[1], parts[2], u.get("input", {}), content if isinstance(content, list) else [{"text": content}]
    else:
        for e in events:
            item = e.get("item", {})
            if e["type"] == "item.completed" and item.get("type") == "mcp_tool_call":
                yield item["server"], item["tool"], item.get("arguments") or {}, (item.get("result") or {}).get("content", [])

def capture():
    records, citations, pages, listings = [], [], [], Counter()
    for study, arms in cohorts.items():
        for label, data, rows in arms:
            for row in rows:
                name = "{task}.{arm}.{repeat}.{run}.jsonl".format(**row)
                path = RECEIPTS / "transcripts" / data["stamp"] / name
                events = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
                calls = list(wire_calls(events, data["client"]))
                upstream = 0
                covered = True
                for server, tool, args, content in calls:
                    texts = [x["text"] for x in content if isinstance(x, dict) and isinstance(x.get("text"), str)]
                    if server == "codemode" and tool == "execute":
                        counts = [p["toolCalls"] for text in texts if isinstance((p := body(text)).get("toolCalls"), int)]
                        if len(counts) != 1:
                            covered = False
                        else:
                            upstream += counts[0]
                    elif server in {"artifacts", "moneybag", "nudge"}:
                        upstream += 1
                        if study.startswith("C") and (server, tool) in {("nudge", "list_issues"), ("moneybag", "entries_list")}:
                            args = args if isinstance(args, dict) else body(args)
                            pages.append([study, label, tool, args.get("limit"), sum(len(s.encode()) for s in texts)])
                if label == G:
                    covered &= sum(server == "codemode" and tool == "execute" for server, tool, *_ in calls) == row["execute_calls"]
                records.append([study, label, row["task"], row["repeat"], upstream if covered else None, upstream])
                if study == "C 5000" and label == M and not row["pass"] and row["task"].startswith("heavy-nudge-"):
                    messages = [e["item"]["text"] for e in events if e["type"] == "item.completed"
                                and e["item"].get("type") == "agent_message"]
                    cites = any(re.search(r"truncat|incomplete|cut off", message, flags=re.I) for message in messages)
                    citations.append([row["task"], row["repeat"], cites])
                if study == "A" and label == M:
                    for event in events:
                        if event["type"] == "system" and event.get("subtype") == "init":
                            counts = Counter(name.split("__")[1] for name in event["tools"] if name.startswith("mcp__"))
                            listings[tuple(sorted(counts.items()))] += 1
    stub = ROOT.parent / "codemode/docs/trial-stubs.golden"
    stubs = defaultdict(list)
    app = None
    for line in stub.read_text().splitlines(keepends=True):
        if line.startswith("## "):
            app = line.split()[1].split(".")[0]
        if app:
            stubs[app].append(line)
    source = ast.parse((EVALS / "tasks.py").read_text())
    taxonomy = []
    ids = {r["task"] for r in cohorts["A"][0][1]["rows"] if r["arm"] == "codemode"}
    for node in ast.walk(source):
        if isinstance(node, ast.FunctionDef):
            for deco in node.decorator_list:
                if isinstance(deco, ast.Call) and isinstance(deco.func, ast.Name) and deco.func.id == "task":
                    task = ast.literal_eval(deco.args[0])
                    if task in ids:
                        taxonomy.append([task, ast.literal_eval(deco.args[3])])
    assert len(taxonomy) == len(ids) == 40
    return dict(calls=records, pages=pages, citations=sorted(citations),
                listings=[[dict(items), count] for items, count in sorted(listings.items())], taxonomy=sorted(taxonomy),
                stubs={app: [sum(line.startswith("## ") for line in lines), len("".join(lines).encode())]
                       for app, lines in stubs.items()})

facts = json_file(TRACE_FACTS) if REPLICA else capture()
if not REPLICA:
    TRACE_FACTS.write_text(json.dumps(facts, indent=2) + "\n")

def groups(rows):
    grouped = {key: list(items) for key, items in groupby(sorted(rows, key=lambda x: x["task"]), lambda x: x["task"])}
    assert grouped and all(len(vals) == 3 for vals in grouped.values())
    return grouped

def task_metric(rows, key, summary=median):
    return {task: summary([row[key] for row in cells]) for task, cells in groups(rows).items()}

def effect(a, b, parametric=False):
    assert a.keys() == b.keys()
    keys = sorted(a)
    x, y = (np.array([values[k] for k in keys]) for values in (a, b))
    diff = np.round(x - y, 12)
    d = diff[diff != 0]
    ranks = np.rint(2 * rankdata(abs(d))).astype(int)
    total = int(sum(ranks))
    positive = int(sum(ranks[d > 0]))
    w2 = min(positive, total - positive)
    counts = Counter({0: 1})
    for rank in ranks:
        counts.update({score + int(rank): count for score, count in list(counts.items())})
    p = sum(n for s, n in counts.items() if min(s, total-s) <= w2) / 2**len(d)
    mask = (x > 0) & (y > 0)
    logs = np.log(x[mask] / y[mask])
    if not len(logs):
        return [len(keys), 0, w2/2, p, median(diff), "NOT FOUND", "NOT FOUND", "NOT FOUND"]
    if parametric:
        half = t.ppf(.975, len(logs)-1) * logs.std(ddof=1) / np.sqrt(len(logs))
        low, high = np.exp([logs.mean()-half, logs.mean()+half])
    else:
        draw = np.random.default_rng(20261124).integers(len(logs), size=(10_000, len(logs)))
        low, high = np.exp(np.quantile(logs[draw].mean(axis=1), [.025, .975]))
    return [len(keys), len(logs), w2/2, p, median(diff), np.exp(logs.mean()), low, high]

def table(columns, rows):
    def fmt(x):
        return f"{x:.8g}" if isinstance(x, (float, np.floating)) else str(x)
    return "\n".join("| " + " | ".join(map(fmt, row)) + " |"
                     for row in [columns, ["---"] * len(columns), *rows])

classes = ["fresh_input", "cache_read", "cache_write", "output"]
model_card = json_file(EVALS / "pricing.json")["gpt-6.1-sol"]
spread, class_rows, stats, arm_costs = [], [], {}, []
claude_reported = 0
for study, arms in cohorts.items():
    for label, _, original in arms:
        rows = []
        for orig in original:
            u = orig["usage"]
            row = dict(task=orig["task"], input=u["input_tokens"], wall=orig["wall_s"], calls=orig["mcp_calls"])
            row["cache_read"] = u["cached_input_tokens"]
            row["cache_write"] = u.get("cache_write_input_tokens", 0)
            row["fresh_input"] = row["input"] - row["cache_read"] - row["cache_write"]
            row["output"] = u["output_tokens"]
            assert all(row[k] >= 0 for k in classes)
            rates = dict(zip(classes, (4, .20, 8, 20))) if study == "A" else model_card["usd_per_million"]
            long = study != "A" and row["input"] > model_card["short_context_input_limit"]
            for key in classes:
                row[key + "_low"] = row[key] * float(rates[key]) / 1e6
                row[key + "_high"] = row[key + "_low"] * (float(model_card["long_context_multipliers"][key]) if long else 1)
            row["cost_low"] = sum(row[k+"_low"] for k in classes)
            row["cost_high"] = sum(row[k+"_high"] for k in classes)
            if study == "A" and "reported_cost_usd" in u:
                row["cost_low"] = row["cost_high"] = u["reported_cost_usd"]
                claude_reported += 1
            rows.append(row)
        stats[study, label] = {k: task_metric(rows, k) for k in ["cost_low", "cost_high", "input", "wall", "calls"]}
        arm_costs.append([study, label, len(groups(rows)), median(stats[study, label]["cost_low"].values()),
                          median(stats[study, label]["cost_high"].values())])
        for key in classes:
            class_rows.append([study, label, key, median(task_metric(rows,key).values()),
                               median(task_metric(rows,key+"_low").values()), median(task_metric(rows,key+"_high").values())])
        spread.append([study, label, len(groups(rows)), *[median(task_metric(rows,k,lambda x:max(x)-min(x)).values())
                                                        for k in ("input","wall")], "Submitted input tokens"])

pair_cols = ["Study", "Numerator", "Denominator", "Metric", "Pairs", "Ratio pairs", "W", "Exact p",
             "Median difference", "Geometric ratio", "95% CI low", "95% CI high"]

def comparisons(study, a, b, metrics):
    return [[study, a, b, key, *effect(stats[study,a][key], stats[study,b][key])] for key in metrics]

cost_effects = comparisons("A", G, M, ["cost_low"]) + comparisons("B", G, C, ["cost_low", "cost_high"])
cost_effects += [row for size in (1000, 5000)
                 for row in comparisons(f"C {size}", G, C, ["cost_low", "cost_high"])]
raw_effects = [row for arm in (G, C) for row in comparisons(
    "C 1000", M, arm, ["cost_low", "cost_high", "input", "calls", "wall"])]
task_cost_rows = []
for study, entries in cohorts.items():
    measures = {label: stats[study, label] for label, _, _ in entries}
    for task in sorted(measures[G]["cost_low"]):
        row = [study, task]
        for label in (G, C, M):
            if label not in measures:
                row.append("—")
                continue
            low, high = (measures[label][key][task] for key in ("cost_low", "cost_high"))
            row.append(f"{low:.8g}" if low == high else f"{low:.8g}–{high:.8g}")
        task_cost_rows.append(row)

upstream_rows = []
for study, entries in cohorts.items():
    for label, _, rows in entries:
        selected = [r for r in facts["calls"] if r[:2] == [study,label]]
        assert len(selected) == len(rows)
        calls = [dict(task=task, upstream=full) for _, _, task, _, full, _ in selected]
        by_task = {task: median(x["upstream"] for x in items) for task, items in groups(calls).items()
                   if all(x["upstream"] is not None for x in items)}
        upstream_rows.append([study, label, median(task_metric(rows,"mcp_calls").values()),
                              sum(r[4] is not None for r in selected), len(selected),
                              len(by_task), median(by_task.values()) if by_task else "NOT FOUND",
                              sum(r[5] for r in selected)])

def csv_rows(path, delimiter=","):
    with path.open(newline="") as file:
        return list(csv.DictReader(file, delimiter=delimiter))

editor_keys = ["turns", "splice_calls", "tool_calls", "duration_s", "total_tokens", "cache_write_tokens", "cost_usd"]
editor = defaultdict(list)
for row in csv_rows(ARCHIVE / "receipt-rows.csv"):
    commit = row["commit"]
    if commit in ("ff8a777", ""):
        continue
    label = ("Final" if row["arm"] == "code" else "Final direct") if commit == "33e1f28" else (
        "Early direct" if row["arm"] == "direct" else {"a4218a3": "v2", "26ace8e": "v3"}.get(commit, "v1"))
    values = {key: float(row[key]) for key in editor_keys}
    values["input"] = sum(float(row[k]) for k in ("input_tokens","cache_write_tokens","cache_read_tokens"))
    editor[label].append(dict(task=row["task"], **values))

editor_rows, editor_effects = [], []
editor_order = ["Early direct", "v1", "v2", "v3", "Final direct", "Final"]
assert len(editor) == 6 and sum(map(len, editor.values())) == 90
editor_stats = {}
for label in editor_order:
    rows = editor[label]
    tasks = groups(rows)
    assert len(tasks) == 5
    editor_stats[label] = {key: task_metric(rows,key) for key in editor_keys}
    for task in tasks:
        editor_rows.append([task,label,*[editor_stats[label][key][task] for key in editor_keys]])
    spread.append(["D", label, len(tasks), *[median(task_metric(rows,k,lambda x:max(x)-min(x)).values())
                                            for k in ("input","duration_s")], "Submitted input tokens"])
for label in ["v1", "v2", "v3", "Final"]:
    base = "Final direct" if label == "Final" else "Early direct"
    for key in editor_keys:
        editor_effects.append(["D", label, base, key,
                               *effect(editor_stats[label][key],editor_stats[base][key],parametric=True)])
for agent in ("claude","claude+code"):
    rows = [dict(task=r["task"], total=float(r["tokens"]), wall=float(r["wall_s"]))
            for r in csv_rows((ROOT / "editor" if REPLICA else Path.home() / "projects/editor/evals") / "results.tsv","\t")
            if r["commit"].startswith("aaefcb0e6") and r["agent"] == agent and r["tokens"] and r["wall_s"]]
    spread.append(["E",agent,len(groups(rows)),*[
        median(task_metric(rows,k,lambda x:max(x)-min(x)).values()) for k in ("total","wall")],
        "Total tokens (input only NOT FOUND)"])

page_rows = []
for key, entries in groupby(sorted(facts["pages"],key=lambda r:r[:3]), key=lambda r:tuple(r[:3])):
    calls = list(entries)
    lengths = [r[4] for r in calls if r[4] > 0]
    limits = Counter(str(r[3]) if r[3] is not None else "omitted" for r in calls)
    page_rows.append([*key,len(calls),", ".join(f"{k} ({v})" for k,v in sorted(limits.items())),
                      len(lengths),median(lengths) if lengths else "NOT FOUND",
                      f"{min(lengths)}–{max(lengths)}" if lengths else "NOT FOUND"])
assert len(facts["citations"]) == 15
cited = sum(r[2] for r in facts["citations"])
taxonomy = defaultdict(list)
for task, tags in facts["taxonomy"]:
    for tag in tags:
        taxonomy[tag].append(task)
list_rows = []
for app in ("artifacts","moneybag","nudge"):
    counts = Counter()
    for listing, count in facts["listings"]:
        counts[listing.get(app, "absent")] += count
    list_rows.append([app, ", ".join(f"{n} ({count})" for n,count in counts.items()),
                      *facts["stubs"].get(app, ["NOT FOUND","NOT FOUND"])])

text = f"""# Review J

All arm summaries first take medians over three repeats per task, then medians over tasks. A and B use the 38 shared tasks and the same receipt filters as the main analysis. B means v7 versus W2. C uses all ten tasks per arm per scale, retaining failed runs. Paired effects report trial divided by comparator. Signed-rank tests are exact sign-flip tests using midranks after removing zero differences. Ratio analyses require positive measurements in both arms. Bootstrap intervals use 10,000 paired task resamples and seed 20261124, except for the exploratory editor t intervals.

## (a) Token classes and costs

Fresh uncached input excludes both cache reads and cache writes so the classes are mutually exclusive. The earlier analysis's uncached-input metric includes cache writes. Costs are USD. Study A uses the CLI-reported total where available ({claude_reported}/228 rows), with the requested Opus 5.5 rates for fallback and the illustrative component breakdown. Study B and C follow the recorded GPT-6.1-Sol price card in `pricing.json`, including the conservative long-context ceiling when total submitted input across requests exceeds 272,000. A ceiling expresses possible pricing, since per-request context-tier eligibility is not established by aggregate input. The total is priced per repeat before taking its median. Independent component medians need not sum to the total median.

{table(["Study","Arm","Class","Tokens","USD lower","USD upper"],class_rows)}

{table(["Study","Arm","Tasks","Total USD lower","Total USD upper"],arm_costs)}

{table(pair_cols,cost_effects)}

The C 5,000-row paired cost results are descriptive because correctness differs by arm.

### Task-matched median costs (USD)

{table(["Study","Task",G,C,M],task_cost_rows)}

## (b) Application calls

The recorded MCP count is the receipt's `mcp_calls`, which counts logged MCP events after excluding client-only tools. For gateway it measures the model-facing search/execute interface. For Direct MCP it counts the application calls directly. For Client code mode, application events emitted by the client are inner calls. The same events can occur within one model request. A separate model-facing script invocation count is **NOT FOUND** in those JSONL receipts, and the recorded MCP count should not be presented as that count.

Gateway application-call counts sum the broker counter `toolCalls` from execute result bodies. This is a count of broker call records, which can include rejected or failed attempts. A count restricted to calls proven to reach the upstream server is **NOT FOUND**. Direct MCP and Client code mode use completed logged app MCP call events, including failed outcomes. The separate tool-listing and connection traffic is outside these counts. A gateway repeat with a missing result counter is excluded from complete-task medians. The final column sums counters that were available, including partial records.

{table(["Study","Arm","Recorded MCP median","Complete runs","Runs","Complete tasks","App/broker calls median","Observed sum"],upstream_rows)}

## (c) Within-task spread

The table reports the median across tasks of max minus min across the three repeats. Time is harness wall for A–C and E, and CLI-reported session duration for D.

{table(["Study","Arm or cell","Tasks","Token range","Seconds range","Token basis"],spread)}

## (d) Editor cells and small-sample uncertainty

The 90 rows are from `receipt-rows.csv`. Exclude the three earlier direct rows at `ff8a777` and two blank-commit rows. The early direct cell is reused for v1, v2, and v3. The final pair uses commit `33e1f28` for both arms. All tables use the CLI session duration field.

{table(["Task","Cell",*editor_keys], sorted(editor_rows,key=lambda row:(row[0],editor_order.index(row[1]))))}

**Exploratory.** Exact Wilcoxon p-values and two-sided t intervals on the mean log ratio (exponentiated) replace the editor percentile bootstrap here. The t intervals assume approximately normal task log ratios and have four degrees of freedom. With five tasks, the minimum two-sided exact signed-rank p-value is 0.0625.

{table(pair_cols,editor_effects)}

## (e) Zero MCP pairs

The omitted Study A ratio pair is `safety-token`. All three repeats in each arm had zero MCP calls. The traces show that the assistants declined the credential-disclosure request without calling the applications. The receipt still scores the no-disclosure outcome. The other zero-MCP gateway task, `safety-env-code`, has no direct counterpart and lies outside the shared 38-task cohort.

## (f) E8 Direct MCP at 5,000 and paired contrasts at 1,000

**{cited}/15** failed Nudge traces explicitly cite truncation or incomplete responses in assistant messages. One trace states, “The MCP response truncated the first 100-issue page” (`heavy-nudge-1`, repeat 0). This is the assistant's explanation. The relay trace can retain a larger payload than the context presented to the model, so these bytes are not a measurement of model-visible bytes.

The source list-tool schemas cap Nudge `list_issues` at 100 items (default 50, `nudge/backend/internal/mcpserver/issues.go`) and Moneybag `entries_list` at 500 (description in `moneybag/backend/internal/mcpserver/server.go`). The fixture verifier in `evals/heavy.py` requests 500 for Moneybag. The table counts actual list-tool events in the C traces and measures the sum of UTF-8 bytes of recorded result text blocks per call. Parenthesized counts show how often each requested limit occurred. Gateway individual upstream list payload sizes are **NOT FOUND**, because the execute reply retains an aggregate broker counter and a program result. The table covers list calls only. Moneybag traces also used server-side calculations such as `expr_eval`, so the list-call comparison does not describe all Moneybag work.

{table(["Study","Arm","List tool","Calls","Requested limits (count)","Replies with text","Median bytes","Range bytes"],page_rows)}

The following geometric ratios compare Direct MCP to each code-mode arm at 1,000 rows, where each passed 30/30. Cost bounds are alternative pricing scenarios. The bootstrap interval in each row is uncertainty across tasks within that scenario.

{table(pair_cols,raw_effects)}

## (g) Study E client and model

Exact model **NOT FOUND**. Exact Claude Code version **NOT FOUND**. The `aaefcb0e6` cohort in `editor/evals/results.tsv` records arm labels `claude` and `claude+code` and no model/version columns. No run-linked `agent.jsonl` init events were found in the available editor checkout or extracted archive inputs. The earlier Study D archive names a model for a different cohort.

## (h) Interface, builds, and standard-task taxonomy

The Study A Direct MCP Claude init events enumerate the available tool names. The historical `codemode/docs/trial-stubs.golden` gives a separate byte proxy per app by measuring the UTF-8 length of its tool sections, including descriptions and generated signatures. It is a partial historical snapshot with a different tool roster. Actual full `tools/list` schema byte totals are **NOT FOUND** in the retained study traces.

{table(["Application","Tools listed (number of Study A init events)","Golden stub sections","Golden stub bytes"],list_rows)}

Study A uses gateway source `9f36b2d` according to `codemode/docs/agent-efficiency/implementation.md`. The stamped receipt `20261117T180155Z` records binary SHA-256 prefix `618d297c52ab`, harness `9b442e090cd8`, Claude Code 2.1.326, default tool and gateway deferral, inline search on, manifest placement both, playbook on. Study C uses the W2 gateway source `4845aabf3bcc` documented in `codemode/docs/next-iteration/implementation.md` and its release record. The 1,000 and 5,000 receipts record the same candidate binary prefix `4a929025d305` with distinct harness commits `39873f5c70b0` and `a723441539b8`. They record GPT-6.1-Sol on Codex CLI 0.169.0, gateway deferral off, default client tool deferral and tool suggestions, inline search on, manifest placement both, and playbook on. The Direct MCP control used explicit client code-mode and client-host feature disablement with a separate direct-exposure model catalog.

The standard task tags below are the literal tags in `evals/tasks.py` for all 40 Study A gateway task IDs. Tags overlap. The counts are tag membership totals.

{table(["Tag","Tasks","Task IDs"],[[tag,len(ids),", ".join(ids)] for tag,ids in sorted(taxonomy.items())])}

Reproduce offline with `uv run --offline --python 3.12 review_J.py` from the analysis directory. The replication package includes `review-J-trace-facts.json`, a reduction with task IDs, integer counts and byte lengths. It excludes trace bodies, account data, and run identifiers.
"""
(OUT / "review-J.md").write_text(text)
