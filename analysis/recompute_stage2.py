# /// script
# dependencies = []
# ///
"""Recompute the Stage 2 estimates and tables from the public receipt projection."""
import argparse
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals"))
from stage2_analysis import analyze
from stage2_receipts import bounds, normalize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", default=ROOT / "results/stage2-analysis")
    output = parser.parse_args().output
    source = ROOT / "results/stage2-measured-hints"
    design = json.loads((source / "design.json").read_text())
    records = [json.loads(line) for line in (source / "receipts.jsonl").read_text().splitlines()]
    blocks = design["manifest"]["blocks"]
    expected = {(b["slot"], arm): b for b in blocks for arm in b["arms"]}
    missing = {b["slot"]: b["reasons_by_arm"] for b in design["missing_slots"]}
    counts = Counter()
    seen, receipts = set(), []
    for row in records:
        key = row["slot"], row["arm"]
        if key in seen or any(row[field] != expected[key][field] for field in ("cell", "pack", "task", "wave")):
            raise ValueError(f"duplicate or misbound receipt {key}")
        seen.add(key)
        if row["selected"] != (row["slot"] not in missing) or row.get("exclusion_reason") != missing.get(row["slot"]):
            raise ValueError(f"inconsistent selection {key}")
        counts[row["selected"]] += 1
        normalized = normalize(row, row["journal"])
        if any(normalized[key] != row[key] for key in ("tokens", "cost_usd")):
            raise ValueError(f"inconsistent accounting {row['slot'], row['arm']}")
        if row["selected"]:
            receipts.append(normalized)
    selected_keys = {key for key in seen if key[0] not in missing}
    if counts != {True: 987, False: 2} or selected_keys != {key for key in expected if key[0] not in missing}:
        raise ValueError("unexpected Stage 2 coverage")
    limits = {cell: {k: Decimal(str(v)) for k, v in row.items()} for cell, row in bounds().items()}
    report = analyze(design["manifest"], receipts, limits, upstream={
        "attempt_versions": {(slot, arm): version for slot, arm, version in design["attempt_versions"]},
        "first_slot": design["first_slot"],
        "legacy_versions": design["legacy_versions"],
    })
    output.mkdir(parents=True, exist_ok=True)
    report.update(missing_slots=design["missing_slots"], exclusions=design["exclusions"])
    (output / "estimates.json").write_text(json.dumps(report, indent=2) + "\n")
    subprocess.run([sys.executable, str(ROOT / "analysis/render_stage2.py"), str(output)], check=True)


if __name__ == "__main__":
    main()
