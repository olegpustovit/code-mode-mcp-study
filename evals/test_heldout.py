# /// script
# requires-python = ">=3.11"
# ///
"""Offline prompt and grader contracts for the prospective held-out pack."""
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import tasks
import tasks_heldout as heldout

SEED = json.loads(Path(__file__).with_name("seed.json").read_text())
RUN = "validation"
TITLE = f"eval-run-{RUN}"

READ_ANSWERS = {
    "heldout-issue-filter": ["EVL-136", "EVL-156", "EVL-4"],
    "heldout-issue-source": {"eval-seed": 5, "eval-bulk": 18},
    "heldout-vendor-contact": {"contact": "Dana", "company": "Example Corp"},
    "heldout-account-ranking": ["expenses:eval-bulk-books", "expenses:eval-bulk-cafe",
                                "expenses:eval-bulk-transport"],
    "heldout-month-extrema": {"lowest": "2026-07", "highest": "2026-09"},
    "heldout-budget-after-two-accounts": 20150,
    "heldout-followup-priorities": {"fix login redirect loop": 1, "rotate staging certificates": 1},
}

DOC_BODIES = {
    "heldout-priority-doc": "fix login redirect loop: In Progress\nrotate staging certificates: Todo",
    "heldout-extrema-doc": "September and October spending: 38100 cents",
}


class Heldout(unittest.TestCase):
    def test_read_tasks(self):
        reads = [task for task in heldout.TASKS if "read" in task["tags"]]
        self.assertEqual(set(READ_ANSWERS), {task["id"] for task in reads})
        for task in reads:
            answer = json.dumps(READ_ANSWERS[task["id"]])
            self.assertGreaterEqual(len(task["negative_cases"]), 3)
            cases = [(answer, True), (f"```JSON\n{answer}\n```", True),
                     (f"Here is the answer: {answer}", False)]
            cases.extend((wrong, False) for wrong in task["negative_cases"])
            for body, expected in cases:
                with self.subTest(task=task["id"], body=body):
                    self.assertEqual(task["grade"]({"seed": SEED, "answer": body})[0], expected)

    def test_json_preserves_strings_and_rejects_duplicate_keys(self):
        value = {"link": "https://example.test/docs", "note": "**keep** `literal`"}
        self.assertTrue(heldout.exact_json(json.dumps(value), value))
        self.assertFalse(heldout.exact_json('{"n": 1, "n": 1}', {"n": 1}))

    def test_write_tasks(self):
        writes = [task for task in heldout.TASKS if "write" in task["tags"]]
        self.assertEqual(set(DOC_BODIES) | {"heldout-risk-issue"}, {task["id"] for task in writes})
        for task in writes:
            before = {
                "artifacts": [{"id": "alpha", "title": "eval-seed-alpha", "version": 1}],
                "evl": [{"id": "read", "title": "eval-seed: sample", "priority": 2}],
                "evw": [{"id": "existing", "title": "existing issue"}],
            }
            body = DOC_BODIES.get(task["id"], "")
            collection = "artifacts" if body else "evw"
            nudge = SEED["nudge"]
            target = {"id": "target", "title": TITLE}
            if body:
                target["kind"] = "doc"
            if not body:
                target.update(title=f"{TITLE} sprint-risk", teamId=nudge["write_team"],
                              statusId=nudge["write_statuses"]["Backlog"], priority=3,
                              description="risk=amber")
            after = deepcopy(before)
            after[collection].append(target)
            cases = [("correct", after, body, True)]
            for case, name, row in (
                ("duplicate", collection, {**target, "id": "extra", "title": f"{TITLE}: duplicate"}),
                ("unscoped extra", "artifacts", {"id": "extra", "title": "untagged artifact"}),
                ("wrong team", "evl", {"id": "extra", "title": f"{TITLE}: wrong team"}),
            ):
                wrong = deepcopy(after)
                wrong[name].append(row)
                cases.append((case, wrong, body, False))
            for name in before:
                wrong = deepcopy(after)
                wrong[name][0]["title"] = "mutated fixture"
                cases.append((f"mutated {name}", wrong, body, False))
            cases.append(("missing target", before, body, False))
            wrong = deepcopy(after)
            wrong[collection][-1]["title"] += " extra"
            cases.append(("wrong title", wrong, body, False))
            if body:
                cases.append(("extra heading", after, "# Heading\n" + body, False))
                wrong = deepcopy(after)
                wrong[collection][-1]["kind"] = "page"
                cases.append(("wrong artifact kind", wrong, body, False))
            else:
                for rows in task["negative_cases"](SEED):
                    wrong = deepcopy(before)
                    wrong["evw"].extend({"id": "target", **row} for row in rows)
                    cases.append(("wrong issue state", wrong, body, False))
            for case, state, markdown, expected in cases:
                with (self.subTest(task=task["id"], case=case),
                      patch.object(heldout, "artifact_rows", return_value=state["artifacts"]),
                      patch.object(heldout, "nudge_issues", side_effect=lambda team: state[
                          "evl" if team == nudge["team"] else "evw"]),
                      patch.object(heldout, "call", return_value={"markdown": markdown})):
                    self.assertEqual(task["grade"]({"run": RUN, "seed": SEED, "before": before})[0], expected)

    def test_find_doc_reaches_matching_title_on_next_page(self):
        first = {"artifacts": [{"id": "other", "title": TITLE + " extra"}], "next": "next/1"}
        second = {"artifacts": [{"id": "target", "title": TITLE}], "next": None}
        with (patch.object(tasks, "call", return_value=first),
              patch.object(tasks, "token", return_value="fixture"),
              patch.object(tasks, "urlopen", return_value=BytesIO(json.dumps(second).encode())) as request):
            self.assertEqual(tasks.find_doc(TITLE), second["artifacts"])
            self.assertIn("cursor=next%2F1", request.call_args.args[0].full_url)


if __name__ == "__main__":
    unittest.main(verbosity=2)
