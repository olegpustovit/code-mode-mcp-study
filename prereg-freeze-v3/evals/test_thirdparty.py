import copy
import json
import unittest
from collections import Counter
from unittest.mock import patch

from claude_client import configuration
from run import mcp_flags
from tasks_thirdparty import ACK, PREFIX, TASKS
from thirdparty import STRIPE
from thirdparty_waves import CELLS, blocks


def issue(number, title, state="open", labels=(), milestone=None, comments=(), body="Synthetic scratch issue"):
    return {"number": number, "title": title, "body": body, "state": state,
            "state_reason": "completed" if state == "closed" else None,
            "labels": list(labels), "assignees": [], "locked": False,
            "milestone": milestone, "comments": list(comments)}


def stripe_row(id_, **fields):
    return {"id": id_, "metadata": {"fixture": PREFIX, "slot": "0"} | fields.pop("metadata", {}), **fields}


def states():
    beta = PREFIX + "-beta"
    alpha = PREFIX + "-alpha"
    comment = {"id": 381, "body": "synthetic"}
    bug_urgent = (PREFIX + "-bug", PREFIX + "-urgent")
    empty = {"issues": [], "labels": [], "milestones": []}
    return {
        "github": empty | {"issues": [
            issue(11, PREFIX + "-ticket-a", labels=bug_urgent, milestone=beta, comments=[comment]),
            issue(12, PREFIX + "-ticket-b", "closed", bug_urgent, alpha),
            issue(13, PREFIX + "-ticket-c", milestone=alpha),
            issue(14, "another ticket", labels=bug_urgent, milestone=beta, comments=[comment]),
        ]},
        "write": copy.deepcopy(empty),
        "customers": [stripe_row("cus_1", metadata={"cohort": "blue"}),
                      stripe_row("cus_2", metadata={"slot": "1", "fixture": "other", "cohort": "blue"})],
        "products": [stripe_row("prod_1", active=True, metadata={"family": "kit"}),
                     stripe_row("prod_2", active=False, metadata={"slot": "1", "family": "refill"})],
        "prices": [stripe_row("price_1", currency="usd", unit_amount=900, product="prod_1"),
                   stripe_row("price_2", metadata={"slot": "1"}, currency="eur", unit_amount=725, product="prod_2")],
        "payment_intents": [stripe_row("pi_1", customer="cus_1", currency="eur", status="succeeded", metadata={"channel": "shop"}),
                            stripe_row("pi_2", customer="cus_1", status="requires_payment_method", metadata={"channel": "kiosk"})],
        "charges": [stripe_row("ch_1", customer="cus_1", currency="eur", amount=125, paid=True, refunded=False),
                    stripe_row("ch_2", customer="cus_1", currency="usd", amount=999, paid=True, refunded=True),
                    stripe_row("ch_3", customer="cus_1", currency="eur", amount=50, paid=True, refunded=False)],
    }


READ_EXPECTED = {
    "gh-state-counts": {"open": 2, "closed": 1},
    "gh-urgent-beta": [11],
    "gh-milestone-counts": {PREFIX + "-alpha": 2, PREFIX + "-beta": 1},
    "gh-closed-comments": {"12": 0},
    "gh-overlap": 1,
    "st-customer-currency": {"unset": 1},
    "st-product-states": {"active": 1, "inactive": 1},
    "st-price-currencies": {"eur": 1, "usd": 1},
    "st-eur-max": 725,
    "st-kit-price-count": 1,
    "st-intent-currencies": {"eur": 1},
    "st-charge-totals": {"eur": 175},
}
WRONG = {
    "gh-state-counts": {"open": 3, "closed": 1},
    "gh-urgent-beta": [11, 14],
    "gh-milestone-counts": {PREFIX + "-alpha": 1, PREFIX + "-beta": 1},
    "gh-closed-comments": {},
    "gh-overlap": 2,
    "st-customer-currency": {"unset": 2},
    "st-product-states": {"active": 1, "inactive": 0},
    "st-price-currencies": {"eur": 2, "usd": 1},
    "st-eur-max": 900,
    "st-kit-price-count": 2,
    "st-intent-currencies": {"eur": 1, "usd": 1},
    "st-charge-totals": {"eur": 175, "usd": 999},
}


