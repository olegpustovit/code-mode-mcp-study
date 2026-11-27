# /// script
# dependencies = []
# ///
"""Normalize frozen-launcher receipts into analysis rows and derive adverse bounds."""
import argparse
from decimal import Decimal
import json
from pathlib import Path

from request_usage import counts

REQUEST_LIMIT = 30
MODELS = {
    "claude-opus-5.5": "claude-opus-5-5",
    "claude-sonnet-5.5": "claude-sonnet-5-5",
    "codex-gpt-6.1-sol": "gpt-6.1-sol",
}
PRICES = json.loads(Path(__file__).with_name("pricing.json").read_text())
# Use the full context as a conservative output envelope where the pinned
# client catalogue does not expose a separate output limit.
CONTEXT = {"claude-opus-5.5": 1_000_000, "claude-sonnet-5.5": 1_000_000,
           "codex-gpt-6.1-sol": 872_000}


def rates(cell, long=False):
    price = PRICES[MODELS[cell]]
    multipliers = price.get("long_context_multipliers", {}) if long else {}
    return {k: Decimal(v) * Decimal(multipliers.get(k, "1"))
            for k, v in price["usd_per_million"].items()}


def bounds():
    result = {}
    for cell, context in CONTEXT.items():
        ceiling = REQUEST_LIMIT * context
        prices = rates(cell, long=True)
        input_rate = max(value for key, value in prices.items() if key != "output")
        result[cell] = {"tokens": ceiling, "cost_usd": str(ceiling * (input_rate + prices["output"]) / 1_000_000)}
    return result


def accounting(raw, cell, *, billed=False):
    claude = cell.startswith("claude")
    usage = counts(raw, "claude" if claude else "codex")
    total, cached, written = (usage[key] for key in
                              ("input_tokens", "cached_input_tokens", "cache_write_input_tokens"))
    output = raw["output_tokens"]
    fresh = total - cached - written
    if min(fresh, cached, written, output) < 0:
        raise ValueError("invalid token counts")
    prices = rates(cell, long=not claude and total > PRICES[MODELS[cell]]["short_context_input_limit"])
    charge = fresh * prices["fresh_input"] + cached * prices["cache_read"] + output * prices["output"]
    if claude:
        ttl = raw.get("cache_creation") or {}
        short = ttl.get("ephemeral_5m_input_tokens", 0)
        long = ttl.get("ephemeral_1h_input_tokens", 0)
        if short + long > written or (billed and short + long != written):
            raise ValueError("missing or inconsistent billed Claude cache-write TTL split")
        charge += (written - long) * prices["cache_write_5m"] + long * prices["cache_write_1h"]
    else:
        charge += written * prices["cache_write"]
    return total - cached, charge / 1_000_000


def normalize(row, journal):
    cell = row["cell"]
    claude = cell.startswith("claude")
    complete = row["usage_complete"]
    requests = {}
    finals = []
    for event in journal:
        if event["type"] == "result":
            finals.append(event["usage"])
        elif event["type"] == "assistant":
            requests[event["id"]] = event["usage"]
        elif event["type"] == "token_count":
            requests[json.dumps(event["total"], sort_keys=True)] = event["usage"]
    if complete and claude:
        if len(finals) != 1:
            raise ValueError("completed Claude receipt requires one billed usage record")
        charges = [accounting(finals[0], cell, billed=True)]
    else:
        charges = [accounting(raw, cell, billed=complete) for raw in requests.values()]
    tokens = sum(tokens for tokens, _ in charges)
    usd = sum((usd for _, usd in charges), Decimal(0))
    if complete and not claude:
        # Per-request tiers are available in the journal. Reconcile those rows
        # to the final billed totals before accepting either endpoint.
        final = counts(row["usage"], "codex")
        for key, expected in (final | {"output_tokens": row["usage"]["output_tokens"]}).items():
            actual = sum((raw if key == "output_tokens" else counts(raw, "codex"))[key]
                         for raw in requests.values())
            if actual != expected:
                raise ValueError(f"Codex journal does not reconcile to billed {key}")
    result = {key: row[key] for key in ("cell", "pack", "task", "wave", "arm", "pass", "usage_complete")}
    result.update(tokens=tokens, cost_usd=str(usd))
    if row.get("no_dispatch") is True:
        if complete or charges or row["pass"]:
            raise ValueError("invalid no-dispatch receipt")
        result["no_dispatch"] = True
    return result


def read_journal(path):
    return [event for line in path.read_text().splitlines() if "type" in (event := json.loads(line))]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path, nargs="?")
    args = parser.parse_args()
    if args.directory is None:
        print(json.dumps(bounds(), indent=2))
        return
    from stage2_runner import selected_receipts
    print(json.dumps([normalize(row, read_journal(path)) for row, path in selected_receipts(args.directory)], indent=2))


if __name__ == "__main__":
    main()
