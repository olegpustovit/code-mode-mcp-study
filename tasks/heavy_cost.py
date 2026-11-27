# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Fail-closed E6 cost check; uses reported USD or a price-independent token bound.

Uses the proposal's median-per-task target. With unknown prices, halving every
billable dimension in every paired run gives a conservative bound on the median.
Aggregate token totals alone cannot prove a median monetary saving.
"""
from decimal import Decimal
import json
from pathlib import Path
import math
import statistics
import sys


def measure(data):
    rows = data['rows']
    expected = {(f'heavy-{app}-{i}', arm, repeat)
                for app in ('nudge', 'moneybag') for i in range(1, 6)
                for arm in ('codemode', 'direct') for repeat in range(3)}
    keys = [(r['task'], r['arm'], r['repeat']) for r in rows]
    if len(keys) != len(expected) or set(keys) != expected:
        raise ValueError('requires ten heavy tasks, both arms, exactly three repeats')
    problems = []
    totals = {arm: dict(fresh_input=0, cache_read=0, cache_write=0, output=0)
              for arm in ('codemode', 'direct')}
    per_run = {}
    median_reported = median_estimated = api_bounds = None
    for r in rows:
        if (not r['pass'] or r['exit'] or r['contaminated'] or r['teardown_error']
                or r['shell_commands'] or r['http_429']):
            problems.append(f"unclean or failed run: {r['task']} {r['arm']} r{r['repeat']}")
        u = r['usage']
        cached, written = u['cached_input_tokens'], u.get('cache_write_input_tokens', 0)
        values = dict(fresh_input=u['input_tokens'] - cached - written,
                      cache_read=cached, cache_write=written, output=u['output_tokens'])
        if any(not isinstance(v, int) or v < 0 for v in values.values()):
            raise ValueError('invalid billable token accounting')
        per_run[(r['task'], r['repeat'], r['arm'])] = values
        for k, value in values.items():
            totals[r['arm']][k] += value
    price_card = json.loads(Path(__file__).with_name('pricing.json').read_text()).get(data.get('model'))
    estimated = None
    if all('reported_cost_usd' in r['usage'] for r in rows):
        if any(not math.isfinite(r['usage']['reported_cost_usd']) or r['usage']['reported_cost_usd'] < 0 for r in rows):
            raise ValueError('reported costs must be finite and nonnegative')
        costs = {arm: sum(r['usage']['reported_cost_usd'] for r in rows if r['arm'] == arm)
                 for arm in totals}
        if any(not math.isfinite(v) or v <= 0 for v in costs.values()):
            raise ValueError('reported costs must be finite and positive')
        median_reported = {arm: statistics.median(r['usage']['reported_cost_usd'] for r in rows if r['arm'] == arm) for arm in totals}
        if median_reported['direct'] <= 0:
            raise ValueError('direct median cost must be positive')
        basis, ratio = 'client_reported_usd', median_reported['codemode'] / median_reported['direct']
    elif price_card and data.get('client') == 'codex':
        if totals['codemode']['cache_write'] or totals['direct']['cache_write']:
            raise ValueError('API-equivalent cache-write pricing requires the write TTL')
        prices = {k: Decimal(v) for k, v in price_card['usd_per_million'].items()}
        priced = {arm: [] for arm in totals}
        upper = {arm: [] for arm in totals}
        for r in rows:
            values = per_run[(r['task'], r['repeat'], r['arm'])]
            long_possible = r['usage']['input_tokens'] > price_card['short_context_input_limit']
            priced[r['arm']].append(sum(Decimal(n) * prices[k] for k, n in values.items()) / 1_000_000)
            upper[r['arm']].append(sum(Decimal(n) * prices[k] * (Decimal(price_card['long_context_multipliers'][k]) if long_possible else 1) for k, n in values.items()) / 1_000_000)
        medians = {arm: statistics.median(values) for arm, values in priced.items()}
        if medians['direct'] <= 0:
            raise ValueError('direct median API-equivalent cost must be positive')
        api_bounds = {arm: dict(median_lower=float(medians[arm]), median_upper=float(statistics.median(upper[arm])),
                               total_lower=float(sum(priced[arm])), total_upper=float(sum(upper[arm]))) for arm in totals}
        ratio = float(statistics.median(upper['codemode']) / medians['direct'])
        costs = estimated = None
        if upper == priced:
            basis = 'published_api_equivalent_standard_short_context'
            estimated = {arm: float(sum(values)) for arm, values in priced.items()}
            median_estimated = {arm: float(value) for arm, value in medians.items()}
        else:
            basis = 'published_api_equivalent_conservative_context_bounds'
    else:
        costs = None
        bounds = []
        for (task, repeat, arm), values in per_run.items():
            if arm != 'codemode':
                continue
            direct = per_run[(task, repeat, 'direct')]
            bounds.extend(values[k] / direct[k] if direct[k] else (0 if not values[k] else None) for k in values)
        basis = 'price_independent_paired_bound_on_median_ratio'
        ratio = None if None in bounds else max(bounds)
    if ratio is None or ratio > .5:
        problems.append('at least 2x lower median cost is not proven')
    return dict(pass_=not problems, runs=len(rows), metric='median_cost_per_run', basis=basis,
                cost_ratio_or_upper_bound=ratio, token_totals=totals,
                reported_usd=costs, estimated_api_usd=estimated,
                median_reported_usd=median_reported, median_estimated_api_usd=median_estimated,
                api_usd_bounds=api_bounds,
                price_card=price_card if api_bounds is not None else None, problems=problems)


def measure_e8(data):
    """Compute both E8 comparisons with independent coverage and validity."""
    comparisons = {}
    for control, threshold in (("raw", .5), ("host", 1)):
        rows = [dict(row, arm="direct" if row["arm"] == control else "codemode")
                for row in data["rows"] if row["arm"] in {control, "codemode"}]
        try:
            result = measure({**data, "rows": rows})
        except (KeyError, ValueError) as error:
            comparisons[control] = {"status": "unmeasurable", "threshold": threshold,
                                    "problems": [str(error)]}
            continue
        problems = [problem for problem in result["problems"]
                    if problem != "at least 2x lower median cost is not proven"]
        ratio = result["cost_ratio_or_upper_bound"]
        result.update(threshold=threshold, pass_=not problems and ratio is not None and ratio <= threshold,
                      status="invalid cohort" if problems else
                      "pass" if ratio is not None and ratio <= threshold else "target missed")
        result["problems"] = problems
        for key in ("token_totals", "reported_usd", "estimated_api_usd", "median_reported_usd",
                    "median_estimated_api_usd", "api_usd_bounds"):
            if result[key] is not None:
                result[key][control] = result[key].pop("direct")
        comparisons[control] = result
    return comparisons


if __name__ == '__main__':
    data = json.load(open(sys.argv[1]))
    if set(data.get("arms", [])) & {"raw", "host"}:
        comparisons = measure_e8(data)
        print(json.dumps(comparisons, indent=2, allow_nan=False))
        applicable = [result for arm, result in comparisons.items() if arm in data["arms"]]
        sys.exit(0 if applicable and all(result.get("pass_") for result in applicable) else 1)
    result = measure(data)
    result['pass'] = result.pop('pass_')
    print(json.dumps(result, indent=2, allow_nan=False))
    sys.exit(0 if result['pass'] else 1)
