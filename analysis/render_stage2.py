import sys
import csv
import json
from pathlib import Path

out = Path(sys.argv[1])
data = json.loads((out / "estimates.json").read_text())

def fmt(value):
    if value is None:
        return "—"
    if isinstance(value, float):
        return str(value)
    if isinstance(value, list):
        return "[" + ", ".join(map(fmt, value)) + "]"
    return str(value)

def table(name, fields, rows):
    rows = [[fmt(v) for v in row] for row in rows]
    with (out / (name + ".csv")).open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(fields)
        writer.writerows(rows)
    md = "\n".join("| " + " | ".join(row) + " |" for row in [fields, ["---"] * len(fields), *rows]) + "\n"
    (out / (name + ".md")).write_text(md)
    return md

correctness, efficiency, packs, tasks, eras, terms = [], [], [], [], [], []
def collect(kind, analysis, result, assigned=None):
    cell, comparator = result["cell"], result["comparator"]
    base = [kind, analysis, cell, comparator]
    counts = result["outcomes"]
    gateway, baseline = (result["passes"].get(arm, 0) for arm in ("gateway", "comparator"))
    groups = result["per_pack_correctness"]
    n = sum(group["assigned_per_arm"] for group in groups.values())
    size = sum(counts.values())
    win, loss, tie, unknown = (counts.get(key, 0) for key in ("gateway_win", "comparator_win", "tie", "unscorable"))
    correctness.append(base + [gateway, baseline, n, win, loss, tie, unknown, size, size-unknown, result["mean_pass_difference"], result["pass_difference_ci95"], result["worst_case_pass_difference_range"], result["correctness_lower"], result.get("correctness_gate")])
    for pack, group in groups.items():
        packs.append(base + [pack, "correctness", "—", group["tasks"], group["assigned_per_arm"], *group["passes"], *group["unknown"], None])
    for task in result["per_task_correctness"]:
        tasks.append(base + [task["pack"], task["task"], "correctness", "—", task["assigned_per_arm"], *task["passes"], *task["unknown"], None])
    for field, endpoint in result["endpoints"].items():
        for variant in ("primary", "both_pass", "failure_penalty", "adverse"):
            row = endpoint[variant]
            efficiency.append(base + [field, variant, n, row["tasks"], row["non_tied"], row["zero_medians"], endpoint["missing_pairs"], endpoint["imputed_runs"], endpoint["above_nominal"], endpoint["upper"], row["ratio"], row["ci95"], row["p"], endpoint.get("holm_p") if variant == "primary" else None, endpoint.get("efficiency_win") if variant == "primary" else None])
            for pack, group in row["per_pack"].items():
                packs.append(base + [pack, field, variant, group["tasks"], groups[pack]["assigned_per_arm"], None, None, None, None, group["ratio"]])
            for task in row["per_task"]:
                tasks.append(base + [task["pack"], task["task"], field, variant, None, task["gateway_median"], task["comparator_median"], None, None, task["difference"]])

for method in ("all", "drop_artifact_writes", "drop_previously_exercised_vendor"):
    for contrast in data[method]:
        collect("Confirmatory" if method == "all" else "Preregistered sensitivity", method, contrast)
for contrast in data["upstream_build_era"]["contrasts"]:
    cell, comparator = contrast["cell"], contrast["comparator"]
    for era in contrast["within_era"]:
        name = " / ".join(era["versions"].values())
        eras.append(["Exploratory", cell, comparator, name, era["assigned_pairs"], contrast["mixed_era_pairs"], contrast["unknown_era_pairs"]])
        collect("Exploratory", name, era["contrast"])
    for endpoint, fit in contrast["era_term"].items():
        for term in fit["terms"]:
            terms.append(["Exploratory", cell, comparator, endpoint, " / ".join(fit["reference"].values()), fit["intercept"], " / ".join(term["versions"].values()), term["pairs"], term["offset"]])

base = ["Status", "Analysis", "Client/model", "Comparator"]
cf = base + ["Gateway passes", "Comparator passes", "Assigned per arm", "Wins", "Losses", "Ties", "Unscorable", "Assigned tasks", "Scorable tasks", "Pass difference", "95% CI", "Worst-case range", "One-sided 95% lower bound", "Gate passes"]
ef = base + ["Endpoint", "Variant", "Assigned wave pairs", "Tasks", "Non-tied tasks", "Zero medians", "Missing pairs", "Imputed runs", "Above envelope", "Nominal envelope", "Ratio", "95% CI", "Exact p", "Holm p", "Efficiency win"]
primary_c = table("primary-correctness", cf, [r for r in correctness if r[0] == "Confirmatory"])
primary_e = table("primary-efficiency", ef, [r for r in efficiency if r[0] == "Confirmatory" and r[5] == "primary"])
table("sensitivity-correctness", cf, [r for r in correctness if r[0] == "Preregistered sensitivity"])
table("sensitivity-efficiency", ef, [r for r in efficiency if r[0] == "Preregistered sensitivity" or (r[0] == "Confirmatory" and r[5] != "primary")])
table("per-pack", base + ["Pack", "Endpoint", "Variant", "Tasks", "Assigned per arm", "Gateway passes", "Comparator passes", "Gateway unknown", "Comparator unknown", "Ratio"], packs)
table("per-task", base + ["Pack", "Task", "Endpoint", "Variant", "Assigned per arm", "Gateway passes or median", "Comparator passes or median", "Gateway unknown", "Comparator unknown", "Raw median difference"], tasks)
table("era-coverage", ["Status", "Client/model", "Comparator", "GitHub / Stripe build", "Assigned matched wave pairs", "Mixed-era pairs omitted (contrast total)", "Unknown-era pairs omitted (contrast total)"], eras)
table("era-terms", ["Status", "Client/model", "Comparator", "Endpoint", "Reference build", "Reference mean", "Build", "Wave pairs", "Offset"], terms)
table("era-correctness", cf, [r for r in correctness if r[0] == "Exploratory"])
table("era-efficiency", ef, [r for r in efficiency if r[0] == "Exploratory"])
