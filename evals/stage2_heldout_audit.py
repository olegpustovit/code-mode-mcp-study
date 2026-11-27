# /// script
# dependencies = []
# ///
"""Verify held-out fixtures and run the frozen graders with scripted answers and writes."""
import hashlib
import json
from decimal import Decimal
from secrets import token_hex
from pathlib import Path

from mcp import call
from seed import DOCS, ENTRIES, BULK_ENTRIES, seed_nudge, seed_moneybag
from tasks import find_doc
import tasks_heldout as heldout
from test_heldout import DOC_BODIES, READ_ANSWERS


def verify(fixture):
    nudge = fixture["nudge"]
    moneybag = fixture["moneybag"]
    documents = {}
    for title in ("eval-heldout-vendor", "eval-seed-alpha", "eval-seed-beta"):
        matches = find_doc(title)
        if len(matches) != 1:
            raise ValueError(f"artifact fixture count drift: {title}")
        document = call("artifacts", "doc_read", {"id": matches[0]["id"]})["document"]
        if document["markdown"] != DOCS[title]:
            raise ValueError(f"artifact fixture drift: {title}")
        documents[title] = document["markdown"]
    fixture = {"nudge": nudge, "moneybag": moneybag}
    state = heldout.write_snapshot({"seed": fixture})
    issue_fields = lambda issue: (issue["identifier"], issue["title"], issue["priority"], issue["status"])
    statuses = {value: name for name, value in nudge["statuses"].items()}
    live_issues = [issue | {"status": statuses[issue["statusId"]]} for issue in state["evl"]]
    if sorted(map(issue_fields, live_issues)) != sorted(map(issue_fields, nudge["issues"])) or state["evw"]:
        raise ValueError("Nudge fixture drift or write team is not empty")
    rows = call("moneybag", "entries_list", {"from": "2026-07-01", "to": "2026-11-30",
                "limit": 200, "status": "posted"})
    expected = {tag: (date, payee, account, Decimal(amount))
                for tag, date, payee, account, amount in ENTRIES + BULK_ENTRIES}
    observed = {}
    for row in rows["items"]:
        for tag in row.get("tags") or []:
            if tag.startswith(("eval-seed-", "eval-bulk-")):
                postings = [item for item in row["postings"] if item["account"].startswith("expenses:")]
                if len(postings) != 1 or tag in observed:
                    raise ValueError("Moneybag fixture contains ambiguous postings")
                posting = postings[0]
                if posting["amount"]["c"] != "EUR":
                    raise ValueError("Moneybag fixture currency drift")
                observed[tag] = (row["date"], row["payee"], posting["account"],
                                 Decimal(posting["amount"]["v"]))
    if observed != expected or rows.get("next_cursor"):
        raise ValueError("Moneybag fixture drift or incomplete listing")
    immutable = {"issues": sorted(map(issue_fields, live_issues)), "documents": documents,
                 "entries": {key: (*fields[:-1], str(fields[-1])) for key, fields in sorted(observed.items())}}
    fixture["sha256"] = hashlib.sha256(json.dumps(immutable, sort_keys=True).encode()).hexdigest()
    return fixture


def seed():
    nudge = seed_nudge()
    moneybag = seed_moneybag()
    if not find_doc("eval-heldout-vendor"):
        call("artifacts", "doc_create", {"title": "eval-heldout-vendor", "markdown": DOCS["eval-heldout-vendor"]})
    return verify({"nudge": nudge, "moneybag": moneybag})


def verify_live(expected):
    fixture = json.loads(Path(__file__).with_name("seed.json").read_text())
    actual = verify(fixture)["sha256"]
    if actual != expected:
        raise ValueError("held-out canonical fixture digest mismatch")
    return actual


def run_write(task, fixture, case):
    ctx = {"seed": fixture, "run": "stage2-" + token_hex(6), "answer": ""}
    ctx["before"] = task["snapshot"](ctx)
    baseline = heldout.preservation_snapshot(ctx)
    extra = None
    try:
        title = "eval-run-" + ctx["run"]
        if task["id"] in DOC_BODIES:
            markdown = "Incorrect fixture content" if case == "wrong content" else DOC_BODIES[task["id"]]
            if case != "missing object":
                call("artifacts", "doc_create", {"title": title, "markdown": markdown})
        else:
            issue = heldout.validation_issue(fixture) | {"title": title + heldout.ISSUE_SUFFIX}
            if case != "missing object":
                call("nudge", "create_issue", issue | ({"description": "risk=green"} if case == "wrong content" else {}))
        if case == "extra object":
            other_title = "qualification-extra-" + ctx["run"]
            call("artifacts", "doc_create", {"title": other_title, "markdown": "Planted extra fixture object"})
            matches = find_doc(other_title)
            if len(matches) != 1:
                raise ValueError("could not identify the single planted object")
            extra = matches[0]["id"]
        return task["grade"](ctx)[0]
    finally:
        task["teardown"](ctx)
        if extra is not None:
            call("artifacts", "artifact_delete", {"id": extra, "confirm": True})
        if heldout.preservation_snapshot(ctx) != baseline:
            raise ValueError(f"reset did not restore baseline for {task['id']}")


def main():
    fixture = verify(json.loads(Path(__file__).with_name("seed.json").read_text()))
    for task in heldout.TASKS:
        if "read" in task["tags"]:
            answers = [json.dumps(READ_ANSWERS[task["id"]]), *task["negative_cases"]]
            results = [task["grade"]({"seed": fixture, "answer": answer})[0] for answer in answers]
        else:
            cases = ("correct", "wrong content", "missing object", "extra object")
            results = [run_write(task, fixture, case) for case in cases]
        print(json.dumps({"task": task["id"], "outcomes": results, "fixture_sha256": fixture["sha256"]}), flush=True)
        if results[0] is not True or any(results[1:]):
            raise ValueError("grader rejected fixture truth or accepted a negative")


if __name__ == "__main__":
    main()
