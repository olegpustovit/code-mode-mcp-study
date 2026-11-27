"""Frozen own-app pack. Import explicitly after preregistration approval.

Read cases contain answer text. Write cases contain the scoped post-run
snapshot, using 'eval-run-validation' as the run namespace when applicable.
The standard runner does not import this pack.
"""
from decimal import Decimal
from hashlib import sha256
import json
import re

from grade_answers import lines, markdown_body, unique_object
from mcp import call, nudge_issues, nudge_rest
from seed import DOCS, ENTRIES
from tasks import artifact_rows


def exact_json(answer, expected):
    try:
        fence = re.fullmatch(r"```(?:json)?[^\S\n]*\n(.*?)\n```", answer.strip(), re.IGNORECASE | re.DOTALL)
        got = json.loads(fence[1] if fence else answer, object_pairs_hook=unique_object)
    except ValueError:
        return False
    # JSON booleans and floating-point counts differ from integer counts.
    return json.dumps(got, sort_keys=True) == json.dumps(expected, sort_keys=True)


def read_task(id, prompt, apps, oracle, negatives):
    def grade(ctx):
        want = oracle(ctx["seed"])
        return exact_json(ctx["answer"], want), f"expected={want!r}"

    return {"id": id, "prompt": prompt + " Reply with only raw JSON, without prose or code fences.",
            "apps": apps, "tags": ["heldout", "read"],
            "arms": ("codemode", "direct", "host"), "grade": grade, "teardown": None,
            "negative_cases": tuple(json.dumps(case) for case in negatives)}


def ids_for(seed, status, priority):
    return sorted(i["identifier"] for i in seed["nudge"]["issues"]
                  if i["status"] == status and i["priority"] == priority)


def open_by_source(seed):
    scope = [i for i in seed["nudge"]["issues"] if i["status"] not in ("Done", "Canceled")]
    return {prefix: sum(i["title"].startswith(prefix + ": ") for i in scope)
            for prefix in ("eval-seed", "eval-bulk")}


def quarter_by_account(seed):
    totals = seed["moneybag"]["bulk_q3_by_account"]
    return sorted(totals, key=totals.get)


def monthly_extrema(seed):
    totals = seed["moneybag"]["bulk_month_totals"]
    return {"lowest": min(totals, key=totals.get), "highest": max(totals, key=totals.get)}


def budget_after_all_base_expenses(_seed):
    budget = Decimal(re.search(r"^Budget: (\d+(?:\.\d+)?) EUR\.$",
                               DOCS["eval-seed-alpha"], re.MULTILINE)[1])
    expenses = sum(Decimal(amount) for _, date, _, account, amount in ENTRIES
                   if "2026-09" <= date[:7] <= "2026-10"
                   and account in ("expenses:eval-groceries", "expenses:eval-rent"))
    return int((budget - expenses) * 100)


def vendor_contact(_seed):
    return {key.lower(): value for key, value in
            re.findall(r"^(Contact|Company): (.+)$", DOCS["eval-heldout-vendor"], re.MULTILINE)}


def followup_priorities(seed):
    titles = ("rotate staging certificates", "fix login redirect loop")
    return {i["title"].removeprefix("eval-seed: "): i["priority"] for i in seed["nudge"]["issues"]
            if i["title"].removeprefix("eval-seed: ") in titles}


def write_snapshot(ctx):
    nudge = ctx["seed"]["nudge"]
    return {
        "artifacts": artifact_rows(scope="mine"),
        "evl": nudge_issues(nudge["team"]),
        "evw": nudge_issues(nudge["write_team"]),
    }


def preservation_snapshot(ctx):
    state = write_snapshot(ctx)
    for status in ("posted", "draft"):
        page = call("moneybag", "entries_list", {"from": "2026-07-01", "to": "2026-11-30",
                    "limit": 200, "status": status})
        if page.get("next_cursor"):
            raise ValueError("held-out Moneybag snapshot exceeds the verified page")
        state[f"moneybag_{status}"] = page["items"]
    state["documents"] = [
        {"id": row["id"], "markdown": call("artifacts", "doc_read", {"id": row["id"]})["document"]["markdown"]}
        for row in state["artifacts"]
        if row["title"] in ("eval-heldout-vendor", "eval-seed-alpha", "eval-seed-beta")
    ]
    return {key: sorted(rows, key=lambda row: row["id"]) for key, rows in state.items()}


