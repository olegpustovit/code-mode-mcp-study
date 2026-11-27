# /// script
# dependencies = ["httpx"]
# ///
"""Collect scripted candidate qualification receipts without invoking a model."""
from argparse import ArgumentParser
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
from secrets import token_hex

from setup_check import (
    GATEWAY_SOURCES, Session, check_heldout_scope, descriptors, gateway_exec,
    hint_free_surface, json_tool, open_session, scale_checks,
)
from stage2_candidate import fresh
from stage2_stripe_parity import READS, parity as stripe_parity
from thirdparty import GITHUB_OWNER, SERVERS, fingerprint, gh, github, pace_write, rest, stripe


def execute(code):
    response = gateway_exec(code)
    if response.get("status") != "completed" or response.get("resultTruncated"):
        raise ValueError("scripted candidate execute did not complete with a full result")
    return response["result"]


def learned_hint(baseline):
    from mcp import gateway_override
    endpoint, bearer = gateway_override.get()
    session = Session(endpoint, "Bearer " + bearer)
    with session.c:
        open_session(session)
        result = json_tool(session, "execute", {
            "code": f"return await tools.github_study.list_issues(owner={GITHUB_OWNER!r}, "
                    "repo='eval-read', perPage=1, fields=['number', 'title', 'state'])",
        })
        assert result["status"] == "completed"
        desc = sha256(descriptors(session)["execute"]["description"].encode()).hexdigest()
        assert desc != baseline["execute_description_sha256"]
        for detail in ("brief", "full"):
            reply = json_tool(session, "search", {"query": "github_study.list_issues", "detail": detail})
            assert any(tool["path"] == "github_study.list_issues" and
                       "Observed result shape:" in tool["signature"] for tool in reply["tools"])
    return desc


def github_read():
    expected = sorted(row["number"] for row in github("eval-read")["issues"])
    reply = execute(f"page = await tools.github_study.list_issues(owner={GITHUB_OWNER!r}, "
                    "repo='eval-read', perPage=30, fields=['number'])\n"
                    "return sorted([row['number'] for row in page['issues']])")
    assert reply == expected and len(reply) == 18
    return len(reply)


def stripe_read():
    counts = {}
    for collection, operation in READS.items():
        expected = {row["id"] for row in stripe(collection)}
        observed = set()
        args = {"limit": 25}
        while True:
            call = {"stripe_api_operation_id": operation, "parameters": args}
            ids, more = execute(f"page = await tools.stripe_study.stripe_api_read(**{call!r})\n"
                                "return [[row['id'] for row in page['data']], page['has_more']]")
            assert len(ids) == len(set(ids)) and not observed.intersection(ids)
            observed.update(ids)
            if not more:
                break
            assert ids
            args["starting_after"] = ids[-1]
        assert observed == expected
        counts[collection] = len(observed)
    return counts


def github_write_parity():
    before = github("eval-write")
    archived = json.loads(Path(__file__).with_name("stage2_scratch_baseline.json").read_text())
    target = next(row for row in before["issues"] if row["state"] == "closed"
                  and archived.get(str(row["number"])) == fingerprint(row))
    endpoint, variable = SERVERS["github"]
    session = Session(endpoint, "Bearer " + os.environ[variable])
    path = gh("eval-write", f"/issues/{target['number']}")
    with session.c:
        open_session(session)
        for surface in ("direct", "candidate"):
            marker = "scripted parity " + token_hex(8)
            args = {"owner": GITHUB_OWNER, "repo": "eval-write", "method": "update",
                    "issue_number": target["number"], "body": marker}
            try:
                pace_write()
                if surface == "direct":
                    json_tool(session, "issue_write", args)
                else:
                    execute(f"return await tools.github_study.issue_write(**{args!r})")
                expected = before | {"issues": [row | {"body": marker} if row == target else row
                                                for row in before["issues"]]}
                assert github("eval-write") == expected
            finally:
                body = rest("github", "GET", path)["body"]
                if body == marker:
                    rest("github", "PATCH", path, {"body": target["body"]})
                assert github("eval-write") == before
    return {"issue_number": target["number"], "surfaces": ["direct", "candidate"], "reset": True}


