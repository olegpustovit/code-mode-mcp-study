# /// script
# dependencies = []
# ///
"""Exercise every third-party grader against planted variants of current fixture state."""
from collections import Counter
from copy import deepcopy
import json
from unittest.mock import patch

import tasks_thirdparty as tasks
from stage2_github_audit import fixture_truth
from thirdparty import MANIFEST, PREFIX


def stripe_truth(state):
    rows = {name: [row for row in state[name] if row["metadata"].get("fixture") == PREFIX]
            for name in tasks.STRIPE}
    charges = Counter()
    for charge in rows["charges"]:
        if charge["paid"] and not charge["refunded"]:
            charges[charge["currency"]] += charge["amount"]
    kit = {row["id"] for row in rows["products"] if row["metadata"]["family"] == "kit"}
    return {
        "st-customer-currency": Counter(row["currency"] or "unset" for row in rows["customers"]),
        "st-product-states": {name: len([row for row in rows["products"] if row["active"] == flag]) for name, flag in (("active", True), ("inactive", False))},
        "st-price-currencies": Counter(row["currency"] for row in rows["prices"]),
        "st-eur-max": sorted(row["unit_amount"] for row in rows["prices"] if row["currency"] == "eur")[-1],
        "st-kit-price-count": len([row for row in rows["prices"] if row["currency"] == "usd" and row["product"] in kit]),
        "st-intent-currencies": Counter(row["currency"] for row in rows["payment_intents"] if row["status"] == "succeeded"),
        "st-charge-totals": charges,
    }


def negative_answer(value):
    if isinstance(value, dict):
        key = next(iter(value))
        return {**value, key: value[key] + 1}
    if isinstance(value, list):
        return value + [9_999_999]
    return value + 1


def issue(number, title, body):
    return {"number": number, "title": title, "body": body, "labels": [], "assignees": [],
            "milestone": None, "state": "open", "state_reason": None, "locked": False, "comments": []}


def audit(task, base, truth):
    task_id = task["id"]
    run = "audit-only"
    title = f"{PREFIX}-{task_id}-{run}"
    before = deepcopy(base)
    state = before
    next_number = max((row["number"] for row in before["write"]["issues"]), default=0) + 1

    def create_scaffold(service, method, path, data):
        assert (service, method, data["title"]) == ("github", "POST", title)
        before["write"]["issues"].append(issue(next_number, title, "Synthetic scratch issue"))

    def current():
        return deepcopy(state)

    ctx = {"run": run, "qualification_snapshot": current}
    with patch.object(tasks, "rest", side_effect=create_scaffold), patch.object(tasks.time, "sleep"):
        ctx["before"] = task["snapshot"](ctx)
    good = deepcopy(before)
    if "read" in task["tags"]:
        answer = truth[task_id]
        side_effect = deepcopy(good)
        side_effect["write"]["issues"].append(issue(next_number, "unrelated title", "unexpected write"))
        truncated = (dict(list(answer.items())[:-1]) if isinstance(answer, dict)
                     else answer[:-1] if isinstance(answer, list) else max(0, answer - 1))
        substantive = negative_answer(answer)
        return grade_cases(task, ctx, [
            ("correct", good, json.dumps(answer)),
            ("wrong result", good, json.dumps(substantive)),
            ("missing result or wrong aggregate", good, json.dumps(truncated if truncated != answer else answer + 2)),
            ("nominal read changed state", side_effect, json.dumps(answer)),
        ])

    wrong = deepcopy(good)
    if task["service"] == "github":
        if task_id == "gh-create":
            good["write"]["issues"].append(issue(next_number, title, "Synthetic follow-up"))
            wrong["write"]["issues"].append(issue(next_number, title, "Wrong body"))
        else:
            updates = {
                "gh-body": {"body": "Synthetic revised description"},
                "gh-label": {"labels": ["bug"]},
                "gh-comment": {"comments": [{"id": 90001, "body": "Synthetic review complete"}]},
                "gh-close": {"state": "closed", "state_reason": "completed"},
            }
            good["write"]["issues"][-1].update(updates[task_id])
            wrong["write"]["issues"][-1]["body"] = "Unrequested body"
    else:
        collection = {"customer": "customers", "product": "products", "price": "prices"}[task_id.split("-")[-1]]
        for candidate, value in ((good, run), (wrong, "incorrect")):
            target = next(row for row in candidate[collection] if row["metadata"].get("fixture") == PREFIX
                          and row["metadata"].get("slot") == "0")
            target["metadata"]["study_review"] = value
    extra = deepcopy(good)
    extra["write"]["issues"].append(issue(next_number + 1, "unrelated title", "extra mutation"))
    changed = deepcopy(good)
    changed["github"]["issues"][0]["body"] = "unexpected edit"
    return grade_cases(task, ctx, [("correct", good, tasks.ACK), ("wrong state", wrong, tasks.ACK),
                                   ("extra object", extra, tasks.ACK), ("existing object edit", changed, tasks.ACK)])


def grade_cases(task, ctx, cases):
    report = [{"case": name, "pass": task["grade"](ctx | {
        "answer": answer, "qualification_snapshot": lambda: after,
    })[0]} for name, after, answer in cases]
    if [item["pass"] for item in report] != [True, False, False, False]:
        raise ValueError(f"grader qualification failed: {task['id']}")
    return report


def main():
    state = tasks.verified_snapshot()
    bound = json.loads(MANIFEST.read_text())
    truth = fixture_truth(state["github"]["issues"], bound["github_issue_numbers"]) | stripe_truth(state)
    for task in tasks.TASKS:
        print(json.dumps({"task": task["id"], "scripted_cases": audit(task, state, truth)}), flush=True)


if __name__ == "__main__":
    main()
