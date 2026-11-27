# /// script
# dependencies = []
# ///
"""Interrupt the GitHub scaffold POST on the study scratch repo without dispatch."""
import json
from secrets import token_hex

import tasks_thirdparty as tasks
from stage2_runner import lock
from stage2_scratch import JOURNAL, direct, restore_scaffold, write_baseline
from thirdparty import MANIFEST, rest


class Interrupted(BaseException):
    pass


def main():
    task = next(task for task in tasks.TASKS if task["id"] == "gh-body")
    evidence = {"dispatched": False}

    def interrupt(service, method, path, data):
        issue = rest(service, method, path, data)
        evidence["number"] = issue["number"]
        raise Interrupted

    with lock(MANIFEST.with_suffix(".lock")):
        tasks.verified_snapshot()
        tasks.rest = interrupt
        context = {"run": token_hex(8), "scaffold_intent": lambda path: evidence.update(intent=path)}
        try:
            task["snapshot"](context)
        except Interrupted:
            path = evidence.pop("intent")
            number = evidence["number"]
            evidence["intent"] = json.loads(path.read_text())
            evidence["open_after_interrupt"] = direct(number)["state"] == "open"
            evidence["creation_receipt_absent"] = not path.with_suffix(".created.json").exists()
            assert evidence["open_after_interrupt"] and evidence["creation_receipt_absent"]
            def readback():
                state = tasks.snapshot()
                candidate = next(row for row in state["write"]["issues"] if row["number"] == number)
                if candidate["state"] == "closed":
                    evidence["unknown_closed_issue_detected"] = candidate in write_baseline(state["write"])["issues"]
                return state

            evidence["restoration_verified"] = restore_scaffold(path, readback)
            assert evidence["restoration_verified"] and evidence["unknown_closed_issue_detected"]
            evidence["reconciled"] = json.loads(path.with_suffix(".reconciled.json").read_text())
            archive = JOURNAL / f"{evidence['intent']['title']}.restored.json"
            evidence["archive_receipt"] = json.loads(archive.read_text())
            evidence["closed_after_restore"] = direct(number)["state"] == "closed"
            assert evidence["closed_after_restore"] and evidence["archive_receipt"]["number"] == number
            tasks.verified_snapshot()
        else:
            raise AssertionError("scaffold interruption did not occur")
        finally:
            tasks.rest = rest
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