def heldout_read():
    from run import SEED
    from seed import DOCS, ENTRIES, BULK_ENTRIES
    from tasks import find_doc

    assert check_heldout_scope()
    titles = ("eval-heldout-vendor", "eval-seed-alpha", "eval-seed-beta")
    ids = {title: find_doc(title)[0]["id"] for title in titles}
    for title, doc_id in ids.items():
        assert execute(f"return (await tools.artifacts.doc_read(id={doc_id!r}))['document']['markdown']") == DOCS[title]
    nudge = SEED["nudge"]
    for team, expected in ((nudge["team"], nudge["issues"]), (nudge["write_team"], [])):
        rows = execute(f"page = (await tools.nudge.list_issues(teamId={team!r}, limit=100))['data']\n"
                       "return [[row['identifier'], row['title'], row['priority'], row['statusId']] "
                       "for row in (page['items'] or [])]")
        assert sorted(rows) == sorted([row["identifier"], row["title"], row["priority"],
                                      nudge["statuses"][row["status"]]] for row in expected)
    rows = execute("page = await tools.moneybag.entries_list(**{'from': '2026-07-01', 'to': '2026-11-30', "
                   "'limit': 200, 'status': 'posted'})\n"
                   "return [[tag, row['date'], row['payee'], p['account'], p['amount']['v'], p['amount']['c']] "
                   "for row in page['items'] for tag in (row['tags'] or []) "
                   "if tag.startswith(('eval-seed-', 'eval-bulk-')) for p in row['postings'] "
                   "if p['account'].startswith('expenses:')]")
    actual = sorted((tag, date, payee, account, Decimal(amount), currency)
                    for tag, date, payee, account, amount, currency in rows)
    expected = sorted((tag, date, payee, account, Decimal(amount), "EUR")
                      for tag, date, payee, account, amount in ENTRIES + BULK_ENTRIES)
    assert actual == expected
    return {"artifacts": len(ids), "nudge": len(nudge["issues"]), "moneybag": len(rows)}


def qualify(pin):
    proof = {"surfaces": {}, "ready_s": {}, "model_calls": 0, "measured_runs": 0}
    for route in GATEWAY_SOURCES:
        baseline = None
        times = []
        try:
            for instance in range(3):
                with fresh(route, pin, hint_free_surface) as (surface, elapsed):
                    assert baseline is None or baseline == surface
                    baseline = surface
                    times.append(elapsed)
                    print(f"{route} instance {instance + 1} ready in {elapsed:.3f} s", flush=True)
                    if route == "thirdparty-codemode":
                        if instance in (0, 1):
                            proof.setdefault("learned_execute_sha256", []).append(learned_hint(baseline))
                        else:
                            proof["github_read_count"] = github_read()
                            proof["stripe_read_counts"] = stripe_read()
                            proof["github_write"] = github_write_parity()
                            stripe_parity()
                            proof["stripe_parity"] = True
                    elif instance == 2:
                        proof["heldout_read_counts"] = heldout_read()
                        proof["scale_checks"] = [row for app in ("nudge", "moneybag") for row in scale_checks(app)]
                        assert all(ok for _, ok, _ in proof["scale_checks"])
        except Exception:
            print(f"{route} qualification stopped after {len(times)} instances", flush=True)
            raise
        proof["surfaces"][route] = baseline
        proof["ready_s"][route] = times
    return proof


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("artifact_pin", type=Path)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    proof = qualify(json.loads(args.artifact_pin.read_text()))
    with args.receipt.open("x") as stream:
        json.dump(proof, stream, indent=2, sort_keys=True)
        stream.write("\n")


if __name__ == "__main__":
    main()
