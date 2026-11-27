# /// script
# dependencies = []
# ///
"""Analyze normalized receipts against the frozen confirmatory assignment.

Each receipt supplies cell, pack, task, wave, arm, pass, usage_complete,
tokens, and cost_usd. Partial usage fields are lower bounds. Represent
external invalidation without a valid replacement by omitting its rows.
"""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal
from fractions import Fraction
from itertools import groupby
from math import comb, exp, log
import json
from pathlib import Path
from random import Random
from statistics import mean, median

CONFIRMATORY = {"heldout", "github", "stripe"}
COMPARISONS = (("claude-opus-5.5", "direct"), ("codex-gpt-6.1-sol", "raw"),
               ("codex-gpt-6.1-sol", "host"))
DROP = {"heldout-priority-doc", "heldout-extrema-doc"}
ENDPOINTS = {"tokens": Decimal(1), "cost_usd": Decimal("0.000000001")}
FIELDS = ("cell", "pack", "task", "wave", "arm")
SEED = 20261124


def loss_bound(losses, sizes):
    n = sum(sizes)
    if losses >= n:
        return 1.
    if losses == n - 1:
        # Minimize the product of probabilities at a simplex vertex.
        # The smallest stratum can carry the entire deficit at the optimum.
        size = min(sizes)
        return 1 - size / n * (1 - 0.95 ** (1 / size))
    # Hoeffding's binomial comparison gives the supremum for k <= n*q-1.
    # Equality is attained by setting every stratum probability to q.
    # https://repository.lib.ncsu.edu/bitstream/1840.4/2268/1/ISMS_1955_128.pdf
    def tail(q):
        return sum(comb(n, j) * q ** j * (1 - q) ** (n - j) for j in range(losses + 1))
    low, high = (losses + 1) / n, 1.
    if tail(low) < 0.05:
        raise ValueError("binomial comparison does not cover this inversion")
    for _ in range(55):
        middle = (low + high) / 2
        if tail(middle) >= 0.05:
            low = middle
        else:
            high = middle
    return high


def bootstrap(data, transform):
    if not data:
        return None, None
    strata = defaultdict(list)
    for pack, value in data:
        strata[pack].append(value)
    rng = Random(SEED)
    draws = []
    # Draw each stratum as a single sample, retaining paired task metrics.
    for _ in range(10000):
        sample = [value for group in strata.values() for value in rng.choices(group, k=len(group))]
        draws.append(transform(mean(sample)))
    draws.sort()
    return transform(mean(value for _, value in data)), [draws[249], draws[9749]]


def signed_rank(ratios):
    ordered = sorted((max(r, 1 / r), r < 1) for r in ratios if r != 1)
    counts = Counter({0: 1})
    observed = offset = 0
    for _, group in groupby(ordered, key=lambda pair: pair[0]):
        tied = list(group)
        rank = 2 * offset + len(tied) + 1
        offset += len(tied)
        for _, favorable in tied:
            counts.update({score + rank: count for score, count in counts.items()})
            observed += rank * favorable
    return sum(count for score, count in counts.items() if score >= observed) / 2 ** offset, offset


def summarize(pairs, increment, missing):
    zeros = sum(value == 0 for _, _, lhs, rhs in pairs for value in (lhs, rhs))
    shift = increment if zeros else Decimal(0)
    ratios = [Fraction(lhs + shift) / Fraction(rhs + shift) for _, _, lhs, rhs in pairs]
    p, non_tied = signed_rank(ratios)
    estimate, interval = bootstrap([(row[0], log(ratio)) for row, ratio in zip(pairs, ratios)], exp)
    return {"p": 1. if missing else p, "non_tied": non_tied, "tasks": len(pairs),
            "zero_medians": zeros, "ratio": estimate, "ci95": interval,
            "per_pack": {pack: {"tasks": len(values), "ratio": exp(mean(values))}
                         for pack in sorted({row[0] for row in pairs})
                         if (values := [log(ratio) for row, ratio in zip(pairs, ratios) if row[0] == pack])},
            "per_task": [{"pack": pack, "task": task, "gateway_median": str(lhs),
                          "comparator_median": str(rhs), "difference": str(lhs - rhs)}
                         for pack, task, lhs, rhs in pairs]}


