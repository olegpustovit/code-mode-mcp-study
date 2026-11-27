# /// script
# dependencies = []
# ///
"""Idempotently seed the study fixtures and bind their REST fingerprint."""
import json
import sys

from thirdparty import MANIFEST, PREFIX, STRIPE, RestError, fingerprint, fixture_receipt, gh, github, rest, rows, stripe
IDEMPOTENCY_EPOCH = "e2"  # bump when Stripe request parameters change; Stripe rejects a reused key with new parameters for 24 h


def seed_github():
    repo = "eval-read"
    scope = rest("github", "GET", gh(repo))
    if not scope["private"] or not rest("github", "GET", gh("eval-write"))["private"]:
        raise ValueError("both study repositories must be private")
    from stage2_scratch import write_baseline
    baseline = write_baseline(github("eval-write"))
    if baseline["issues"] or baseline["milestones"]:
        raise ValueError("eval-write must start with no issues or milestones")
    labels = {row["name"] for row in rows("github", gh(repo, "/labels"))}
    for name, color in (("bug", "b60205"), ("feature", "0e8a16"), ("urgent", "fbca04")):
        label = f"{PREFIX}-{name}"
        if label not in labels:
            rest("github", "POST", gh(repo, "/labels"), {"name": label, "color": color})
    milestones = {row["title"]: row["number"]
                  for row in rows("github", gh(repo, "/milestones"), state="all")}
    for name in ("alpha", "beta", "gamma"):
        title = f"{PREFIX}-{name}"
        if title not in milestones:
            milestones[title] = rest("github", "POST", gh(repo, "/milestones"), {"title": title})["number"]
    existing = {row["title"]: row for row in rows("github", gh(repo, "/issues"), state="all")}
    for i in range(1, 19):
        title = f"{PREFIX}-ticket-{i:02d}"
        labels = [f"{PREFIX}-{'bug' if i % 2 else 'feature'}"]
        if i % 4 in (0, 1):
            labels.append(f"{PREFIX}-urgent")
        group = ("alpha", "beta", "gamma")[i % 3]
        item = existing.get(title) or rest("github", "POST", gh(repo, "/issues"), {
            "title": title, "body": f"Synthetic ticket {i:02d}", "labels": labels,
            "milestone": milestones[f"{PREFIX}-{group}"],
        })
        path = gh(repo, f"/issues/{item['number']}")
        present = {row["body"] for row in rows("github", path + "/comments")} if item["comments"] else set()
        for j in range(i % 4):
            comment = f"{PREFIX} synthetic observation {i:02d}/{j + 1}"
            if comment not in present:
                rest("github", "POST", path + "/comments", {"body": comment})
        if i % 5 in (0, 1) and item["state"] != "closed":
            rest("github", "PATCH", path, {"state": "closed", "state_reason": "completed"})

    return baseline


def seed_stripe():
    errors = set()

    def existing(collection):
        try:
            return {row["metadata"]["slot"]: row for row in rows("stripe", "/" + collection)
                    if row["metadata"].get("fixture") == PREFIX}
        except RestError as error:
            errors.add(str(error))
            return {}

    def ensure(collection, index, fields):
        if index in inventory[collection]:
            return inventory[collection][index]["id"]
        try:
            row = rest("stripe", "POST", "/" + collection, {
                "metadata[fixture]": PREFIX, "metadata[slot]": index, **fields,
            }, key=f"{PREFIX}-{collection}-{index}-{IDEMPOTENCY_EPOCH}")
            return row["id"]
        except RestError as error:
            if error.status != 403:
                raise
            errors.add(str(error))
            return None

    inventory = {name: existing(name) for name in STRIPE[:-1]}
    customers = []
    for i in range(12):
        customers.append(ensure("customers", str(i), {
            "name": f"{PREFIX} shopper {i:02d}", "email": f"{PREFIX}-{i:02d}@example.invalid",
            "metadata[cohort]": ("blue", "green", "amber")[i % 3],
        }))
    for i in range(6):
        product = ensure("products", str(i), {
            "name": f"{PREFIX} product {i:02d}", "metadata[family]": "kit" if i % 2 else "refill",
        })
        if product:
            for j, currency in enumerate(("usd", "eur")):
                ensure("prices", str(i * 2 + j), {
                    "product": product, "currency": currency, "unit_amount": 500 + 125 * i + 50 * j,
                })
    for i in range(240):
        customer = customers[i % len(customers)]
        if not customer:
            continue
        if ensure("payment_intents", str(i), {
            "amount": 500 + 25 * (i % 31), "currency": ("usd", "eur", "gbp")[i % 3],
            "customer": customer, "payment_method": "pm_card_visa", "confirm": "true",
            "automatic_payment_methods[enabled]": "true", "automatic_payment_methods[allow_redirects]": "never", "metadata[channel]": ("shop", "kiosk")[i % 2],
        }) is None:
            break
    return sorted(errors)


def main():
    baseline = seed_github()
    errors = seed_stripe()
    state = {"github": github("eval-read")}
    unavailable = []
    for name in STRIPE:
        try:
            state[name] = stripe(name)
        except RestError as error:
            if error.status != 403:
                raise
            errors.append(str(error))
            unavailable.append(name)
            state[name] = []
    receipt = fixture_receipt(state)
    receipt["write_baseline_sha256"] = fingerprint(baseline)
    receipt["github_issue_numbers"] = {issue["title"]: issue["number"] for issue in state["github"]["issues"]}
    receipt["stripe_fixture_ids"] = {
        name: sorted(row["id"] for row in state[name] if row["metadata"].get("fixture") == PREFIX)
        for name in STRIPE
    }
    from tasks_thirdparty import fixture_evidence
    receipt["fixture_evidence"] = {
        service: fixture_evidence(state | {"write": baseline}, service)
        for service in ("github", "stripe") if service != "stripe" or not errors
    }
    receipt["unavailable"] = unavailable
    receipt["permission_errors"] = sorted(set(errors))
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    temporary = MANIFEST.with_suffix(".tmp")
    temporary.write_text(json.dumps(receipt, indent=2) + "\n")
    temporary.replace(MANIFEST)
    print(json.dumps({key: value for key, value in receipt.items()
                      if key not in {"github_issue_numbers", "stripe_fixture_ids"}}, indent=2))
    return bool(errors)


if __name__ == "__main__":
    sys.exit(main())
