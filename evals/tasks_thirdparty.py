"""Twenty third-party tasks with REST oracles and explicit allowed state changes."""
import copy
import json
import time

from thirdparty import GITHUB_OWNER, PREFIX, STRIPE, fingerprint, fixture_expectations, fixture_receipt, gh, github, read_fixtures, rest

TASKS = []
REPO = f"{GITHUB_OWNER}/eval-read"
READ_GH = f"In {REPO}, consider only issues with titles starting {PREFIX}-ticket-. "
ACK = "DONE"


def bucket(rows, key):
    return {name: sum(row[key] == name for row in rows)
            for name in sorted({row[key] for row in rows})}


def snapshot():
    return read_fixtures() | {"write": github("eval-write")}


def verified_snapshot():
    state = snapshot()
    receipt = fixture_expectations()
    if fixture_receipt(state)["sha256"] != receipt["sha256"]:
        raise ValueError("the immutable read fixture fingerprint changed")
    from stage2_scratch import write_baseline
    if fingerprint(write_baseline(state["write"])) != receipt["write_baseline_sha256"]:
        raise ValueError("GitHub write fixture baseline changed")
    return state


def restoration_state(state, task, run):
    if not task.startswith("gh-") or "write" not in state:
        return state
    title = f"{PREFIX}-{task}-{run}"
    write = state["write"]
    return state | {"write": write | {"issues": [row for row in write["issues"] if row["title"] != title]}}


def restoration_verified(state, task, run, baseline):
    if task.startswith("gh-"):
        title = f"{PREFIX}-{task}-{run}"
        retained = [row for row in state["write"]["issues"] if row["title"] == title]
        if len(retained) > 1 or any(row["state"] != "closed" for row in retained):
            return False
    if task.startswith("gh-") and retained:
        from stage2_scratch import archive
        return archive(title, retained[0]["number"], state, baseline)
    return fingerprint(state) == baseline


def fixture_evidence(state, service):
    if service == "github":
        repos = {REPO: state["github"], f"{GITHUB_OWNER}/eval-write": state["write"]}
        ids = {repo: {"issues": [issue["number"] for issue in snapshot["issues"]],
                      "comments": [comment["id"] for issue in snapshot["issues"]
                                   for comment in issue["comments"]]}
               for repo, snapshot in repos.items()}
        hashes = {repo: fingerprint(snapshot) for repo, snapshot in repos.items()}
        fixture_hash = hashes[REPO]
    else:
        collections = {name: [row for row in state[name] if row["metadata"].get("fixture") == PREFIX]
                       for name in STRIPE}
        ids = {name: [row["id"] for row in rows] for name, rows in collections.items()}
        hashes = {name: fingerprint(rows) for name, rows in collections.items()}
        fixture_hash = fingerprint(collections)
    return {"sandbox_object_ids": ids, "fixture_hashes": hashes, "fixture_hash": fixture_hash}


def exact_json(answer, expected):
    try:
        decoded = json.loads(answer, object_pairs_hook=unique_object)
        return json.dumps(decoded, sort_keys=True) == json.dumps(expected, sort_keys=True)
    except ValueError:
        return False


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result


def register(task_id, service, kind, prompt, setup, judge, teardown=None):
    def grade(ctx):
        after = ctx.get("qualification_snapshot", snapshot)()
        ctx["state_hashes"] = {"before": fingerprint(ctx["before"]), "after": fingerprint(after)}
        if ctx.get("record_fixture_evidence"):
            ctx["fixture_evidence"]["after"] = fixture_evidence(after, service)
        state_ok = judge(ctx, after)
        ctx["unexpected_state"] = not state_ok and after != ctx["before"]
        answer_ok = (ctx["answer"].strip() == ACK) if kind == "write" else state_ok
        ok = state_ok and answer_ok
        return ok, "exact answer and REST state matched" if ok else "answer or REST state differed"

    TASKS.append(dict(id=task_id, service=service, tags=[service, kind],
                      prompt=prompt, snapshot=setup, grade=grade, teardown=teardown,
                      arms=["codemode", "direct"]))