def contrast(rows, tasks, cell, comparator, bounds, era_waves=None):
    correctness = []
    outcomes = Counter()
    passes = Counter()
    deltas = []
    losses = 0
    adverse_differences = []
    sources = {}
    for pack, task in tasks:
        pairs = [[rows.get((cell, pack, task, wave, arm), {})
                  for arm in ("codemode", comparator)] for wave in ((1, 2, 3) if era_waves is None else era_waves[pack, task])]
        assigned = len(pairs)
        sources[pack, task] = pairs
        counts = [sum(pair[i].get("pass") is True for pair in pairs) for i in (0, 1)]
        unknown = [sum(pair[i].get("pass") is None for pair in pairs) for i in (0, 1)]
        passes.update(dict(zip(("gateway", "comparator"), counts)))
        correctness.append({"pack": pack, "task": task, "passes": counts, "unknown": unknown, "assigned_per_arm": assigned})
        delta = counts[0] - counts[1]
        losses += bool(any(unknown) or delta < 0)
        adverse_differences.append(((delta - unknown[1]) / assigned, (delta + unknown[0]) / assigned))
        outcomes["unscorable" if any(unknown) else "gateway_win" if delta > 0 else
                 "comparator_win" if delta < 0 else "tie"] += 1
        if not any(unknown):
            deltas.append((pack, delta / assigned))
    mean_difference, difference_interval = bootstrap(deltas, float)
    lower = -loss_bound(losses, list(Counter(pack for pack, _ in tasks).values()))
    result = {"cell": cell, "comparator": comparator, "outcomes": dict(outcomes), "passes": dict(passes),
              "correctness_lower": lower, "correctness_gate": lower > -0.10,
              "mean_pass_difference": mean_difference, "pass_difference_ci95": difference_interval,
              "worst_case_pass_difference_range": [mean(values) for values in zip(*adverse_differences)],
              "per_task_correctness": correctness,
              "per_pack_correctness": {
                  pack: {"tasks": len(group), "assigned_per_arm": sum(row["assigned_per_arm"] for row in group),
                         "passes": [sum(row["passes"][i] for row in group) for i in range(2)],
                         "unknown": [sum(row["unknown"][i] for row in group) for i in range(2)]}
                  for pack, group_iter in groupby(correctness, key=lambda row: row["pack"])
                  if (group := list(group_iter))
              }, "endpoints": {}}
    for field, increment in ENDPOINTS.items():
        values = defaultdict(list)
        for (pack, _), pairs in sources.items():
            values[pack] += [row[field] for pair in pairs for row in pair if field in row and row["usage_complete"]]
        upper = bounds[cell][field]
        summaries = defaultdict(list)
        missing = imputed = above_nominal = 0
        for (pack, task), pairs in sources.items():
            task_values = [row[field] for pair in pairs for row in pair if field in row and row["usage_complete"] and row[field] > 0]
            ceiling = max(task_values or [v for v in values[pack] if v > 0] or [upper])
            arms = defaultdict(lambda: ([], []))
            for pair in pairs:
                if not all(pair):
                    missing += 1
                    continue
                for i, row in enumerate(pair):
                    partial = row.get(field, Decimal(0))
                    incomplete = not row["usage_complete"] and not row.get("no_dispatch")
                    if not incomplete and field not in row and not row.get("no_dispatch"):
                        raise ValueError(f"completed receipt lacks {field}")
                    above_nominal += partial > upper
                    value = max(partial, ceiling) if incomplete else partial
                    imputed += incomplete
                    arms["primary"][i].append(value)
                    arms["failure_penalty"][i].append(value if row["pass"] else max(value, ceiling))
                    arms["adverse"][i].append((max(upper, partial) if i == 0 else partial) if incomplete else value)
                    if all(item["pass"] for item in pair):
                        arms["both_pass"][i].append(value)
            for variant, (lhs, rhs) in arms.items():
                summaries[variant].append((pack, task, median(lhs), median(rhs)))
        result["endpoints"][field] = {
            variant: summarize(summaries[variant], increment, missing)
            for variant in ("primary", "both_pass", "failure_penalty", "adverse")
        } | {"missing_pairs": missing, "imputed_runs": imputed, "above_nominal": above_nominal, "upper": str(upper)}
    return result


