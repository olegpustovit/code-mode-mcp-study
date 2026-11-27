"""Durable receipts for the dedicated GitHub write fixture."""
import json
import os
from pathlib import Path
import time

from stage2_runner import append_entry, now, sync_dir
from thirdparty import WRITE_INTERVAL, fingerprint, gh, github, rest

BASELINE = Path(__file__).with_name("stage2_scratch_baseline.json")
JOURNAL = Path(os.environ.get("STUDY_SCRATCH_JOURNAL", Path.home() / ".local/state/codemode/stage2-scratch"))
REPO = "eval-write"
BODY = "Synthetic scratch issue"


def write_baseline(state):
    archived = json.loads(BASELINE.read_text())
    for path in JOURNAL.glob("*.restored.json"):
        receipt = json.loads(path.read_text())
        if receipt["number"] is not None:
            prior = archived.setdefault(str(receipt["number"]), receipt["sha256"])
            if prior != receipt["sha256"]:
                raise ValueError("conflicting scratch archive receipt")
    return state | {"issues": [row for row in state["issues"]
                               if row["state"] != "closed" or archived.get(str(row["number"])) != fingerprint(row)]}


def prepare(title, before):
    if any(row["title"] == title for row in before["write"]["issues"]):
        raise ValueError("scratch title already exists in the fixture")
    JOURNAL.mkdir(mode=0o700, parents=True, exist_ok=True)
    sync_dir(JOURNAL.parent)
    path = JOURNAL / f"{title}.intent.json"
    append_entry(path, {"title": title, "baseline": fingerprint(before), "at": now()})
    return path


def begin_post(path):
    append_entry(path.with_suffix(".posting.json"), {"at": now()})


def direct(number):
    return rest("github", "GET", gh(REPO, f"/issues/{number}"))


def record_scaffold(path, number):
    intent = json.loads(path.read_text())
    issue = direct(number)
    if (issue["number"] != number or issue["title"] != intent["title"] or issue["body"] != BODY
            or issue["user"]["login"] != "study-actor" or issue["state"] != "open"):
        raise ValueError("scaffold creation readback mismatch")
    append_entry(path.with_suffix(".created.json"), {"number": number, "at": now()})


def restore_scaffold(path, snapshot):
    intent = json.loads(path.read_text())
    state = snapshot()
    title = intent["title"]
    matches = [row for row in state["write"]["issues"] if row["title"] == title]
    created = path.with_suffix(".created.json")
    reconciled = path.with_suffix(".reconciled.json")
    for prior in (created, reconciled):
        if prior.exists() and [row["number"] for row in matches] != [json.loads(prior.read_text())["number"]]:
            return False
    if len(matches) > 1 or fingerprint(without_issue(state, matches[0]["number"] if matches else None)) != intent["baseline"]:
        return False
    if matches:
        number = matches[0]["number"]
        issue = direct(number)
        if (issue["title"] != title or issue["body"] != BODY or issue["user"]["login"] != "study-actor"
                or issue["number"] != number):
            return False
        if not reconciled.exists():
            append_entry(reconciled, {"number": number, "at": now()})
        if issue["state"] == "open":
            time.sleep(WRITE_INTERVAL)
            rest("github", "PATCH", gh(REPO, f"/issues/{number}"), {"state": "closed", "state_reason": "not_planned"})
        if direct(number)["state"] != "closed":
            return False
        state = snapshot()
        if not archive(title, number, state, intent["baseline"]):
            return False
    else:
        if path.with_suffix(".posting.json").exists():
            return False
        restored = JOURNAL / f"{title}.restored.json"
        if not restored.exists():
            append_entry(restored, {"number": None, "at": now()})
    return True


def without_issue(state, number):
    repo = state["write"]
    return state | {"write": repo | {"issues": [row for row in repo["issues"] if row["number"] != number]}}


def archive(title, number, state, baseline):
    if fingerprint(without_issue(state, number)) != baseline:
        return False
    matches = [row for row in state["write"]["issues"] if row["number"] == number]
    if len(matches) != 1 or matches[0]["title"] != title or matches[0]["state"] != "closed":
        return False
    JOURNAL.mkdir(mode=0o700, parents=True, exist_ok=True)
    sync_dir(JOURNAL.parent)
    path = JOURNAL / f"{title}.restored.json"
    record = {"number": number, "sha256": fingerprint(matches[0])}
    if path.exists():
        return all(json.loads(path.read_text()).get(key) == value for key, value in record.items())
    append_entry(path, record | {"at": now()})
    return True
