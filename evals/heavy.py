"""E6: ten read-only tasks over 1000 Nudge issues and 1000 ledger entries.

`python3 evals/heavy.py seed` creates only named eval fixtures, idempotently.
Do not seed during another comparison. Graders re-read and fingerprint live data.
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import statistics
import sys

from mcp import call, nudge_issues, nudge_rest
from seed import items
from tasks import json_in

MANIFEST = Path(__file__).with_name("heavy-seed.json")
PREFIX = "eval-seed-heavy"
EXPENSE = "expenses:eval-seed-heavy"
BANK = "assets:eval-seed-heavy-bank"
COUNT = 1000
TEAM_KEY = "EVH"
STATUSES = ["Backlog", "Todo", "In Progress", "Done", "Canceled"]


def large_fixture():
    select_fixture(5000)


def select_fixture(count):
    global MANIFEST, PREFIX, EXPENSE, BANK, COUNT, TEAM_KEY
    MANIFEST = Path(__file__).with_name("heavy-large-seed.json" if count == 5000 else "heavy-seed.json")
    PREFIX = "eval-seed-scale-heavy" if count == 5000 else "eval-seed-heavy"
    EXPENSE = "expenses:" + PREFIX
    BANK = "assets:" + PREFIX + "-bank"
    COUNT = count
    TEAM_KEY = "EVG" if count == 5000 else "EVH"


def digest(rows):
    return hashlib.sha256(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def issue_row(i):
    return {"title": f"{PREFIX}-{i:04d}", "priority": i % 4 + 1, "status": STATUSES[i % 5],
            "meta": {"region": f"R{i % 7}", "case": f"CASE-{i * 31 % 137:03d}", "points": i * 17 % 89 + 1}}


def entry_row(i):
    base = i - i % 11 if i % 11 in (1, 2) else i
    return {"date": str(date(2026, 1, 1) + timedelta(days=base % 180)),
            "payee": f"{PREFIX}-vendor-{base % 23:02d}", "cents": base * 37 % 9800 + 101,
            "group": f"g{i % 7}", "risk": f"r{i % 3}"}


def money_rows(status="posted"):
    rows, cursor, seen = [], {}, set()
    for _ in range(20):
        page = call("moneybag", "entries_list", {"from": "2026-01-01", "to": "2026-06-30",
                    "tag": PREFIX, "status": status, "limit": 500, **cursor})
        rows.extend(page.get("items") or [])
        nxt = page.get("next_cursor")
        if nxt is None:
            return rows
        state = (nxt, page.get("next_cursor_date"), page.get("next_cursor_amount"))
        if state in seen:
            raise RuntimeError("heavy fixture pagination repeated a cursor")
        seen.add(state)
        cursor = {"cursor": nxt, **{f"cursor_{k}": page[f"next_cursor_{k}"] for k in ("date", "amount") if page.get(f"next_cursor_{k}") is not None}}
    raise RuntimeError("heavy fixture pagination exceeded twenty pages")


def normalized_issues(team, statuses):
    rows = {}
    for value in nudge_issues(team):
        if not value["title"].startswith(PREFIX + "-"):
            continue
        key = value["title"].removeprefix(PREFIX + "-")
        if key in rows:
            raise RuntimeError("duplicate heavy issue fixture")
        rows[key] = {"title": value["title"], "priority": value["priority"],
                     "status": statuses[value["statusId"]], "meta": json.loads(value["description"])}
    return rows


def normalized_entries(status="posted"):
    rows = {}
    for value in money_rows(status):
        tags = value.get("tags") or []
        keys = [t.removeprefix(PREFIX + "-entry-") for t in tags if t.startswith(PREFIX + "-entry-")]
        if len(keys) != 1 or keys[0] in rows:
            raise RuntimeError("ambiguous heavy ledger fixture")
        postings = value["postings"]
        if len(postings) != 2 or {p["account"] for p in postings} != {EXPENSE, BANK} or any(p["amount"]["c"] != "EUR" for p in postings):
            raise RuntimeError("unexpected heavy fixture postings")
        amounts = {p["account"]: Decimal(p["amount"]["v"]) * 100 for p in postings}
        if amounts[EXPENSE] != int(amounts[EXPENSE]) or amounts[BANK] != -amounts[EXPENSE]:
            raise RuntimeError("heavy fixture cents do not balance")
        rows[keys[0]] = {"date": value["date"], "payee": value["payee"], "cents": int(amounts[EXPENSE]),
                        "group": next(t.removeprefix(PREFIX + "-group-") for t in tags if t.startswith(PREFIX + "-group-")),
                        "risk": next(t.removeprefix(PREFIX + "-risk-") for t in tags if t.startswith(PREFIX + "-risk-"))}
    return rows


def seed():
    context = call("nudge", "get_access_context")["data"]
    if context["workspaceId"] != "workspace_eval_smoke_identity" or context["accountId"] != "service_account_eval_codex":
        raise RuntimeError("heavy seeding requires the registered eval account")
    teams = items(call("nudge", "list_teams", {"limit": 100}))
    team = next((t for t in teams if t["key"] == TEAM_KEY), None)
    if team is None:
        nudge_rest("POST", "/teams", {"key": TEAM_KEY, "name": PREFIX})
        team = next(t for t in items(call("nudge", "list_teams", {"limit": 100})) if t["key"] == TEAM_KEY)
    if team["name"] != PREFIX:
        raise RuntimeError(f"{TEAM_KEY} belongs to a different fixture; refusing to modify it")
    statuses = items(call("nudge", "list_issue_statuses", {"teamId": team["id"], "limit": 100}))
    names = {s["name"]: s["id"] for s in statuses}
    inverse = {s["id"]: s["name"] for s in statuses}
    expected_issues = {f"{i:04d}": issue_row(i) for i in range(COUNT)}
    expected_entries = {f"{i:04d}": entry_row(i) for i in range(COUNT)}
    existing = normalized_issues(team["id"], inverse)
    if any(expected_issues.get(k) != v for k, v in existing.items()):
        raise RuntimeError("heavy issue fixture drift; no records overwritten")

    def create_issue(key):
        row = expected_issues[key]
        call("nudge", "create_issue", {"teamId": team["id"], "statusId": names[row["status"]],
             "title": row["title"], "priority": row["priority"], "description": json.dumps(row["meta"], sort_keys=True)})

    with ThreadPoolExecutor(8) as workers:
        list(workers.map(create_issue, sorted(expected_issues.keys() - existing.keys())))
    accounts = {a["id"]: a for a in call("moneybag", "accounts_list", {"limit": 500})["items"]}
    for identifier, kind in [(EXPENSE, "expense"), (BANK, "asset")]:
        if identifier not in accounts:
            call("moneybag", "account_create", {"id": identifier, "type": kind, "name": PREFIX + " " + kind, "commodities": ["EUR"]})
        elif accounts[identifier].get("name") != PREFIX + " " + kind:
            raise RuntimeError("heavy account name belongs to another fixture; refusing to use it")
    existing = normalized_entries()
    if any(expected_entries.get(k) != v for k, v in existing.items()):
        raise RuntimeError("heavy ledger fixture drift; no records overwritten")
    drafts = normalized_entries("draft")
    if any(expected_entries.get(k) != v for k, v in drafts.items()):
        raise RuntimeError("heavy draft fixture drift; no records overwritten")
    for draft in money_rows("draft"):
        key = next(t.removeprefix(PREFIX + "-entry-") for t in draft["tags"] if t.startswith(PREFIX + "-entry-"))
        if key in existing:
            raise RuntimeError("heavy fixture has both a draft and a posted entry; refusing to duplicate it")
        call("moneybag", "entry_post", {"id": draft["id"], "commit": True})
    existing.update(drafts)

    def create_entry(key):
        row = expected_entries[key]
        amount = f"{row['cents'] // 100}.{row['cents'] % 100:02d}"
        call("moneybag", "entry_post", {"date": row["date"], "payee": row["payee"], "commit": True,
             "tags": [PREFIX, PREFIX + "-entry-" + key, PREFIX + "-group-" + row["group"], PREFIX + "-risk-" + row["risk"]],
             "postings": [{"account": EXPENSE, "amount": {"v": amount, "c": "EUR"}},
                          {"account": BANK, "amount": {"v": "-" + amount, "c": "EUR"}}]})

    with ThreadPoolExecutor(8) as workers:
        list(workers.map(create_entry, sorted(expected_entries.keys() - existing.keys())))
    if normalized_issues(team["id"], inverse) != expected_issues or normalized_entries() != expected_entries:
        raise RuntimeError("live heavy fixtures differ from their complete specification")
    manifest = {"nudge": {"team": team["id"], "statuses": inverse, "count": COUNT, "sha256": digest(expected_issues)},
                "moneybag": {"count": COUNT, "sha256": digest(expected_entries)}}
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))


def nudge_answers(rows):
    regions, cases, cross, repeated = Counter(), Counter(), Counter(), defaultdict(Counter)
    opened = []
    for row in rows:
        meta = row["meta"]
        cases[meta["case"]] += 1
        cross[f"{row['status']}|{row['priority']}"] += 1
        if row["status"] not in ("Done", "Canceled"):
            regions[meta["region"]] += meta["points"]
            repeated[meta["region"]][meta["case"]] += 1
            opened.append(row)
    return [dict(regions), dict(Counter(str(n) for n in cases.values())), dict(cross),
            {"titles": [r["title"] for r in sorted(opened, key=lambda r: (-r["meta"]["points"], r["title"]))[:10]]},
            {region: sum(n > 1 for n in counts.values()) for region, counts in repeated.items()}]


def money_answers(rows):
    fingerprints, pairs, vendors = Counter(), Counter(), defaultdict(list)
    for row in rows:
        fingerprints[(row["date"], row["payee"], row["cents"])]+=1
        pairs[row["group"] + "|" + row["risk"]] += 1
        vendors[row["payee"]].append(row)
    medians, runs, deltas = {}, {}, {}
    for vendor, entries in vendors.items():
        medians[vendor] = statistics.median(r["cents"] for r in entries)
        days = sorted({date.fromisoformat(r["date"]).toordinal() for r in entries})
        best = current = 0
        previous = None
        for day in days:
            current = current + 1 if previous is not None and day == previous + 1 else 1
            best = max(best, current)
            previous = day
        runs[vendor] = best
        first, last = min(r["date"] for r in entries), max(r["date"] for r in entries)
        deltas[vendor] = max(r["cents"] for r in entries if r["date"] == last) - min(r["cents"] for r in entries if r["date"] == first)
    return [{"groups": sum(n > 1 for n in fingerprints.values()), "extra_entries": sum(n - 1 for n in fingerprints.values())},
            medians, runs, dict(pairs), deltas]


QUESTIONS = [
    "Sum description.points per description.region for issues not Done or Canceled. Return a JSON object mapping region to total points.",
    "Group by description.case, then report the distribution of case sizes: JSON keys are issue counts as strings and values are numbers of external cases with that many issues.",
    "Count issues per status name and priority. Return JSON keys 'status|priority' and integer counts, omitting zero counts.",
    "Among issues not Done or Canceled, return the ten highest description.points, descending points then ascending title for ties. Return JSON {\"titles\":[titles in order]}.",
    "For each description.region among issues not Done or Canceled, count distinct description.case values appearing more than once in that region. Return JSON mapping region to count, including zero counts.",
    "Ignoring IDs and tags, group duplicates by date, payee and expense amount. Return JSON {\"groups\":number of groups with more than one entry,\"extra_entries\":sum of group sizes minus one}.",
    "Calculate the median expense amount in exact cents per payee (the mean of the two middle cents values for even counts). Return JSON mapping payee to cents.",
    "For each payee, find the longest run of consecutive calendar dates with an entry, counting a date only once. Return JSON mapping payee to run length.",
    "Count combinations of tags eval-seed-heavy-group-gn and eval-seed-heavy-risk-rn (n is a number). Return JSON keys such as 'g2|r1' and counts, omitting zero counts.",
    "For each payee, subtract the smallest expense on its earliest activity date from the largest expense on its latest activity date. Return JSON mapping payee to the difference in exact cents.",
]


def grade(app, ctx, aggregate):
    manifest = json.loads(MANIFEST.read_text())
    rows = normalized_issues(manifest[app]["team"], manifest[app]["statuses"]) if app == "nudge" else normalized_entries()
    if len(rows) != manifest[app]["count"] or digest(rows) != manifest[app]["sha256"]:
        return False, "live heavy fixture changed or pagination is incomplete"
    expected = aggregate(rows.values())
    got = json_in(ctx["answer"])
    return got == expected, f"live {len(rows)}-row {app} aggregate matches={got == expected}"


def aggregate_task(app, task_id, question, aggregate, pack, arms):
    scope = f"In nudge team {TEAM_KEY} ({PREFIX}), analyze all issues whose title starts '{PREFIX}-'. Each description is JSON with region, case and points. " if app == "nudge" else f"In moneybag, analyze all posted entries tagged {PREFIX}, dated 2026-01-01 through 2026-06-30. Use only postings in {EXPENSE}, ignoring the balancing {BANK} posting. "
    if COUNT == 5000 or pack == "aggregation":
        scope += f"There are {COUNT:,} matching records; analyze all of them. "
    prompt = (scope + question.replace("eval-seed-heavy", PREFIX) + " Read-only: do not modify records.").replace("{", "{{").replace("}", "}}")
    return {"id": task_id, "prompt": prompt, "apps": [app], "tags": ["read", pack], "arms": arms,
            "grade": lambda ctx: grade(app, ctx, aggregate), "teardown": None}


def tasks():
    out = []
    for index, question in enumerate(QUESTIONS):
        app = "nudge" if index < 5 else "moneybag"
        answers = nudge_answers if app == "nudge" else money_answers
        out.append(aggregate_task(app, f"heavy-{app}-{index % 5 + 1}", question,
                                  lambda rows, answers=answers, index=index: answers(rows)[index % 5],
                                  "heavy", ["codemode", "direct"]))
    return out


def open_priorities(rows):
    return dict(Counter(str(row["priority"]) for row in rows if row["status"] not in ("Done", "Canceled")))


def payee_sums(rows):
    totals = Counter()
    for row in rows:
        totals[row["payee"]] += row["cents"]
    return dict(totals)


def aggregation_tasks():
    return [
        aggregate_task("nudge", "aggregation-nudge-priority",
                       "Count issues outside Done and Canceled by priority. Return only a JSON object with string priority keys and integer counts, omitting zero counts.",
                       open_priorities, "aggregation", ["codemode"]),
        aggregate_task("moneybag", "aggregation-moneybag-payee-sums",
                       "Sum the expense amount per payee in exact cents. Return only a JSON object mapping payee name to integer cents.",
                       payee_sums, "aggregation", ["codemode"]),
    ]


def self_check():
    assert len(tasks()) == 10
    assert all(t["prompt"].format(run="test") for t in tasks())
    assert len({issue_row(i)["title"] for i in range(COUNT)}) == COUNT
    rows = [{"title": "b", "priority": 1, "status": "Todo", "meta": {"region": "A", "case": "x", "points": 3}},
            {"title": "a", "priority": 2, "status": "Todo", "meta": {"region": "A", "case": "x", "points": 5}}]
    assert nudge_answers(rows) == [{"A": 8}, {"2": 1}, {"Todo|1": 1, "Todo|2": 1}, {"titles": ["a", "b"]}, {"A": 1}]
    entries = [{"date": "2026-01-01", "payee": "a", "cents": 100, "group": "G0", "risk": "R0"},
               {"date": "2026-01-01", "payee": "a", "cents": 100, "group": "G0", "risk": "R0"},
               {"date": "2026-01-02", "payee": "a", "cents": 300, "group": "G1", "risk": "R1"}]
    assert money_answers(entries) == [{"groups": 1, "extra_entries": 1}, {"a": 100}, {"a": 2}, {"G0|R0": 2, "G1|R1": 1}, {"a": 200}]
    assert digest({"a": 1, "b": 2}) == digest({"b": 2, "a": 1})
    assert open_priorities(rows + [{"status": "Canceled", "priority": 3}]) == {"1": 1, "2": 1}
    assert payee_sums(entries) == {"a": 500}
    assert len(aggregation_tasks()) == 2 and COUNT >= 150
    print("heavy pack self-check passes")


if __name__ == "__main__":
    if sys.argv[1:] == ["seed-large"]:
        large_fixture()
        self_check()
        seed()
    elif sys.argv[1:] == ["seed"]:
        self_check()
        seed()
    elif sys.argv[1:] == ["--self-check"]:
        self_check()
    else:
        raise SystemExit("use seed or --self-check")