def upstream_sensitivity(manifest, rows, bounds, attempt_versions, first_slot, legacy_versions):
    """Use a joint GitHub/Stripe era because both sources are mounted in every third-party arm."""
    from stage2_binding import UPSTREAM_ROUTES

    def era(versions):
        return tuple(versions[route] for route in UPSTREAM_ROUTES)

    legacy_era = era(legacy_versions)
    results = []
    for cell, comparator in COMPARISONS:
        waves = defaultdict(lambda: defaultdict(list))
        paired = defaultdict(lambda: defaultdict(list))
        mixed = unknown = 0
        for block in manifest["blocks"]:
            pack, task, wave, slot = (block[key] for key in ("pack", "task", "wave", "slot"))
            if block["cell"] != cell or pack not in {"github", "stripe"} or comparator not in block["arms"]:
                continue
            arms = ("codemode", comparator)
            versions = [attempt_versions.get((slot, arm)) for arm in arms]
            if slot < first_slot:
                build = legacy_era
            elif not all(versions):
                unknown += 1
                continue
            elif era(versions[0]) != era(versions[1]):
                mixed += 1
                continue
            else:
                build = era(versions[0])
            waves[build][pack, task].append(wave)
            lhs, rhs = (rows.get((cell, pack, task, wave, arm), {}) for arm in arms)
            if lhs.get("pass") is not None and rhs.get("pass") is not None:
                paired["pass_difference"][build].append(int(lhs["pass"]) - int(rhs["pass"]))
            for field, increment in ENDPOINTS.items():
                if all(row.get("usage_complete") and field in row for row in (lhs, rhs)):
                    paired[f"log_{field}_ratio"][build].append(log((lhs[field] + increment) /
                                                                    (rhs[field] + increment)))

        # OLS on matched-arm differences with an intercept and treatment-coded era indicators.
        # The intercept and indicator coefficients are the reference mean and mean offsets.
        fits = {}
        for endpoint, samples in paired.items():
            reference = legacy_era if legacy_era in samples else min(samples)
            intercept = mean(samples[reference])
            fits[endpoint] = {
                "reference": dict(zip(UPSTREAM_ROUTES, reference)), "intercept": intercept,
                "terms": [{"versions": dict(zip(UPSTREAM_ROUTES, build)), "pairs": len(values),
                           "offset": mean(values) - intercept} for build, values in sorted(samples.items())],
            }
        within = []
        for build, task_waves in sorted(waves.items()):
            estimate = contrast(rows, sorted(task_waves), cell, comparator, bounds, task_waves)
            del estimate["correctness_gate"]
            within.append({"versions": dict(zip(UPSTREAM_ROUTES, build)),
                           "assigned_pairs": sum(map(len, task_waves.values())), "contrast": estimate})
        results.append({"cell": cell, "comparator": comparator, "mixed_era_pairs": mixed,
                        "unknown_era_pairs": unknown, "within_era": within, "era_term": fits})
    return {"exploratory": True, "pre_amendment_versions_inferred_from_pins": legacy_versions,
            "contrasts": results}