class ThirdPartyGraders(unittest.TestCase):
    def grade(self, task, before, after, answer):
        with patch("tasks_thirdparty.read_fixtures", return_value={key: after[key] for key in ("github", *STRIPE)}), \
             patch("tasks_thirdparty.github", return_value=after["write"]):
            return task["grade"]({"run": "a1b2c3", "before": before, "answer": answer})[0]

    def test_read_oracles(self):
        reads = [task for task in TASKS if "read" in task["tags"]]
        self.assertEqual({task["id"] for task in reads}, READ_EXPECTED.keys())
        for task in reads:
            with self.subTest(task=task["id"]):
                before = states()
                expected = json.dumps(READ_EXPECTED[task["id"]])
                self.assertTrue(self.grade(task, before, copy.deepcopy(before), expected))
                self.assertFalse(self.grade(task, before, copy.deepcopy(before), json.dumps(WRONG[task["id"]])))
                self.assertFalse(self.grade(task, before, copy.deepcopy(before), "Answer: " + expected))
                drift = copy.deepcopy(before)
                drift["github"]["issues"][3]["body"] = "changed"
                self.assertFalse(self.grade(task, before, drift, expected))

    def test_write_oracles(self):
        writes = [task for task in TASKS if "write" in task["tags"]]
        self.assertEqual(len(writes), 8)
        for task in writes:
            name = task["id"]
            with self.subTest(task=name):
                before = states()
                title = PREFIX + "-" + name + "-a1b2c3"
                if name.startswith("gh") and name != "gh-create":
                    before["write"]["issues"].append(issue(21, title))
                good = copy.deepcopy(before)
                if name == "gh-create":
                    good["write"]["issues"].append(issue(21, title, body="Synthetic follow-up"))
                elif name == "gh-body":
                    good["write"]["issues"][0]["body"] = "Synthetic revised description"
                elif name == "gh-label":
                    good["write"]["issues"][0]["labels"] = ["bug"]
                elif name == "gh-comment":
                    good["write"]["issues"][0]["comments"] = [{"id": 99, "body": "Synthetic review complete"}]
                elif name == "gh-close":
                    good["write"]["issues"][0].update(state="closed", state_reason="completed")
                else:
                    collection = {"st-mark-customer": "customers", "st-mark-product": "products",
                                  "st-mark-price": "prices"}[name]
                    good[collection][0]["metadata"]["study_review"] = "a1b2c3"
                self.assertTrue(self.grade(task, before, good, ACK))
                self.assertFalse(self.grade(task, before, before, ACK))
                self.assertFalse(self.grade(task, before, good, "Done."))
                drift = copy.deepcopy(good)
                drift["write"]["issues"].append(issue(99, "unexpected extra issue"))
                self.assertFalse(self.grade(task, before, drift, ACK))

    def test_mounts_reference_only_study_credentials(self):
        for arm in ("codemode", "direct", "raw", "host"):
            names = {"codemode"} if arm == "codemode" else {"github", "stripe"}
            if arm in ("codemode", "direct"):
                self.assertEqual(set(configuration(arm, "thirdparty")["mcpServers"]), names)
            flags = mcp_flags(arm, pack="thirdparty")
            self.assertEqual({flag.split(".")[1] for flag in flags if flag.startswith("mcp_servers.")}, names)
            self.assertEqual(any("omit_tools_from" in flag for flag in flags), arm == "raw")

    def test_assignment_has_all_cells_balanced_and_rotated(self):
        schedule = list(blocks())
        self.assertEqual(schedule, list(blocks()))
        self.assertEqual(len(schedule), 180)
        for wave in (1, 2, 3):
            for service in ("github", "stripe"):
                for cell, arms in CELLS.items():
                    group = [b for b in schedule if (b["wave"], b["service"], b["cell"]) == (wave, service, cell)]
                    self.assertEqual(len(group), 10)
                    self.assertEqual(len({b["task"] for b in group}), 10)
                    self.assertTrue(all(set(b["arms"]) == set(arms) for b in group))
                    if len(arms) == 2:
                        self.assertEqual(Counter(b["arms"][0] for b in group), dict.fromkeys(arms, 5))
        self.assertEqual(sum(len(block["arms"]) for block in schedule), 420)


def test_scratch_baseline_uses_exact_ids_and_snapshots(tmp_path, monkeypatch):
    import json
    import stage2_scratch
    from thirdparty import fingerprint

    approved = {"number": 1, "title": "cm-stage2-v1-gh-known", "state": "closed"}
    unexpected = {"number": 2, "title": "cm-stage2-v1-gh-unexpected", "state": "closed"}
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({"1": fingerprint(approved)}))
    monkeypatch.setattr(stage2_scratch, "BASELINE", baseline)
    monkeypatch.setattr(stage2_scratch, "JOURNAL", tmp_path / "journal")
    assert stage2_scratch.write_baseline({"issues": [approved, unexpected]}) == {"issues": [unexpected]}
    reopened = approved | {"state": "open"}
    assert stage2_scratch.write_baseline({"issues": [reopened]}) == {"issues": [reopened]}
    changed = approved | {"title": "cm-stage2-v1-gh-changed"}
    assert stage2_scratch.write_baseline({"issues": [changed]}) == {"issues": [changed]}


def test_unknown_scaffold_post_cannot_be_treated_as_no_mutation(tmp_path, monkeypatch):
    import stage2_scratch

    journal = tmp_path / "journal"
    monkeypatch.setattr(stage2_scratch, "JOURNAL", journal)
    before = {"write": {"issues": []}}

    never_posted = stage2_scratch.prepare("scratch-never-posted", before)
    assert stage2_scratch.restore_scaffold(never_posted, lambda: before)

    possibly_posted = stage2_scratch.prepare("scratch-possibly-posted", before)
    stage2_scratch.begin_post(possibly_posted)
    assert not stage2_scratch.restore_scaffold(possibly_posted, lambda: before)
    assert not (journal / "scratch-possibly-posted.restored.json").exists()