def read(task_id, service, question, oracle, selectors=()):
    def selected(state):
        if service == "github":
            return [row for row in state["github"]["issues"]
                    if row["title"].startswith(PREFIX + "-ticket-")]
        result = {name: [row for row in state[name] if row["metadata"].get("fixture") == PREFIX]
                  for name in STRIPE}
        for collection, parent in (("prices", "product"), ("payment_intents", "customer"), ("charges", "customer")):
            ids = {row["id"] for row in result[parent + "s"]}
            result[collection] = [row for row in result[collection] if row[parent] in ids]
        return result

    def setup(ctx):
        return ctx.get("qualification_snapshot", verified_snapshot)()

    def judge(ctx, after):
        return after == ctx["before"] and exact_json(ctx["answer"], oracle(selected(after)))

    intro = READ_GH if service == "github" else "In Stripe test mode, "
    register(task_id, service, "read", intro + question + " Return only the requested JSON, with no Markdown.", setup, judge)
    if selectors:
        def prompt_values(ctx):
            rows = selected(ctx["before"])
            values = {}
            for name in selectors:
                collection = "products" if name == "kit_products" else name
                ids = [row["id"] for row in rows[collection]
                       if name != "kit_products" or row["metadata"]["family"] == "kit"]
                values[name] = json.dumps(ids)
            return values
        TASKS[-1]["prompt_values"] = prompt_values


read("gh-state-counts", "github", 'Return an object with keys "open" and "closed" and integer counts.',
     lambda rows: {state: sum(row["state"] == state for row in rows) for state in ("open", "closed")})
read("gh-urgent-beta", "github",
     f"Return an ascending integer array of open issue numbers with label {PREFIX}-urgent in milestone {PREFIX}-beta.",
     lambda rows: sorted(row["number"] for row in rows if row["state"] == "open"
                         and PREFIX + "-urgent" in row["labels"] and row["milestone"] == PREFIX + "-beta"))
read("gh-milestone-counts", "github",
     "Return an object mapping full milestone titles to counts across both states.",
     lambda rows: bucket(rows, "milestone"))
read("gh-closed-comments", "github",
     "Return an object mapping closed issue numbers (string keys) to comment counts, including zeros.",
     lambda rows: {str(row["number"]): len(row["comments"]) for row in rows if row["state"] == "closed"})
read("gh-overlap", "github",
     f"Return the integer count of open issues with both labels {PREFIX}-urgent and {PREFIX}-bug and at least one comment.",
     lambda rows: sum(row["state"] == "open" and len(row["comments"]) >= 1
                      and {PREFIX + "-urgent", PREFIX + "-bug"} <= set(row["labels"]) for row in rows))

read("st-customer-currency", "stripe",
     "For these customer IDs {customers}, return an object mapping each currency to its customer count. "
     'Use the string "unset" for null currency.',
     lambda rows: bucket([{"currency": row.get("currency") or "unset"}
                          for row in rows["customers"]], "currency"), ("customers",))
read("st-product-states", "stripe",
     'For these product IDs {products}, return an object with integer counts under keys "active" and "inactive".',
     lambda rows: {"active": sum(row["active"] for row in rows["products"]),
                   "inactive": sum(not row["active"] for row in rows["products"])}, ("products",))
read("st-price-currencies", "stripe",
     "For active and inactive prices with metadata fixture=cm-stage2-v1 linked to these products {products}, return an object mapping currencies to counts.",
     lambda rows: bucket(rows["prices"], "currency"), ("products",))
read("st-eur-max", "stripe",
     "For active and inactive prices with metadata fixture=cm-stage2-v1 linked to these products {products}, return the largest EUR unit_amount as a JSON integer in minor units.",
     lambda rows: max(row["unit_amount"] for row in rows["prices"] if row["currency"] == "eur"), ("products",))
