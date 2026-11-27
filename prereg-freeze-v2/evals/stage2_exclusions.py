# /// script
# dependencies = []
# ///
"""Closed, arm-blind infrastructure exclusions for a matched block."""
from collections import Counter
from datetime import datetime


def utc(value):
    time = datetime.fromisoformat(value)
    if time.utcoffset() is None or time.utcoffset().total_seconds():
        raise ValueError("evidence timestamp must be UTC")
    return time


def predicate(block, evidence, frozen):
    if frozen.get("exclusion_policy") == "machine-ledger":
        return None
    if not evidence.get("id") or not evidence.get("timestamp"):
        return None
    utc(evidence["timestamp"])
    if evidence.get("treatment_caused") or evidence.get("timeout"):
        return None
    kind = evidence.get("kind")
    if kind == "fixture":
        expected = frozen["fixture_hashes"].get(block["pack"])
        if block["pack"] in ("github", "stripe"):
            expected = frozen.get("thirdparty_fixtures", {}).get(block["pack"], {}).get("fixture_hash")
        if expected and evidence.get("pre_hash") and evidence["pre_hash"] != expected:
            return 1
        if (expected and evidence.get("post_hash") and evidence["post_hash"] != expected
                and evidence.get("independent") and evidence.get("actor")
                and str(evidence["actor"]) not in frozen["study_actors"]):
            return 1
    if (kind == "incident" and evidence.get("provider_wide") and evidence.get("independent")
            and evidence.get("endpoint") == block.get("endpoint")
            and evidence.get("service") == block.get("service")
            and block.get("endpoint") and block.get("service")
            and utc(evidence["start"]) < utc(block["end"])
            and utc(block["start"]) < utc(evidence["end"])):
        return 2
    if kind == "pin" and evidence.get("verified"):
        expected = (frozen["gateway_build"] if evidence.get("pin") == "gateway_build"
                    else frozen["models"].get(block["cell"]) if evidence.get("pin") == "model" else None)
        if expected and evidence.get("observed") and evidence["observed"] != expected:
            return 3
    if (kind == "setup" and evidence.get("dispatched") is False
            and evidence.get("code") in frozen["setup_errors"]):
        return 4
    if (kind == "measurement" and evidence.get("independent")
            and evidence.get("infrastructure_loss") is True
            and evidence.get("treatment_caused") is False and evidence.get("timeout") is False
            and evidence.get("code") in frozen["measurement_errors"]):
        return 5
    return None


def replacements(blocks, evidence_by_slot, frozen):
    """Return replacement decisions in scheduled order, pausing at the first cap violation."""
    scheduled = Counter((block["pack"], block["cell"]) for block in blocks)
    started = Counter()
    decisions = []
    for block in blocks:
        group = (block["pack"], block["cell"])
        for evidence in evidence_by_slot.get(block["slot"], ()):
            try:
                reason = predicate(block, evidence, frozen)
            except (KeyError, TypeError, ValueError):
                continue
            if reason is None:
                continue
            can_start = started[group] < scheduled[group] // 10
            link = f"{block['slot']}-replacement-1" if can_start else None
            decisions.append({"assignment": block, "predicate": reason, "evidence_id": evidence["id"],
                              "timestamp": evidence["timestamp"], "replacement": link})
            if not can_start:
                return {"decisions": decisions, "paused": True}
            started[group] += 1
            break
    return {"decisions": decisions, "paused": False}


if __name__ == "__main__":
    import argparse
    import json
    from pathlib import Path

    parser = argparse.ArgumentParser()
    for name in ("blocks", "evidence", "frozen"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    blocks, evidence, frozen = (json.loads(path.read_text()) for path in (args.blocks, args.evidence, args.frozen))
    print(json.dumps(replacements(blocks, {int(slot): records for slot, records in evidence.items()}, frozen),
                     indent=2))


def ledger_exclusion(entry, frozen):
    """Recognize an exhausted, proven no-dispatch spawn failure from the launch ledger."""
    if (entry["event"] == "spawn_failed" and entry["try"] == 2 and entry.get("dispatched") is False
            and entry["exit_cause"] in frozen.get("setup_errors", ())):
        return "exhausted_spawn_failure"
    return None


def fixture_exclusion(block, first_receipt, frozen):
    """Compare the first arm's immutable third-party snapshot to the frozen fixture."""
    expected = frozen.get("thirdparty_fixtures", {}).get(block["pack"], {}).get("fixture_hash")
    observed = first_receipt.get("fixture_evidence", {}).get("before", {}).get("fixture_hash")
    if expected and observed and expected != observed:
        return {"predicate": "initial_fixture_mismatch", "expected": expected, "observed": observed}
    return None