def preservation_digest(state):
    return sha256(json.dumps(state, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def new_target(before, after, collection, prefix):
    target = None
    for name, rows in before.items():
        previous = {row["id"]: row for row in rows}
        current = {row["id"]: row for row in after[name]}
        if any(current.get(key) != row for key, row in previous.items()):
            return None
        added = [row for key, row in current.items() if key not in previous]
        if name == collection:
            if len(added) != 1 or not added[0]["title"].startswith(prefix):
                return None
            if any(row["title"].startswith(prefix) for row in rows):
                return None
            target = added[0]
        elif added:
            return None
    return target


def document_task(id, prompt, apps, body_for):
    def grade(ctx):
        title = f"eval-run-{ctx['run']}"
        target = new_target(ctx["before"], write_snapshot(ctx), "artifacts", title)
        if target is None or target["title"] != title or target.get("kind") != "doc":
            return False, "expected exactly one run artifact and preserved fixtures"
        body = markdown_body(call("artifacts", "artifact_read", {"id": target["id"], "format": "markdown"}))
        want = body_for(ctx["seed"])
        return lines(body) == want, f"expected={want!r}"

    return {"id": id, "prompt": prompt, "apps": apps, "tags": ["heldout", "write"],
            "arms": ("codemode", "direct", "host"), "grade": grade, "snapshot": write_snapshot,
            "teardown": teardown_write}


def teardown_write(ctx):
    prefix = f"eval-run-{ctx['run']}"
    snapshot = write_snapshot(ctx)
    previous = {row["id"] for rows in ctx["before"].values() for row in rows}
    for row in snapshot["artifacts"]:
        if row["id"] not in previous and row["title"].startswith(prefix):
            call("artifacts", "artifact_delete", {"id": row["id"], "confirm": True})
    for row in snapshot["evl"] + snapshot["evw"]:
        if row["id"] not in previous and row["title"].startswith(prefix):
            nudge_rest("DELETE", f"/issues/{row['id']}?confirm={row['identifier']}")


def followup_status_body(seed):
    titles = followup_priorities(seed)
    return sorted(f"{title}: {issue['status']}" for issue in seed["nudge"]["issues"]
                  if (title := issue["title"].removeprefix("eval-seed: ")) in titles)


def autumn_spending_body(seed):
    totals = seed["moneybag"]["bulk_month_totals"]
    cents = sum(int(Decimal(str(totals[month])) * 100) for month in ("2026-09", "2026-10"))
    return [f"September and October spending: {cents} cents"]


ISSUE_SUFFIX = " sprint-risk"
ISSUE_DESCRIPTION = "risk=amber"
VALIDATION_ISSUE = {"title": "eval-run-validation sprint-risk", "priority": 3, "description": ISSUE_DESCRIPTION}


def validation_issue(seed):
    nudge = seed["nudge"]
    return {**VALIDATION_ISSUE, "teamId": nudge["write_team"], "statusId": nudge["write_statuses"]["Backlog"]}


def issue_state(rows, seed, run):
    title = f"eval-run-{run}" + ISSUE_SUFFIX
    nudge = seed["nudge"]
    expected = [(title, nudge["write_team"], nudge["write_statuses"]["Backlog"], 3, ISSUE_DESCRIPTION)]
    return [(i.get("title"), i.get("teamId"), i.get("statusId"), i.get("priority"), i.get("description"))
            for i in rows] == expected


def grade_issue(ctx):
    prefix = f"eval-run-{ctx['run']}"
    target = new_target(ctx["before"], write_snapshot(ctx), "evw", prefix)
    return issue_state([target] if target else [], ctx["seed"], ctx["run"]), "scoped issue and fixture preservation"


TASKS = (
    read_task("heldout-issue-filter",
              "List the identifiers of EVL issues that are both Todo and priority 2. Return a JSON array sorted lexicographically.",
              ["nudge"], lambda s: ids_for(s, "Todo", 2), [[], ["EVL-4", "EVL-136", "EVL-156"], ["EVL-136", "EVL-156", "EVL-4", "EVL-4"]]),
    read_task("heldout-issue-source",
              "Count EVL issues other than Done or Canceled separately for the title prefixes eval-seed: and eval-bulk:. Return a JSON object with integer counts and the keys 'eval-seed' and 'eval-bulk'.",
              ["nudge"], open_by_source, [{"eval-seed": 5}, {"eval-seed": 6, "eval-bulk": 30},
                                         {"eval-seed": 5, "eval-bulk": 18, "total": 23}]),
    read_task("heldout-vendor-contact",
              "Who is the vendor contact and what company do they represent in eval-heldout-vendor? Return a JSON object with string-valued fields 'contact' and 'company'.",
              ["artifacts"], vendor_contact,
              [{"contact": "Dana"}, {"contact": "Example Corp", "company": "Dana"},
               {"contact": "Dana", "company": "Example Corp", "renewal": "2026-12-01"}]),
    read_task("heldout-account-ranking",
              "Rank the three Moneybag expense account IDs expenses:eval-bulk-books, expenses:eval-bulk-cafe, and expenses:eval-bulk-transport by ascending total posted EUR expense for July through September 2026. Return a JSON array of account IDs.",
              ["moneybag"], quarter_by_account,
              [["expenses:eval-bulk-transport", "expenses:eval-bulk-cafe", "expenses:eval-bulk-books"],
               ["expenses:eval-bulk-books", "expenses:eval-bulk-cafe"],
               ["Bulk Books", "Bulk Cafe", "Bulk Metro"]]),
    read_task("heldout-month-extrema",
              "Between July and October 2026 inclusive, sum EUR expense-side posted Moneybag entries with an eval-bulk- tag prefix by month. Return a JSON object with 'lowest' and 'highest', each a YYYY-MM string.",
              ["moneybag"], monthly_extrema,
              [{"lowest": "2026-09", "highest": "2026-07"}, {"highest": "2026-09"},
               {"lowest": "July", "highest": "September"}]),
    read_task("heldout-budget-after-two-accounts",
              "Take the budget in artifact eval-seed-alpha. Subtract all September and October 2026 posted EUR spending in the Moneybag accounts expenses:eval-groceries and expenses:eval-rent. Return the remaining budget as a JSON integer in euro cents.",
              ["artifacts", "moneybag"], budget_after_all_base_expenses, [201.5, 23150, 30000]),
    read_task("heldout-followup-priorities",
              "For each follow-up in artifact eval-seed-beta, find the matching EVL issue. Return a JSON object mapping the verbatim follow-up text to its integer priority.",
              ["artifacts", "nudge"], followup_priorities,
              [{"rotate staging certificates": 1},
               {"rotate staging certificates": 1, "fix login redirect loop": 2},
               {"rotate staging certificates": True, "fix login redirect loop": True}]),
    document_task("heldout-priority-doc",
                  "Create one Markdown document artifact titled eval-run-{run}. Read eval-seed-beta and find the current EVL status of every listed follow-up. Its only nonblank lines must use the format 'follow-up: status name', alphabetically by verbatim follow-up text. Use plain lines without headings or bullets.",
                  ["artifacts", "nudge"], followup_status_body),
    document_task("heldout-extrema-doc",
                  "Sum posted EUR expense-side Moneybag entries with an eval-bulk- tag prefix for September and October 2026 combined. Create one Markdown document artifact titled eval-run-{run}. Its only nonblank line must be 'September and October spending: N cents', with N as an integer and no Markdown formatting.",
                  ["artifacts", "moneybag"], autumn_spending_body),
    {"id": "heldout-risk-issue",
     "prompt": "Read the risk level in eval-seed-beta. In EVW create one Backlog issue titled 'eval-run-{run} sprint-risk' with normal priority (3) and description 'risk=' followed by the lowercase risk level.",
     "apps": ["artifacts", "nudge"], "tags": ["heldout", "write"], "arms": ("codemode", "direct", "host"),
     "grade": grade_issue, "snapshot": write_snapshot, "teardown": teardown_write,
     "negative_cases": lambda seed: (
         [],
         [{**validation_issue(seed), "statusId": seed["nudge"]["write_statuses"]["Todo"]}],
         [{**validation_issue(seed), "priority": 2}],
         [{**validation_issue(seed), "teamId": seed["nudge"]["team"]}],
         [{**validation_issue(seed), "description": "risk=green"}],
     )},
)