def analyze(manifest, receipts, bounds, *, upstream=None):
    scheduled = {tuple(block[field] for field in FIELDS[:-1]) + (arm,)
                 for block in manifest["blocks"] for arm in block["arms"]}
    rows = {}
    for receipt in receipts:
        key = tuple(receipt[field] for field in FIELDS)
        if key in rows or key not in scheduled:
            raise ValueError("duplicate or unassigned receipt")
        if receipt["pass"] is not None and type(receipt["pass"]) is not bool:
            raise ValueError("pass must be boolean or null")
        if type(receipt["usage_complete"]) is not bool:
            raise ValueError("usage_complete must be boolean")
        by_endpoint = {field: Decimal(str(receipt[field])) for field in ENDPOINTS if field in receipt}
        if any(not value.is_finite() or value < 0 for value in by_endpoint.values()):
            raise ValueError("usage must be finite and nonnegative")
        tokens = by_endpoint.get("tokens", Decimal(0))
        if tokens != tokens.to_integral_value():
            raise ValueError("token counts must be integers")
        if receipt.get("no_dispatch") and any(by_endpoint.values()):
            raise ValueError("an attempt without dispatch cannot have measured usage")
        rows[key] = receipt | by_endpoint
    analyses = {}
    for name, drop in (("all", set()), ("drop_artifact_writes", DROP),
                       ("drop_previously_exercised_vendor", {"heldout-vendor-contact"})):
        estimates = []
        for cell, comparator in COMPARISONS:
            tasks = sorted({(pack, task) for assigned_cell, pack, task, _, _ in scheduled
                            if assigned_cell == cell and pack in CONFIRMATORY and task not in drop})
            estimates.append(contrast(rows, tasks, cell, comparator, bounds))
        family = sorted((endpoint["primary"]["p"], i, field) for i, item in enumerate(estimates)
                        for field, endpoint in item["endpoints"].items())
        previous = 0.
        for index, (p, i, field) in enumerate(family):
            previous = max(previous, min(1., p * (len(family) - index)))
            item = estimates[i]
            endpoint = item["endpoints"][field]
            endpoint["holm_p"] = previous
            sensitivities = ["both_pass", "failure_penalty"] + (["adverse"] if endpoint["imputed_runs"] else [])
            endpoint["efficiency_win"] = (previous <= .05 and item["correctness_gate"] and
                                          all(endpoint[v]["ratio"] is not None and endpoint[v]["ratio"] < 1
                                              for v in sensitivities))
        analyses[name] = estimates
    decisions = {}
    for name, estimates in analyses.items():
        claude, codex_direct, codex_host = estimates
        decisions[name] = {
            hypothesis: all(item["endpoints"][field]["efficiency_win"] for item, field in components)
            for hypothesis, components in {
                "H2": ((claude, "tokens"), (codex_direct, "tokens")),
                "H3": ((claude, "cost_usd"), (codex_direct, "cost_usd")),
                "H4": ((codex_host, "tokens"), (codex_host, "cost_usd")),
            }.items()
        }
    report = analyses | {"decisions": decisions}
    if upstream is not None:
        report["upstream_build_era"] = upstream_sensitivity(manifest, rows, bounds, **upstream)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--reviewed-digest", required=True)
    args = parser.parse_args()
    from stage2_binding import UPSTREAM_ROUTES, amended_inputs, inputs
    from stage2_receipts import bounds as frozen_bounds, normalize, read_journal
    from stage2_runner import selected_receipts
    manifest, frozen, pins, indexed = inputs(args.bundle, args.reviewed_digest)
    amended_inputs(args.directory, pins, indexed)
    amendment = pins.get("upstream_amendment")
    upstream = None
    if amendment:
        amendment = amendment | {"reviewed_digest": args.reviewed_digest}
        upstream = {
            "attempt_versions": {}, "first_slot": amendment["first_slot"],
            "legacy_versions": {route: pins["surfaces"][route]["server_info"]["version"] for route in UPSTREAM_ROUTES},
        }
    original_digest = amendment["previous_digest"] if amendment else args.reviewed_digest
    binding = {"manifest": manifest, "frozen": frozen | {"reviewed_digest": original_digest}, "mock": False}
    missing, exclusions = [], []
    receipts = [normalize(row, read_journal(path)) for row, path in selected_receipts(
        args.directory, expected_binding=binding, missing=missing, exclusions=exclusions,
        amendment=amendment, attempt_versions=upstream["attempt_versions"] if upstream is not None else None)]
    bounds = {cell: {field: Decimal(str(value)) for field, value in limits.items()}
              for cell, limits in frozen_bounds().items()}
    report = analyze(manifest, receipts, bounds, upstream=upstream)
    print(json.dumps(report | {"missing_slots": missing, "exclusions": exclusions}, indent=2))


if __name__ == "__main__":
    main()
