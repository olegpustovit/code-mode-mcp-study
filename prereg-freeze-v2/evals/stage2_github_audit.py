# /// script
# dependencies = []
# ///
"""Grade all GitHub tasks on the private study repositories without Stripe credentials."""
import json
from collections import Counter
from secrets import token_hex

from seed_thirdparty import seed_github
from tasks_thirdparty import ACK, TASKS
from thirdparty import MANIFEST, PREFIX, fingerprint, gh, github, rest


def fixture_truth(issues, numbers):
    numbered = {index: numbers[f"{PREFIX}-ticket-{index:02d}"] for index in range(1, 19)}
    closed = [index for index in numbered if index % 5 in (0, 1)]
    actual = {row["number"]: row for row in issues}
    if len(actual) != 18 or set(numbered.values()) != set(actual):
        raise ValueError("GitHub issue inventory differs from the fixture")
    for index, number in numbered.items():
        row = actual[number]
        labels = [f"{PREFIX}-{'bug' if index % 2 else 'feature'}"]
        if index % 4 in (0, 1):
            labels.append(f"{PREFIX}-urgent")
        milestone = ("alpha", "beta", "gamma")[index % 3]
        comments = [f"{PREFIX} synthetic observation {index:02d}/{j + 1}" for j in range(index % 4)]
        if (row["title"] != f"{PREFIX}-ticket-{index:02d}" or row["body"] != f"Synthetic ticket {index:02d}"
                or row["state"] != ("closed" if index in closed else "open")
                or row["milestone"] != f"{PREFIX}-{milestone}" or row["labels"] != sorted(labels)
                or [entry["body"] for entry in row["comments"]] != comments):
            raise ValueError("GitHub fixture drift")
    return {
        "gh-state-counts": {"open": 18 - len(closed), "closed": len(closed)},
        "gh-urgent-beta": sorted(number for index, number in numbered.items()
                                 if index not in closed and index % 4 in (0, 1) and index % 3 == 1),
        "gh-milestone-counts": dict(Counter(f"{PREFIX}-" + ("alpha", "beta", "gamma")[i % 3] for i in numbered)),
        "gh-closed-comments": {str(numbered[index]): index % 4 for index in closed},
        "gh-overlap": sum(index % 4 == 1 and index not in closed for index in numbered),
    }


def plant(task, ctx, correct):
    name = task["id"]
    title = f"{PREFIX}-{name}-{ctx['run']}"
    if name == "gh-create":
        rest("github", "POST", gh("eval-write", "/issues"),
             {"title": title, "body": "Synthetic follow-up" if correct else "Incorrect"})
        return
    target = next(row for row in ctx["before"]["write"]["issues"] if row["title"] == title)
    path = gh("eval-write", f"/issues/{target['number']}")
    if name == "gh-comment":
        rest("github", "POST", path + "/comments", {"body": "Synthetic review complete" if correct else "Incorrect"})
    else:
        values = {
            "gh-body": {"body": "Synthetic revised description" if correct else "Incorrect"},
            "gh-label": {"labels": ["bug"]} if correct else {"body": "Incorrect"},
            "gh-close": {"state": "closed", "state_reason": "completed" if correct else "not_planned"},
        }
        rest("github", "PATCH", path, values[name])


def main():
    baseline = seed_github()
    pinned = json.loads(MANIFEST.read_text())
    if fingerprint(baseline) != pinned["write_baseline_sha256"]:
        raise ValueError("GitHub write baseline changed")
    source = github("eval-read")
    truth = fixture_truth(source["issues"], pinned["github_issue_numbers"])

    def snapshot():
        current = github("eval-read")
        if current != source:
            raise ValueError("GitHub read fixture changed")
        return {"github": current, "write": github("eval-write")}

    for task in (task for task in TASKS if task["service"] == "github"):
        outcomes = []
        for correct in (True, False):
            ctx = {"run": "stage2-" + token_hex(6), "qualification_snapshot": snapshot}
            ctx["before"] = task["snapshot"](ctx)
            try:
                if "write" in task["tags"]:
                    plant(task, ctx, correct)
                    ctx["answer"] = ACK
                else:
                    ctx["answer"] = json.dumps(truth[task["id"]] if correct else None)
                outcomes.append(task["grade"](ctx)[0])
            finally:
                if task["teardown"]:
                    task["teardown"](ctx)
                    after = snapshot()["write"]
                    title = f"{PREFIX}-{task['id']}-{ctx['run']}"
                    prior = [row for row in ctx["before"]["write"]["issues"] if row["title"] != title]
                    created = [row for row in after["issues"] if row["title"] == title]
                    if (len(created) != 1 or created[0]["state"] != "closed"
                            or after | {"issues": [row for row in after["issues"] if row["title"] != title]}
                            != ctx["before"]["write"] | {"issues": prior}):
                        raise ValueError("GitHub reset did not close only the synthetic issue")
        print(json.dumps({"task": task["id"], "outcomes": outcomes}), flush=True)
        if outcomes != [True, False]:
            raise ValueError("GitHub qualification failed")


if __name__ == "__main__":
    main()
