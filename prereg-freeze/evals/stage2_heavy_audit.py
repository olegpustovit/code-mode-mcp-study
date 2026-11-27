# /// script
# dependencies = []
# ///
"""Check both read-only scale fixtures and replay the direct Nudge page envelope."""
import argparse
import json
from unittest.mock import patch

import heavy
from mcp import rpc


def replay(team, limit):
    ids, cursors = set(), set()
    cursor = None
    worst = pages = 0
    while True:
        status, _, envelope = rpc("nudge", "tools/call", {"name": "list_issues", "arguments": {
            "teamId": team, "limit": limit, **({"cursor": cursor} if cursor else {}),
        }})
        if status != 200 or envelope["result"].get("isError"):
            raise ValueError(f"Nudge page failed at limit {limit}")
        page = envelope["result"]["structuredContent"]["data"]
        items = page["items"]
        current = {item["id"] for item in items}
        if len(items) > limit or len(current) != len(items) or ids & current:
            raise ValueError(f"invalid page at limit {limit}")
        ids.update(current)
        pages += 1
        worst = max(worst, len(json.dumps(envelope, ensure_ascii=False, separators=(",", ":")).encode()))
        cursor = page.get("nextCursor")
        if not cursor:
            break
        if not items or cursor in cursors:
            raise ValueError(f"cursor did not advance at limit {limit}")
        cursors.add(cursor)
    return ids, {"limit": limit, "pages": pages, "rows": len(ids), "worst_bytes": worst}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("scale", type=int, choices=(1000, 5000))
    parser.add_argument("--page-cap", action="store_true")
    parser.add_argument("--limits", type=int, nargs="+", default=[100, 50, 25, 10, 5, 1])
    args = parser.parse_args()
    if args.scale == 5000:
        heavy.large_fixture()
    if args.page_cap:
        manifest = json.loads(heavy.MANIFEST.read_text())
        baseline = None
        for limit in args.limits:
            ids, result = replay(manifest["nudge"]["team"], limit)
            if len(ids) != args.scale or (baseline is not None and ids != baseline):
                raise ValueError("Nudge cursor coverage differs from baseline")
            baseline = ids
            print(json.dumps(result), flush=True)
        return
    issues = {f"{i:04d}": heavy.issue_row(i) for i in range(args.scale)}
    entries = {f"{i:04d}": heavy.entry_row(i) for i in range(args.scale)}
    answers = heavy.nudge_answers(issues.values()) + heavy.money_answers(entries.values())
    with (patch.object(heavy, "normalized_issues", return_value=issues),
          patch.object(heavy, "normalized_entries", return_value=entries)):
        for task, expected in zip(heavy.tasks(), answers, strict=True):
            outcomes = [task["grade"]({"answer": json.dumps(value)})[0]
                        for value in (expected, "wrong", None, {})]
            print(json.dumps({"task": task["id"], "scale": args.scale, "outcomes": outcomes}), flush=True)
            if outcomes != [True, False, False, False]:
                raise ValueError("grader rejected fixture truth or accepted an incorrect answer")



if __name__ == "__main__":
    main()
