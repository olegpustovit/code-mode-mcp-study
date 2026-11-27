# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["matplotlib==3.10.3", "numpy==2.2.6"]
# ///
"""Render the paper figures from the offline analysis tables."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import geometric_mean, median

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Patch
from matplotlib.ticker import PercentFormatter
import numpy as np

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "out")
ROOT = parser.parse_args().out
OUT = ROOT / "paper-figures"
OUT.mkdir(exist_ok=True)
WIDTH = 17 / 2.54
GATEWAY = "Gateway code mode"
CLIENT = "Client code mode"
DIRECT = "Direct MCP"
COLORS = ("#0072B2", "#D55E00", "#555555", "#E69F00")
MARKERS = ("o", "s", "^", "D", "P")
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 8.5, "axes.labelsize": 9,
    "axes.spines.top": False, "axes.spines.right": False,
    "svg.fonttype": "none", "svg.hashsalt": "paper-figures",
})

def read(name):
    with (ROOT / (name + ".csv")).open(newline="") as file:
        return list(csv.DictReader(file))

values = defaultdict(dict)
for row in read("task-medians"):
    if row["median"]:
        values[row["study"], row["arm"], row["metric"]][row["task"]] = float(row["median"])

def save(fig, number):
    fig.savefig(OUT / f"figure-{number}.svg", metadata={"Date": None, "Creator": "Matplotlib"})
    fig.savefig(OUT / f"figure-{number}.png", dpi=300, metadata={"Software": "Matplotlib"})
    plt.close(fig)

def panel(ax, letter):
    ax.text(.025, .975, f"({letter})", transform=ax.transAxes, va="top", fontweight="bold", zorder=9)

fig, ax = plt.subplots(figsize=(WIDTH, 4.75))
fig.subplots_adjust(left=.015, right=.985, bottom=.02, top=.98)
ax.set(xlim=(0, 1), ylim=(0, 1))
ax.axis("off")

def box(x, y, w, h, label, shade="#F4F6F7"):
    ax.add_patch(FancyBboxPatch((x-w/2, y-h/2), w, h, boxstyle="round,pad=0.006,rounding_size=.009",
                                edgecolor="#363636", linewidth=.8, facecolor=shade))
    ax.text(x, y, label, ha="center", va="center", linespacing=1.22)

def arrow(x, top, bottom):
    ax.annotate("", (x, bottom), (x, top), arrowprops=dict(arrowstyle="-|>", color=".25", lw=.85))

ax.text(.257, .97, GATEWAY, ha="center", va="center", fontweight="bold", fontsize=9)
ax.text(.752, .97, DIRECT, ha="center", va="center", fontweight="bold", fontsize=9)
ax.text(.752, .571, CLIENT, ha="center", va="center", fontweight="bold", fontsize=9)
left = [
    (.885, .074, "Agent (client)"),
    (.761, .074, "MCP: search / execute"),
    (.637, .074, "Gateway"),
    (.485, .128, "Worker\nPython interpreter\nNo network, files, or credentials"),
    (.298, .128, "Broker\nSchema check and tool policy\nCredentials and audit log"),
    (.133, .074, "Artifacts · Moneybag · Nudge"),
]
for y, h, label in left:
    box(.257, y, .437, h, label)
for (y, h, _), (next_y, next_h, _) in zip(left, left[1:]):
    arrow(.257, y-h/2-.007, next_y+next_h/2+.007)

for steps in [
    [(.885, .074, "Agent"), (.708, .108, "Three application MCP servers\nArtifacts · Moneybag · Nudge")],
    [(.487, .074, "Agent"), (.324, .074, "Client’s own script runtime"),
     (.133, .108, "Three application MCP servers\nArtifacts · Moneybag · Nudge")],
]:
    for y, h, label in steps:
        box(.752, y, .437, h, label)
    for (y, h, _), (next_y, next_h, _) in zip(steps, steps[1:]):
        arrow(.752, y-h/2-.007, next_y+next_h/2+.007)
box(.50, .030, .932, .044, "Grader compares final application state or answer with the fixture", "#E6EDF2")
save(fig, 1)

fig, axes = plt.subplots(1, 2, sharey=True, figsize=(WIDTH, 3.05))
fig.subplots_adjust(left=.14, right=.975, top=.96, bottom=.24, wspace=.10)
all_points = []
for ax, letter, study, baseline, gateway, client in [
    (axes[0], "a", "Claude shared", "Direct MCP", "Gateway", "Claude Code"),
    (axes[1], "b", "Codex shared", "Native host", "v7", "Codex"),
]:
    a, b = [values[study, arm, "uncached"] for arm in (baseline, gateway)]
    assert set(a) == set(b) and len(a) == 38
    tasks = sorted(a)
    for task in tasks:
        ax.plot([0, 1], [a[task], b[task]], color=".60", alpha=.55, linewidth=.65)
    for x, data, j in [(0, a, 2 if letter == "a" else 1), (1, b, 0)]:
        points = [data[t] for t in tasks]
        all_points.extend(points)
        ax.scatter([x]*len(points), points, marker=MARKERS[j], color=COLORS[j], s=16,
                   edgecolor="black", linewidth=.25, zorder=3)
    ax.set(xticks=[0, 1], xticklabels=[DIRECT if letter == "a" else CLIENT, GATEWAY],
           xlabel=client, xlim=(-.32, 1.32), yscale="log")
    panel(ax, letter)
axes[0].set(ylim=(min(all_points)*.81, max(all_points)*1.25), ylabel="Uncached input tokens per task")
save(fig, 2)

fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 3.45))
fig.subplots_adjust(left=.12, right=.975, bottom=.24, top=.79, wspace=.35)
counts = {(row["study"], row["arm"]): f'{row["correct"]}/{row["attempts"]}'
          for row in read("pass-counts") if row["category"] == "all"}
app_calls = defaultdict(list)
for study, arm, task, _, complete, _ in json.loads((ROOT / "review-J-trace-facts.json").read_text())["calls"]:
    if study in {"C 1000", "C 5000"}:
        app_calls[study, arm, task].append(complete)
for index, (arm, label) in enumerate(zip(("codemode", "host", "raw"), (GATEWAY, CLIENT, DIRECT))):
    style = dict(color=COLORS[index], marker=MARKERS[index])
    for group, scale in enumerate((1000, 5000)):
        study = f"E8 {scale}"
        x = group+(index-1)*.30
        lows = values[study, arm, "cost_low"]
        highs = values[study, arm, "cost_high"]
        assert lows.keys() == highs.keys() and len(lows) == 10
        jitter = np.linspace(-.066, .066, 10)
        cost = np.array([(lows[t], highs[t]) for t in sorted(lows)])
        if label == DIRECT:
            axes[0].vlines(x+jitter, cost[:, 0], cost[:, 1], color=style["color"], alpha=.22, linewidth=.7)
        axes[0].scatter(x+jitter, np.sqrt(cost.prod(axis=1)), s=11, alpha=.24, **style)
        low, high = np.median(cost, axis=0)
        mid = np.sqrt(low*high)
        axes[0].errorbar(x, mid, yerr=[[mid-low], [high-mid]], capsize=3,
                         markersize=5.5, linewidth=1.1, zorder=4, **style)
        repeats = [app_calls[f"C {scale}", label, task] for task in sorted(lows)]
        assert all(len(v) == 3 and None not in v for v in repeats)
        calls = [median(v) for v in repeats]
        axes[1].scatter(x+jitter, calls, s=11, alpha=.24, **style)
        axes[1].scatter(x, median(calls), s=32, zorder=4, **style)
        if label != CLIENT:
            model_median = median(values[study, arm, "mcp_calls"].values())
            axes[1].scatter(x, model_median, facecolors="none", edgecolors=COLORS[index],
                            marker=MARKERS[index], linewidths=1.1, s=70, zorder=5)
        for ax in axes:
            ax.text(x, -.09, counts[study, arm], transform=ax.get_xaxis_transform(),
                    ha="center", va="top", fontsize=8)
    axes[0].plot([], [], linestyle="none", label=label, **style)
for ax, letter, label in zip(axes, "ab", ("Estimated cost per task (USD)", "Application or broker calls per task")):
    ax.set(xticks=[0, 1], xticklabels=["1,000", "5,000†"], xlim=(-.45, 1.45),
           yscale="log", ylabel=label)
    ax.tick_params(axis="x", pad=22)
    panel(ax, letter)
axes[1].set_yticks([2, 5, 10, 20, 50], labels=["2", "5", "10", "20", "50"])
fig.supxlabel("Rows per application", y=.015, fontsize=9)
handles, labels = axes[0].get_legend_handles_labels()
fig.legend(handles, labels, ncol=3, frameon=False, loc="upper center", bbox_to_anchor=(.5,.98))
axes[1].legend(handles=[
    Line2D([], [], marker="o", color=".25", linestyle="none", label="Application / broker"),
    Line2D([], [], marker="o", markerfacecolor="none", color=".25",
           linestyle="none", label="Model-facing MCP"),
], loc="lower center", bbox_to_anchor=(.5, 1.015), fontsize=8,
               ncol=2, frameon=False, columnspacing=.7, handletextpad=.35, borderaxespad=0)
save(fig, 3)

fig, ax = plt.subplots(figsize=(WIDTH, 3.15))
fig.subplots_adjust(left=.13, right=.98, bottom=.16, top=.79)
for index, (metric, label) in enumerate([
    ("turns", "Turns"), ("splice_calls", "Editor calls"), ("duration_s", "Session duration"),
    ("cost_usd", "Estimated cost"),
]):
    for filled, trial, control, offset in [(False, "code", "direct", -.16), (True, "final", "direct_final", .16)]:
        a, b = [values["Splice 0.2", arm, metric] for arm in (trial, control)]
        assert a.keys() == b.keys() and len(a) == 5
        ratios = [a[task]/b[task] for task in sorted(a)]
        for j, (ratio, shift) in enumerate(zip(ratios, np.linspace(-.10, .10, 5))):
            ax.scatter(index+offset+shift, ratio, marker=("o", "s", "^", "v", "P")[j], s=22,
                       facecolor=COLORS[0] if filled else "white", edgecolor="#323232", linewidth=.8, zorder=3)
        center = geometric_mean(ratios)
        ax.plot([index+offset-.113, index+offset+.113], [center, center],
                color=COLORS[2 if not filled else 0], linewidth=1.7, zorder=2)
ax.axhline(1, color=".4", linestyle=":", linewidth=1)
ax.set(xticks=range(4), xticklabels=["Turns", "Editor calls", "Session duration", "Estimated cost"],
       xlim=(-.48, 3.48), yscale="log", ylabel="Code mode / Direct MCP")
for text, face in [("All-declarations variant", "white"), ("Final paired round", COLORS[0])]:
    ax.scatter([], [], facecolor=face, edgecolor="#323232", label=text)
ax.plot([], [], color=".3", linewidth=1.7, label="Geometric mean")
ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(.5, 1.04), frameon=False)
save(fig, 4)

fig, ax = plt.subplots(figsize=(WIDTH, 2.35))
fig.subplots_adjust(left=.28, right=.955, top=.78, bottom=.23)
groups = [("Claude gateway", "Claude Code"), ("v7", "Codex"), ("E5 pinned", "Codex, earlier interface")]
styles = [
    ("discovery", "Lookup only", COLORS[0], "//"),
    ("probe", "Probe", COLORS[3], ".."),
    ("work", "Work", "#DDDDDD", ""),
    ("error", "Error", COLORS[1], "xx"),
]
outcomes = {(r["arm"], r["outcome"]): int(r["count"]) for r in read("execute-outcomes")}
count_table = []
for i, (key, label) in enumerate(groups):
    ns = [outcomes[key, outcome] for outcome, *_ in styles]
    count_table.append([label, *map(str, ns), str(sum(ns))])
    left_edge = 0
    for n, (_, _, color, hatch) in zip(ns, styles):
        width = n / sum(ns)
        ax.barh(i, width, left=left_edge, height=.56, color=color, hatch=hatch, edgecolor="#252525", linewidth=.55)
        left_edge += width
ax.set(yticks=range(3), yticklabels=[label for _, label in groups], xlim=(0, 1),
       xlabel="Share of executes")
ax.invert_yaxis()
ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
fig.legend(handles=[Patch(facecolor=color, hatch=hatch, edgecolor="#252525", label=label)
                    for _, label, color, hatch in styles],
           loc="upper center", bbox_to_anchor=(.60, .99), ncol=4, frameon=False)
save(fig, 5)

(OUT / "figure-notes.md").write_text(
    "# Figure notes\n\n"
    "**Figure 2.** Each line pairs one of 38 tasks between the two arms in its panel. Points are medians over three attempts.\n\n"
    "**Figure 3.** Small points show task medians and large markers summarize them across tasks. "
    "Vertical Direct MCP cost ranges show the lower and upper API-equivalent estimates under short- and possible long-context pricing. "
    "In panel b, gateway values count broker attempts, including failures or rejections. "
    "Client code mode and Direct MCP count logged application events. Hollow outlines show model-facing MCP medians where recorded. "
    "For Direct MCP, the two layers coincide. The model-facing count for Client code mode was not recorded. "
    "Counts below each group show correct attempts by arm. † Correctness differs at 5,000 rows per application.\n\n"
    "**Figure 4.** Shapes identify the five tasks. Horizontal bars show geometric means of the code-mode to Direct MCP ratios. "
    "Each variant uses its corresponding direct comparator.\n\n"
    "**Figure 5.** Failed executes are counted in Error.\n\n"
    "| Cohort | Lookup only | Probe | Work | Error | Total |\n"
    "| --- | --- | --- | --- | --- | --- |\n"
    + "".join("| " + " | ".join(row) + " |\n" for row in count_table)
)
