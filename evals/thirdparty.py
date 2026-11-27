"""REST access and canonical snapshots for the dedicated synthetic fixtures."""
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
from mcp import url
import json
import os
from threading import Lock
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

GITHUB_OWNER = os.environ.get("STUDY_GITHUB_OWNER", "fixture-owner")
PREFIX = "cm-stage2-v1"
REPOS = ("eval-read", "eval-write")
STRIPE = ("customers", "products", "prices", "payment_intents", "charges")
SERVERS = {
    "codemode": (url("codemode"), "CODE_MODE_GATEWAY_TOKEN"),
    "github": ("https://api.githubcopilot.com/mcp/", "GITHUB_MCP_PAT"),
    "stripe": ("https://mcp.stripe.com", "STRIPE_KEY"),
}
MANIFEST = Path(os.environ.get("STUDY_FIXTURE_MANIFEST", "/tmp/cm/prereg/thirdparty-fixtures.json"))


_reviewed_receipt = ContextVar("reviewed_fixture_receipt", default=None)


@contextmanager
def bind_fixture_receipt(receipt):
    binding = _reviewed_receipt.set(receipt)
    try:
        yield
    finally:
        _reviewed_receipt.reset(binding)


def fixture_expectations(*, allow_missing=False):
    reviewed = _reviewed_receipt.get()
    if reviewed is not None:
        return json.loads(reviewed)
    if allow_missing and not MANIFEST.is_file():
        return {}
    return json.loads(MANIFEST.read_bytes())


def servers_for(arm):
    from mcp import gateway_override

    if arm == "codemode" and (gateway := gateway_override.get()):
        return {"codemode": (gateway[0], SERVERS["codemode"][1])}
    names = ("codemode",) if arm == "codemode" else ("github", "stripe")
    return {name: SERVERS[name] for name in names}


class RestError(Exception):
    def __init__(self, status, operation, permission=None):
        self.status = status
        super().__init__(f"{operation}: HTTP {status}" + (f" (requires {permission})" if permission else ""))


WRITE_INTERVAL = 2.0
_write_lock = Lock()
_last_write = None


def pace_write():
    global _last_write
    with _write_lock:
        now = time.monotonic()
        if _last_write is not None:
            time.sleep(max(0, WRITE_INTERVAL - (now - _last_write)))
        _last_write = time.monotonic()


def rest(service, method, path, data=None, *, key=None, rate_limit=None):
    if service == "github":
        base = "https://api.github.com"
        secret = os.environ["GITHUB_MCP_PAT"]
        body = json.dumps(data).encode() if data is not None else None
        content_type = "application/json"
    else:
        base = "https://api.stripe.com/v1"
        secret = os.environ["STRIPE_KEY"]
        if not secret.startswith("rk_test_"):
            raise ValueError("Stripe requires a restricted test key")
        body = urlencode(data).encode() if data is not None else None
        content_type = "application/x-www-form-urlencoded"
    headers = {"Authorization": "Bearer " + secret, "Content-Type": content_type,
               "User-Agent": PREFIX}
    if key:
        headers["Idempotency-Key"] = key
    if method not in ("GET", "HEAD"):
        pace_write()
    try:
        with urlopen(Request(base + path, body, headers, method=method), timeout=30) as response:
            if rate_limit is not None:
                rate_limit.update({key: response.headers[key] for key in (
                    "X-RateLimit-Limit", "X-RateLimit-Remaining", "X-RateLimit-Used",
                    "X-RateLimit-Resource", "X-RateLimit-Reset", "Stripe-Rate-Limited-Reason",
                ) if key in response.headers})
                rate_limit["status"] = response.status
            raw = response.read()
            return json.loads(raw) if raw else None
    except HTTPError as error:
        # Service error bodies can contain credentials or object payloads.
        permission = None
        if service == "stripe" and error.code == 403:
            import re
            message = json.loads(error.read()).get("error", {}).get("message", "")
            match = re.search(r"\('([a-z_]+_(?:read|write))'\)", message)
            permission = match.group(1) if match else None
        raise RestError(error.code, f"{service} {method} {path.split('?')[0]}", permission) from None


def gh(repo, path=""):
    if repo not in REPOS:
        raise ValueError("unexpected repository")
    return f"/repos/{GITHUB_OWNER}/{repo}{path}"


def rows(service, path, **filters):
    page = 1
    while True:
        paging = {"per_page": 100, "page": page} if service == "github" else {"limit": 100}
        response = rest(service, "GET", path + "?" + urlencode(paging | filters))
        if service == "github":
            yield from response
            if len(response) < 100:
                return
            page += 1
        else:
            yield from response["data"]
            if not response["has_more"]:
                return
            filters["starting_after"] = response["data"][-1]["id"]


def github(repo):
    issues = []
    for item in rows("github", gh(repo, "/issues"), state="all"):
        if "pull_request" in item:
            raise ValueError(f"unexpected pull request in {repo}")
        fields = ("number", "title", "body", "state", "state_reason", "locked")
        row = {field: item.get(field) for field in fields}
        row["labels"] = sorted(label["name"] for label in item["labels"])
        row["assignees"] = sorted(user["login"] for user in item["assignees"])
        row["milestone"] = item["milestone"]["title"] if item["milestone"] else None
        row["comments"] = [
            {field: comment[field] for field in ("id", "body")}
            for comment in rows("github", gh(repo, f"/issues/{item['number']}/comments"))
        ] if item["comments"] else []
        issues.append(row)
    return {
        "issues": sorted(issues, key=lambda row: row["number"]),
        "labels": sorted((row["name"], row["description"], row["color"])
                         for row in rows("github", gh(repo, "/labels"))),
        "milestones": sorted((row["title"], row["state"], row["description"], row["due_on"])
                             for row in rows("github", gh(repo, "/milestones"), state="all")),
    }


STRIPE_FIELDS = {
    "customers": ("name", "email", "description", "currency"),
    "products": ("name", "description", "active", "default_price"),
    "prices": ("product", "active", "currency", "unit_amount", "nickname"),
    "payment_intents": ("amount", "currency", "status", "customer"),
    "charges": ("amount", "currency", "paid", "refunded", "customer", "payment_intent"),
}


def stripe(collection):
    selected = []
    for row in rows("stripe", "/" + collection):
        if row["livemode"]:
            raise ValueError("unexpected live Stripe object")
        selected.append({field: row.get(field) for field in
                         ("id", "metadata", *STRIPE_FIELDS[collection])})
    return sorted(selected, key=lambda row: row["id"])


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def read_fixtures():
    return {"github": github("eval-read"), **{name: stripe(name) for name in STRIPE}}


def fixture_receipt(state):
    scoped = {name: [row for row in state[name] if row["metadata"].get("fixture") == PREFIX]
              for name in STRIPE}
    scoped["github"] = state["github"]
    return {"prefix": PREFIX, "sha256": fingerprint(scoped),
            "counts": {name: len(items["issues"] if name == "github" else items)
                       for name, items in scoped.items()}}
