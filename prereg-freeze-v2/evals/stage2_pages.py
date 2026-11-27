# /// script
# dependencies = []
# ///
"""Scripted Nudge page checks against both live study surfaces."""
import json
import os
from pathlib import Path

from mcp import McpError, call, rpc

PAGE_LIMITS = (100, 50, 25, 10, 5, 1)
BYTE_LIMIT = 16_384


def fetch(arm, arguments):
    if arm == "direct":
        status, _, body = rpc("nudge", "tools/call", {"name": "list_issues", "arguments": arguments})
        if status != 200 or body.get("error") or body["result"].get("isError"):
            raise RuntimeError("direct Nudge page call failed")
        return body["result"]["structuredContent"]["data"], False, body
    code = f"return await tools.nudge.list_issues(**{arguments!r})"
    result = call("codemode", "execute", {"code": code},
                  bearer=os.environ["STUDY_GATEWAY_NUDGE_TOKEN"])
    if result.get("status") != "completed":
        raise RuntimeError("gateway Nudge page call failed")
    page = result.get("result") or {}
    if not isinstance(page, dict):
        page = {}
    return page.get("data", page), result["resultTruncated"] or result["outputTruncated"], result


def replay(team, expected_count, fetch_page=fetch):
    for limit in PAGE_LIMITS:
        for surface in ("direct", "gateway"):
            seen_ids, seen_cursors = set(), set()
            cursor = None
            worst = pages = 0
            truncated = False
            error = None
            while True:
                arguments = {"teamId": team, "limit": limit}
                if cursor:
                    arguments["cursor"] = cursor
                try:
                    page, cut, envelope = fetch_page(surface, arguments)
                except (RuntimeError, McpError, OSError) as exc:
                    error = type(exc).__name__
                    break
                pages += 1
                worst = max(worst, len(json.dumps(envelope, ensure_ascii=False,
                                                  separators=(",", ":")).encode()))
                truncated |= cut
                if "items" not in page or "nextCursor" not in page:
                    error = "missing page or cursor"
                    break
                cursor = page["nextCursor"]
                ids = [item["id"] for item in page["items"]]
                if len(ids) > limit or len(set(ids)) != len(ids) or seen_ids.intersection(ids):
                    error = "invalid page size or repeated issue ID"
                    break
                seen_ids.update(ids)
                if not cursor:
                    break
                if cursor in seen_cursors:
                    error = "repeated cursor"
                    break
                seen_cursors.add(cursor)
            yield {"surface": surface, "requested_limit": limit, "pages": pages,
                   "bytes_max": worst, "unique_issues": len(seen_ids),
                   "advancing_cursors": len(seen_cursors), "truncated": truncated,
                   "complete": not error and not truncated and len(seen_ids) == expected_count,
                   "within_byte_limit": bool(pages) and worst <= BYTE_LIMIT, "error": error}


if __name__ == "__main__":
    fixture = json.loads(Path(__file__).with_name("heavy-large-seed.json").read_text())["nudge"]
    for row in replay(fixture["team"], fixture["count"]):
        print(json.dumps(row), flush=True)
