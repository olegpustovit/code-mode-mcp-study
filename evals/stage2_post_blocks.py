# /// script
# dependencies = []
# ///
"""Post a sealed block to Research Foundry without launching a study client."""
import argparse
import json
import os
from pathlib import Path

from mcp import call
from stage2_exclusions import utc
from stage2_runner import append_entry, lock, window_fact


def validate_receipt(receipt, fact):
    if receipt.get("text") != fact["fact"] or not receipt.get("key"):
        raise ValueError("Foundry receipt does not identify the queued fact")
    utc(receipt["added_at"])


def validate_posted(queue, slot, fact):
    if json.loads((queue / f"{slot}.json").read_text()) != fact:
        raise ValueError("queued fact differs from sealed block")
    validate_receipt(json.loads((queue / f"{slot}.posted.json").read_text()), fact)


def post(directory, slot, add_fact):
    queue = directory / "foundry-queue"
    with lock(queue / "post.lock"):
        window_path = directory / str(slot) / "window.json"
        binding = json.loads((directory / "binding.json").read_text())
        window = json.loads(window_path.read_text())
        fact = window_fact(window, window_path, window.get("reviewed_digest", binding["frozen"]["reviewed_digest"]))
        if binding["mock"] or json.loads((queue / f"{slot}.json").read_text()) != fact:
            raise ValueError("only a sealed live block can be posted")
        marker = queue / f"{slot}.posted.json"
        if marker.exists():
            validate_posted(queue, slot, fact)
            return json.loads(marker.read_text())
        result = add_fact(fact)
        validate_receipt(result, fact)
        append_entry(marker, result)
        return result


def add_foundry_fact(fact, bearer):
    options = {"endpoint": "https://researcher.microapps.space/mcp", "bearer": bearer,
               "version": "2025-06-18", "timeout": 30, "retry_429": False}
    result = call("research-foundry", "add_fact", fact, **options)
    query = {"code": fact["piece"]}
    while True:
        page = call("research-foundry", "get_piece", query, **options)
        for item in page.get("fact_items") or ():
            if item.get("key") == result["key"] and item.get("text") == fact["fact"]:
                return item
        cursor = page.get("next_facts_cursor")
        if not cursor:
            raise ValueError("block fact was not found in Research Foundry readback")
        query["facts_cursor"] = cursor


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("slot", type=int)
    parser.add_argument("--receipt", type=Path, help="JSON fact item read back through the connected Foundry MCP")
    args = parser.parse_args()

    def add_fact(fact):
        if args.receipt is not None:
            return json.loads(args.receipt.read_text())
        bearer = os.environ.get("STUDY_FOUNDRY_MCP_TOKEN")
        if not bearer:
            parser.error("supply --receipt from Foundry MCP readback or STUDY_FOUNDRY_MCP_TOKEN")
        return add_foundry_fact(fact, bearer)

    print(post(args.directory, args.slot, add_fact)["key"])


if __name__ == "__main__":
    main()