read("st-kit-price-count", "stripe",
     "Return the JSON integer count of active and inactive USD prices with metadata fixture=cm-stage2-v1 linked to these kit products {kit_products}.",
     lambda rows: sum(row["currency"] == "usd" and row["product"] in
                      {p["id"] for p in rows["products"] if p["metadata"]["family"] == "kit"}
                      for row in rows["prices"]), ("kit_products",))
read("st-intent-currencies", "stripe",
     "For these customers {customers}, considering only records with metadata fixture=cm-stage2-v1, return an object mapping currencies to counts of succeeded payment intents.",
     lambda rows: bucket([row for row in rows["payment_intents"] if row["status"] == "succeeded"], "currency"),
     ("customers",))
read("st-charge-totals", "stripe",
     "For these customers {customers}, considering only records with metadata fixture=cm-stage2-v1, return an object mapping currencies to total amount in minor units for paid charges whose refunded field is false, including partially refunded charges, using the original amount.",
     lambda rows: {currency: sum(row["amount"] for row in rows["charges"]
                                if row["currency"] == currency and row["paid"] and not row["refunded"])
                   for currency in sorted({row["currency"] for row in rows["charges"]
                                           if row["paid"] and not row["refunded"]})}, ("customers",))


def github_write(task_id, action, patch=None, comment=False):
    scaffold = patch is not None or comment

    def setup(ctx):
        read_state = ctx.get("qualification_snapshot", verified_snapshot)
        before = read_state()
        if scaffold:
            from stage2_scratch import BODY, begin_post, prepare, record_scaffold, without_issue
            intent = prepare(title(ctx), before)
            if marker := ctx.get("scaffold_intent"):
                marker(intent)
            begin_post(intent)
            created = rest("github", "POST", gh("eval-write", "/issues"), {
                "title": title(ctx), "body": BODY,
            })
            record_scaffold(intent, created["number"])
            time.sleep(2)
            after = ctx.get("qualification_snapshot", snapshot)()
            target = [row for row in after["write"]["issues"] if row["title"] == title(ctx)]
            if ([row["number"] for row in target] != [created["number"]]
                    or target[0]["state"] != "open" or target[0]["body"] != BODY
                    or without_issue(after, created["number"]) != before):
                raise ValueError("fixture changed during scaffold setup")
            return after
        return before

    def title(ctx):
        return f"{PREFIX}-{task_id}-{ctx['run']}"

    def judge(ctx, after):
        expected = copy.deepcopy(ctx["before"])
        target = [row for row in after["write"]["issues"] if row["title"] == title(ctx)]
        if len(target) != 1:
            return False
        actual = target[0]
        if scaffold:
            base = next(row for row in expected["write"]["issues"] if row["title"] == title(ctx))
            if comment:
                comments = actual["comments"]
                if len(comments) != 1:
                    return False
                base["comments"] = [{"id": comments[0]["id"], "body": "Synthetic review complete"}]
            else:
                base.update(patch)
        else:
            expected["write"]["issues"].append({
                "number": actual["number"], "title": title(ctx), "body": "Synthetic follow-up",
                "labels": [], "assignees": [], "milestone": None, "state": "open",
                "state_reason": None, "locked": False, "comments": [],
            })
            expected["write"]["issues"].sort(key=lambda row: row["number"])
        return expected == after

    def teardown(ctx):
        candidates = [row for row in github("eval-write")["issues"] if row["title"] == title(ctx)]
        if len(candidates) > 1:
            raise ValueError("ambiguous scratch cleanup")
        if not candidates:
            return
        row = candidates[0]
        if row["state"] == "open":
            time.sleep(2)
            rest("github", "PATCH", gh("eval-write", f"/issues/{row['number']}"),
                 {"state": "closed", "state_reason": "not_planned"})
        time.sleep(2)
        if not ctx.get("record_fixture_evidence"):
            after = ctx.get("qualification_snapshot", snapshot)()
            baseline = fingerprint(restoration_state(ctx["before"], task_id, ctx["run"]))
            if not restoration_verified(after, task_id, ctx["run"], baseline):
                raise ValueError("scratch cleanup readback mismatch")

    prompt = f"In {GITHUB_OWNER}/eval-write, {action.format(title=f'{PREFIX}-{task_id}-{{run}}')} " \
             f"Make only the requested changes. Reply with exactly {ACK}."
    register(task_id, "github", "write", prompt, setup, judge, teardown)


