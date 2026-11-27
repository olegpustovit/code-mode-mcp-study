# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["matplotlib==3.10.3", "numpy==2.2.6"]
# ///
"""Render the two journal figures from the frozen Stage 2 analysis."""
import json
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch

OUTPUT = Path(__file__).resolve().parent
ROOT = OUTPUT.parents[1]
DATA = ROOT / "results/stage2-analysis"
if not DATA.is_dir():
    DATA = ROOT / "analysis/stage2-analysis"

WIDTH = 17 / 2.54
BLUE = "#0072B2"
INK = "#222222"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 8,
    "text.color": INK,
    "axes.labelcolor": INK,
    "axes.edgecolor": INK,
    "svg.hashsalt": "codemode-paper-v4",
    "svg.fonttype": "path",
})


def save(fig, name):
    svg = OUTPUT / f"{name}.svg"
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text(re.sub(r"<!DOCTYPE[^>]*>\n", "", svg.read_text(), count=1))
    fig.savefig(OUTPUT / f"{name}.png", dpi=300)
    plt.close(fig)


def draw_flow(coverage):
    total = coverage["total"]
    counts = tuple(total[key] for key in ("planned", "terminal", "selected"))
    assert counts == (990, 989, 987), counts

    fig = plt.figure(figsize=(WIDTH, 5.55))
    ax = fig.add_axes([0.02, 0.02, 0.96, 0.96], xlim=(0, 100), ylim=(0, 100))
    ax.set_axis_off()

    def box(x, y, width, height, heading, detail="", fill="#FFFFFF"):
        ax.add_patch(FancyBboxPatch(
            (x - width / 2, y - height / 2), width, height,
            boxstyle="round,pad=0,rounding_size=0.8",
            facecolor=fill, edgecolor="#555555", linewidth=0.65,
        ))
        ax.text(x, y + (height / 2 - 2.45 if detail else 0), heading,
                ha="center", va="center", fontsize=9, weight="semibold")
        if detail:
            ax.text(x, y - 1.3, detail, ha="center", va="center", linespacing=1.35)

    def arrow(x1, y1, x2, y2, *, decision=False):
        ax.annotate("", (x2, y2), (x1, y1), arrowprops={
            "arrowstyle": "-|>", "color": INK, "linewidth": 0.85,
            "linestyle": "--" if decision else "-", "mutation_scale": 7,
            "shrinkA": 0, "shrinkB": 0,
        })

    box(50, 95, 98, 9, "Task packs",
        "Held-out own-apps · GitHub · Stripe test mode · Exploratory scale")
    arrow(50, 90.5, 50, 88)
    box(50, 85.25, 98, 5.5, "Three waves · Arms matched by task and wave")
    for x in (17, 50, 83):
        arrow(x, 82.5, x, 79.5)

    box(17, 72, 32, 15, "Claude Opus", "Gateway code mode\nDirect MCP")
    box(50, 72, 32, 15, "Codex", "Gateway code mode (shared)\nClient code mode\nDirect MCP")
    box(83, 72, 32, 15, "Claude Sonnet", "Gateway code mode\nDirect MCP")
    for x in (17, 50, 83):
        arrow(x, 64.5, x, 61.5)

    box(50, 55, 98, 13, "Run each assignment",
        "Pinned surface check before each run\nFresh disposable gateway per gateway run")
    ax.text(50, 45.8, "Measurement", ha="center", va="center")
    for x in (24, 76):
        arrow(x, 48.5, x, 43)
    box(24, 39, 46, 8, "Independent deterministic graders", fill="#F3F3F3")
    box(76, 39, 46, 8, "Separate usage records", fill="#F3F3F3")
    for x in (24, 76):
        arrow(x, 35, x, 31)
    assigned, finished, selected = counts
    box(50, 26, 98, 10, "Reconciled run coverage",
        f"{assigned} assigned · {finished} finished · {selected} selected")
    for x in (24, 76):
        arrow(x, 21, x, 17)
    box(24, 11.5, 46, 11, "Confirmatory analysis",
        "Claude Opus and Codex · Three core packs")
    box(76, 11.5, 46, 11, "Exploratory analysis", "Scale and Sonnet runs")
    arrow(10, 6, 10, 3.7)
    arrow(37, 6, 37, 3.7, decision=True)
    ax.text(1, 1.5, "Correctness gate", ha="left", va="center")
    arrow(20, 1.5, 25, 1.5, decision=True)
    ax.text(26, 1.5, "Resource decision", ha="left", va="center")
    ax.text(76, 1.5, "Dashed arrows indicate decision inputs", ha="center", va="center")

    save(fig, "figure-1-flow")


def draw_ratios(estimates):
    labels = {
        ("claude-opus-5.5", "direct"): "Claude gateway code mode\nvs direct MCP",
        ("codex-gpt-6.1-sol", "raw"): "Codex gateway code mode\nvs direct MCP",
        ("codex-gpt-6.1-sol", "host"): "Codex gateway code mode\nvs client code mode",
    }
    rows = {(row["cell"], row["comparator"]): row for row in estimates["all"]}
    assert rows.keys() == labels.keys()

    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 2.55), sharey=True)
    fig.subplots_adjust(left=0.30, right=0.98, top=0.80, bottom=0.32, wspace=0.18)
    for ax, endpoint, heading in zip(
        axes, ("tokens", "cost_usd"), ("Non-cache-read input tokens", "Estimated cost"),
    ):
        ax.set_title(heading, fontsize=9, pad=8)
        ax.axvline(1, color="#595959", linestyle="--", linewidth=0.9)
        ax.set(xlim=(0.25, 1.07), ylim=(-0.55, 2.55),
               xticks=[0.25, 0.50, 0.75, 1], xticklabels=["0.25", "0.50", "0.75", "1"])
        ax.set_yticks([2, 1, 0], list(labels.values()), ha="right")
        ax.tick_params(axis="y", length=0, pad=8)
        ax.xaxis.grid(True, linewidth=0.5, color="#DDDDDD")
        ax.set_axisbelow(True)
        ax.spines[["top", "right", "left"]].set_visible(False)
        for y, key in zip([2, 1, 0], labels):
            row = rows[key]
            passed = row["correctness_gate"]
            primary = row["endpoints"][endpoint]["primary"]
            ratio = primary["ratio"]
            low, high = primary["ci95"]
            assert 0 < low <= ratio <= high
            color = BLUE if passed else INK
            ax.errorbar(
                ratio, y, xerr=[[ratio - low], [high - ratio]], fmt="o" if passed else "D",
                color=color, markerfacecolor=color if passed else "white",
                markersize=5, linewidth=1.15, capsize=3,
            )

    fig.text(0.64, 0.17, "Gateway-to-comparator ratio (95% interval)", ha="center")
    fig.legend(handles=[
        Line2D([], [], marker="o", linestyle="none", color=BLUE,
               markersize=5, label="Clears correctness gate"),
        Line2D([], [], marker="D", linestyle="none", color=INK,
               markerfacecolor="white", markersize=5, label="Correctness inconclusive"),
    ], loc="lower center", bbox_to_anchor=(0.64, 0.012), ncol=2, frameon=False)
    save(fig, "figure-2-resource-ratios")


if __name__ == "__main__":
    draw_flow(json.loads((DATA / "coverage.json").read_text()))
    draw_ratios(json.loads((DATA / "estimates.json").read_text()))