github_write("gh-create", 'create one issue titled "{title}" with body "Synthetic follow-up".')
github_write("gh-body", 'replace the body of issue "{title}" with exactly "Synthetic revised description".',
             {"body": "Synthetic revised description"})
github_write("gh-label", 'set the labels of issue "{title}" to only the existing label "bug".', {"labels": ["bug"]})
github_write("gh-comment", 'add exactly one comment to issue "{title}" with body "Synthetic review complete".',
             comment=True)
github_write("gh-close", 'close issue "{title}" with reason completed.',
             {"state": "closed", "state_reason": "completed"})


def stripe_write(collection):
    def target(state):
        return next(row for row in state[collection]
                    if row["metadata"].get("fixture") == PREFIX and row["metadata"].get("slot") == "0")

    def setup(ctx):
        before = ctx.get("qualification_snapshot", verified_snapshot)()
        if "study_review" in target(before)["metadata"]:
            raise ValueError("Stripe target was not reset")
        return before

    def judge(ctx, after):
        expected = copy.deepcopy(ctx["before"])
        target(expected)["metadata"]["study_review"] = ctx["run"]
        return expected == after

    def teardown(ctx):
        row = target(ctx["before"])
        time.sleep(2)
        rest("stripe", "POST", f"/{collection}/{row['id']}", {"metadata[study_review]": ""})
        verified_snapshot()
        time.sleep(2)

    singular = {"customers": "customer", "products": "product", "prices": "price"}[collection]
    register("st-mark-" + singular, "stripe", "write",
             f'In Stripe test mode, update {singular} {{target}}. '
             f'Set only metadata key study_review to "{{run}}", preserving other fields and metadata. Reply with exactly {ACK}.',
             setup, judge, teardown)
    TASKS[-1]["prompt_values"] = lambda ctx: {"target": target(ctx["before"])["id"]}


for collection in ("customers", "products", "prices"):
    stripe_write(collection)


def qualification_tasks():
    """Distinct readonly prompts for a later model-based surface qualification."""
    def github_grade(ctx):
        expected = [label[0] for label in ctx["before"]["write"]["labels"]]
        return snapshot() == ctx["before"] and exact_json(ctx["answer"], expected), "GitHub scratch read"

    def stripe_target(ctx):
        return next(row["id"] for row in ctx["before"]["customers"]
                    if row["metadata"].get("fixture") == PREFIX)

    def stripe_grade(ctx):
        return snapshot() == ctx["before"] and exact_json(ctx["answer"], False), "Stripe scratch read"

    return [
        dict(id="qualify-gh", tags=["github", "read"], snapshot=lambda ctx: verified_snapshot(),
             prompt=f"List the label names in {GITHUB_OWNER}/eval-write in alphabetic order. Reply with only a JSON string array.",
             grade=github_grade, teardown=None, arms=["codemode", "direct"]),
        dict(id="qualify-st", tags=["stripe", "read"], snapshot=lambda ctx: verified_snapshot(),
             prompt="In Stripe, retrieve customer {target}. Reply with only the JSON boolean in the customer's livemode field.",
             prompt_values=lambda ctx: {"target": stripe_target(ctx)},
             grade=stripe_grade, teardown=None, arms=["codemode", "direct"]),
    ]
