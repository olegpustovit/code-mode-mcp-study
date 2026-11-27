# /// script
# dependencies = ["httpx"]
# ///
"""Verify study credentials, readonly REST fixtures and MCP mounts without model calls."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
from contextvars import copy_context
from hashlib import sha256
import json
import os
import re
import sys
from pathlib import Path
from uuid import UUID

import httpx

sys.path.insert(0, str(Path(__file__).parent))
import mcp as ownapps  # noqa: E402

E = os.environ
from thirdparty import GITHUB_OWNER, SERVERS, STRIPE, RestError, fingerprint, fixture_expectations, fixture_receipt, github, stripe

from stage2_binding import UPSTREAM_ROUTES

GATEWAY = SERVERS["codemode"][0]
GATEWAY_SOURCES = {"own-codemode": set(ownapps.APPS),
                   "thirdparty-codemode": {"github_study", "stripe_study"}}
GITHUB_REPOS = {f"{GITHUB_OWNER}/eval-read", f"{GITHUB_OWNER}/eval-write"}
REQUIRED = {
    "codemode": {"execute", "search"},
    "github": {"get_me", "list_issues", "issue_read", "issue_write", "add_issue_comment"},
    "stripe": {"stripe_api_read", "stripe_api_write"},
}
SECRETS = [E[variable] for _, variable in SERVERS.values() if E.get(variable)]
results = []


def safe(text):
    text = str(text)
    for value in SECRETS:
        text = text.replace(value, "<redacted>")
    return re.sub(r"\b(?:rk|sk|pk)_(?:test|live)_[A-Za-z0-9_.-]+", "<redacted>", text)


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {safe(detail)[:300]}")


class Session:
    def __init__(self, url, auth):
        self.url, self.n = url, 0
        self.h = {"Authorization": auth, "Accept": "application/json, text/event-stream",
                  "Content-Type": "application/json"}
        self.c = httpx.Client(timeout=60)

    def rpc(self, method, params=None, notify=False):
        self.n += 1
        body = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if not notify:
            body["id"] = self.n
        r = self.c.post(self.url, headers=self.h, json=body)
        if "mcp-session-id" in r.headers:
            self.h["Mcp-Session-Id"] = r.headers["mcp-session-id"]
        text = r.text
        if "event-stream" in r.headers.get("content-type", ""):
            data = [line[5:] for line in text.splitlines() if line.startswith("data:")]
            text = data[-1] if data else ""
        return r.status_code, (json.loads(text) if text.strip() else {})

    def open(self):
        status, body = self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                               "clientInfo": {"name": "codemode-study-setup-check", "version": "1"}})
        self.server_info = body.get("result", {}).get("serverInfo")
        if status < 400 and "error" not in body:
            self.rpc("notifications/initialized", notify=True)
        return status

    def tools(self):
        names, cursor = [], None
        for _ in range(20):
            _, body = self.rpc("tools/list", {"cursor": cursor} if cursor else {})
            result = body.get("result", {})
            names += [t["name"] for t in result.get("tools", [])]
            cursor = result.get("nextCursor")
            if not cursor:
                break
        return names

    def call(self, name, args=None):
        _, body = self.rpc("tools/call", {"name": name, "arguments": args or {}})
        result = body.get("result", {})
        text = " ".join(c.get("text", "") for c in result.get("content", []) if c.get("type") == "text")
        return result.get("isError"), text


def descriptors(session):
    cursor, seen, tools = None, set(), {}
    while True:
        status, body = session.rpc("tools/list", {"cursor": cursor} if cursor else {})
        if status != 200 or "error" in body:
            raise ValueError("cannot list MCP descriptors")
        result = body["result"]
        for tool in result["tools"]:
            key = tool["name"]
            if key in tools:
                raise ValueError("duplicate MCP descriptor")
            tools[key] = tool
        cursor = result.get("nextCursor")
        if not cursor:
            return tools
        if cursor in seen:
            raise ValueError("repeated descriptor cursor")
        seen.add(cursor)


def surface_signatures(*, skip_gateways=False):
    routes = {f"thirdparty-{name}": (endpoint, E[variable])
              for name, (endpoint, variable) in SERVERS.items()
              if not skip_gateways or name != "codemode"}
    routes.update({f"own-{name}": (ownapps.url(name), ownapps.token(name))
                   for name in (ownapps.APPS if skip_gateways else ("codemode", *ownapps.APPS))})

    def signature(item):
        name, (endpoint, credential) = item
        session = Session(endpoint, "Bearer " + credential)
        with session.c:
            if session.open() != 200:
                raise ValueError(f"cannot open {name}")
            tools = descriptors(session)
            return name, {"endpoint": endpoint, "server_info": session.server_info,
                          "count": len(tools), "schema_sha256": fingerprint(tools)}

    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(pool.map(signature, sorted(routes.items())))


def verified_upstream_versions(routes, pins, *, allow_version_drift):
    expected = {name: value for name, value in pins["surfaces"].items()
                if "candidate_gateway" not in pins or name not in GATEWAY_SOURCES}
    versions = {}

    def without_version(route):
        return route | {"server_info": {key: value for key, value in route["server_info"].items()
                                        if key != "version"}}

    if allow_version_drift:
        for name in UPSTREAM_ROUTES:
            version = routes[name]["server_info"]["version"]
            if not isinstance(version, str) or not version.strip():
                raise ValueError(f"missing upstream version for {name}")
            versions[name] = version
        routes = routes | {name: without_version(routes[name]) for name in UPSTREAM_ROUTES}
        expected = expected | {name: without_version(expected[name]) for name in UPSTREAM_ROUTES}
    if routes != expected:
        raise ValueError("live surface differs from reviewed pins")
    return versions


def open_session(session):
    if session.open() != 200 or not session.server_info:
        raise ValueError("MCP initialization failed")


def json_tool(session, name, args=None):
    status, body = session.rpc("tools/call", {"name": name, "arguments": args or {}})
    result = body.get("result", {})
    content = result.get("content", [])
    if (status != 200 or "error" in body or result.get("isError") or len(content) != 1
            or content[0].get("type") != "text"):
        raise ValueError(f"MCP {name} failed")
    return json.loads(content[0]["text"])


def gateway_credentials(route):
    if route == "thirdparty-codemode":
        return GATEWAY, E["CODE_MODE_GATEWAY_TOKEN"]
    return ownapps.url("codemode"), ownapps.token("codemode")


def hint_free_surface(route):
    endpoint, token = ownapps.gateway_override.get() or gateway_credentials(route)
    session = Session(endpoint, "Bearer " + token)
    with session.c:
        open_session(session)
        tools = descriptors(session)
        if set(tools) != REQUIRED["codemode"]:
            raise ValueError("unexpected gateway descriptors")
        searches = {}
        script_ids = {}
        for detail in ("brief", "full"):
            args = {"query": "", "detail": detail}
            pages, paths, cursors = [], set(), set()
            while True:
                page = json_tool(session, "search", args)
                for tool in page["tools"]:
                    if "Observed result shape:" in tool["signature"]:
                        raise ValueError("residual learned return-shape hint")
                    if tool["path"] in paths:
                        raise ValueError("repeated gateway search tool")
                    paths.add(tool["path"])
                for script in page["scripts"]:
                    # Sync assigns each imported script a new UUID in each empty database.
                    script_id = str(UUID(script.pop("id")))
                    if script_ids.setdefault(script["name"], script_id) != script_id:
                        raise ValueError("candidate script identifier changed within an instance")
                if len(set(script_ids.values())) != len(script_ids):
                    raise ValueError("candidate script identifier reused")
                cursor = page.pop("nextCursor", None)
                pages.append(page)
                if not cursor:
                    break
                if cursor in cursors:
                    raise ValueError("repeated gateway search cursor")
                cursors.add(cursor)
                args["cursor"] = cursor
            if {path.split(".", 1)[0] for path in paths} != GATEWAY_SOURCES[route]:
                raise ValueError("gateway catalogue differs from expected study sources")
            if detail == "brief":
                brief_paths = paths
            elif paths != brief_paths:
                raise ValueError("brief and full search expose different tools")
            searches[detail] = {"count": len(paths), "sha256": fingerprint(pages)}
        return {"schema_sha256": fingerprint(tools), "server_info": session.server_info, "search": searches,
                "execute_description_sha256": sha256(tools["execute"]["description"].encode()).hexdigest()}


def gateway_exec(code):
    endpoint, bearer = ownapps.gateway_override.get() or gateway_credentials("thirdparty-codemode")
    g = Session(endpoint, "Bearer " + bearer)
    with g.c:
        g.open()
        _, text = g.call("execute", {"code": code})
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"status": "unparsed", "result": text}


def stripe_account():
    response = httpx.get("https://api.stripe.com/v1/account",
                         headers={"Authorization": "Bearer " + E["STRIPE_KEY"]}, timeout=30)
    body = response.json()
    if response.status_code == 200:
        account = body.get("id", "")
    elif response.status_code == 403 and body.get("error", {}).get("code") == "more_permissions_required":
        # Stripe names the credential's account in this structured permission error.
        error = body["error"]
        ids = set(re.findall(r"\baccount ['\"]?(acct_[A-Za-z0-9]+)\b", error.get("message", "")))
        account = next(iter(ids)) if len(ids) == 1 else ""
    else:
        account = ""
    return account if re.fullmatch(r"acct_[A-Za-z0-9]+", account) else None, response.status_code


def check_thirdparty(actor_output=None):
    missing = [variable for name, (_, variable) in SERVERS.items()
               if not E.get(variable) and not (name == "codemode" and ownapps.gateway_override.get())]
    check("third-party credentials present", not missing, missing)
    if missing:
        return
    test_mode = E["STRIPE_KEY"].startswith("rk_test_")
    check("Stripe key is a restricted test-mode key", test_mode)
    if not test_mode:
        return

    sessions = {}
    for name, (endpoint, variable) in SERVERS.items():
        endpoint, bearer = (ownapps.gateway_override.get() or (endpoint, E.get(variable))) if name == "codemode" else (endpoint, E[variable])
        session = Session(endpoint, "Bearer " + bearer)
        sessions[name] = session
        status = session.open()
        names = set(session.tools())
        check(f"{name} tools/list", status == 200 and REQUIRED[name] <= names,
              f"{len(names)} tools, missing {sorted(REQUIRED[name] - names)}")

    _, me = sessions["github"].call("get_me")
    pat = httpx.get("https://api.github.com/user",
                    headers={"Authorization": "Bearer " + E["GITHUB_MCP_PAT"]}, timeout=30)
    remote = gateway_exec("return await tools.github_study.get_me()")
    def github_actor(data):
        return {"login": data.get("login"), "id": data.get("id")}

    pat_actor = github_actor(pat.json()) if pat.status_code == 200 else {}
    direct_actor = github_actor(json.loads(me))
    gateway_actor = github_actor(remote.get("result") or {})
    github_match = (pat_actor == direct_actor == gateway_actor and pat_actor.get("login") == "study-actor"
                    and isinstance(pat_actor.get("id"), int))
    check("GitHub PAT, direct and gateway identity match", github_match, pat_actor)
    stripe_id, stripe_account_status = stripe_account()
    check("Stripe restricted key account identified", bool(stripe_id),
          f"{stripe_id}; GET /v1/account HTTP {stripe_account_status}")

    r = httpx.get("https://api.github.com/user/repos?per_page=100",
                  headers={"Authorization": "Bearer " + E["GITHUB_MCP_PAT"]}, timeout=30)
    repos = {item["full_name"] for item in r.json() if item["private"]} if r.status_code == 200 else set()
    check("GitHub PAT can see exactly the two private study repos", repos == GITHUB_REPOS, sorted(repos))

    scopes = {}
    cursor = None
    while True:
        args = {"query": ""}
        if cursor:
            args["cursor"] = cursor
        error, raw = sessions["codemode"].call("search", args)
        if error or not raw:
            check("gateway catalogue pagination", False)
            break
        page = json.loads(raw)
        for item in page["tools"]:
            source, name = item["path"].split(".", 1)
            scopes.setdefault(source, set()).add(name)
        cursor = page.get("nextCursor")
        if not cursor:
            break
    check("gateway exposes exactly the study sources", set(scopes) == {"github_study", "stripe_study"},
          sorted(scopes))
    for service in ("github", "stripe"):
        gateway_tools = scopes.get(service + "_study", set())
        check(f"{service} required tools on gateway", REQUIRED[service] <= gateway_tools,
              f"{len(gateway_tools)} tools, missing {sorted(REQUIRED[service] - gateway_tools)}")

    receipt = fixture_expectations(allow_missing=True)
    check("fixture manifest present", bool(receipt))
    state = {"github": github("eval-read")}
    unavailable = []
    for collection in STRIPE:
        try:
            state[collection] = stripe(collection)
        except RestError as error:
            state[collection] = []
            unavailable.append(collection)
            check("Stripe REST permission", False, error)
    actual = fixture_receipt(state)
    check("observed fixture digest matches manifest", actual["sha256"] == receipt.get("sha256")
          and unavailable == receipt.get("unavailable"), actual)
    expected = {"github": 18, "customers": 12, "products": 6, "prices": 12,
                "payment_intents": 240, "charges": 240}
    check("full third-party read fixtures present", actual["counts"] == expected, actual["counts"])
    from stage2_scratch import write_baseline
    baseline = write_baseline(github("eval-write"))
    check("GitHub write baseline matches apart from exact archived scratch receipts",
          fingerprint(baseline) == receipt.get("write_baseline_sha256"))

    customers = [row for row in state["customers"] if row["metadata"].get("fixture") == actual["prefix"]]
    stripe_match = False
    if customers:
        target = customers[0]
        args = {"stripe_api_operation_id": "GetCustomersCustomer", "parameters": {"id": target["id"]}}
        err, direct = sessions["stripe"].call("stripe_api_read", args)
        remote = gateway_exec("return await tools.stripe_study.stripe_api_read(**" + repr(args) + ")")
        try:
            direct_data = json.loads(direct) if not err else {}
        except ValueError:
            direct_data = {}

        def match(data):
            return (isinstance(data, dict) and data.get("id") == target["id"]
                    and data.get("livemode") is False)

        stripe_match = match(direct_data) and match(remote.get("result"))
        check("Stripe direct and gateway see the same test fixture",
              stripe_match,
              f"direct match={match(direct_data)}, gateway match={match(remote.get('result'))}")
    else:
        check("Stripe direct and gateway see the same test fixture", False)


    if github_match and stripe_id and stripe_match and set(scopes) == {"github_study", "stripe_study"}:
        actors = {
            "github": {"pat": pat_actor, "direct": direct_actor, "gateway_source": "github_study",
                       "gateway": gateway_actor},
            "stripe": {"account_id": stripe_id, "account_http_status": stripe_account_status,
                       "gateway_source": "stripe_study", "matched_test_customer": target["id"]},
        }
        if actor_output and all(results):
            with actor_output.open("x") as stream:
                json.dump(actors, stream, indent=2)
                stream.write("\n")
        if not actor_output:
            frozen = json.loads(Path(__file__).with_name("stage2_exclusion_inputs.json").read_text())
            actor_ids = {str(pat_actor["id"]), pat_actor["login"], stripe_id}
            check("live actors match bound fixture and exclusion evidence",
                  actors == receipt.get("actors") == frozen.get("actor_evidence")
                  and actor_ids == set(frozen["study_actors"]))
    else:
        check("live actors match bound fixture and exclusion evidence", False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", choices=("all", "thirdparty", "scale"), default="all")
    ap.add_argument("--record-actors", type=Path, help="Write verified pre-freeze actor evidence to a new file")
    ap.add_argument("--record-surfaces", type=Path)
    ap.add_argument("--verify-surfaces", type=Path)
    args = ap.parse_args()
    pins = json.loads(args.verify_surfaces.read_text()) if args.verify_surfaces else {}
    return check_setup(args, pins)


def check_setup(args, pins):
    from stage2_candidate import fresh

    results.clear()
    candidate_pin = pins.get("candidate_gateway")

    @contextmanager
    def gateway(route):
        if candidate_pin:
            with fresh(route, candidate_pin, hint_free_surface) as (_, elapsed):
                check(f"{route} candidate descriptors and brief/full search", True,
                      f"ready in {elapsed:.3f} s")
                yield
        else:
            yield

    if args.record_surfaces or args.verify_surfaces:
        try:
            amended = candidate_pin is not None
            routes = surface_signatures(skip_gateways=amended)
            if args.record_surfaces:
                with args.record_surfaces.open("x") as stream:
                    json.dump(routes, stream, indent=2, sort_keys=True)
                    stream.write("\n")
            if args.verify_surfaces:
                verified_upstream_versions(routes, pins, allow_version_drift="upstream_amendment" in pins)
                check("live surfaces match reviewed pins", True)
        except Exception as exc:
            check("live surface versions and schemas available", False, type(exc).__name__)
    if args.pack != "scale":
        with gateway("thirdparty-codemode"):
            check_thirdparty(args.record_actors)
    with gateway("own-codemode") if args.pack != "thirdparty" else nullcontext():
        if args.pack == "all":
            from run import SEED
            from stage2_heldout_audit import verify
            frozen = json.loads(Path(__file__).with_name("stage2_exclusion_inputs.json").read_text())
            try:
                check("live held-out canonical fixture digest",
                      verify(SEED)["sha256"] == frozen["fixture_hashes"]["heldout"])
            except Exception as exc:
                check("live held-out canonical fixture digest", False, type(exc).__name__)
            check_own_apps()
            try:
                check("held-out owned Artifacts match across both routes", check_heldout_scope())
            except Exception as exc:
                check("held-out owned Artifacts match across both routes", False, type(exc).__name__)
        if args.pack != "thirdparty":
            try:
                session = Session(ownapps.url("codemode"), "Bearer " + ownapps.token("codemode"))
                with session.c:
                    if session.open() != 200:
                        raise ValueError("gateway initialization failed")
                    sources, cursors, cursor = set(), set(), None
                    while True:
                        error, raw = session.call("search", {"query": "", **({"cursor": cursor} if cursor else {})})
                        if error or not raw:
                            raise ValueError("gateway search failed")
                        page = json.loads(raw)
                        sources.update(tool["path"].split(".", 1)[0] for tool in page["tools"])
                        cursor = page.get("nextCursor")
                        if not cursor:
                            break
                        if cursor in cursors:
                            raise ValueError("gateway search cursor repeated")
                        cursors.add(cursor)
                    check("scale gateway has exactly the three eval apps", sources == set(ownapps.APPS), sorted(sources))
            except Exception as exc:
                check("scale gateway inventory", False, type(exc).__name__)
            with ThreadPoolExecutor(max_workers=2) as pool:
                for job in [pool.submit(copy_context().run, scale_checks, app) for app in ("moneybag", "nudge")]:
                    for row in job.result():
                        check(*row)
    print(f"\n{sum(results)}/{len(results)} checks passed")
    return 0 if all(results) else 1


def check_own_apps():
    # Own-app eval credentials (held-out and large-data packs).
    for app, minimum in (("codemode", 2), ("artifacts", 10), ("moneybag", 50), ("nudge", 10)):
        try:
            status, _, body = ownapps.rpc(app, "tools/list", {}, version="2025-11-25")
            n = len((body or {}).get("result", {}).get("tools", []))
            check(f"own-app eval credential: {app}", status == 200 and n >= minimum, f"{n} tools")
        except Exception as e:  # noqa: BLE001
            check(f"own-app eval credential: {app}", False, type(e).__name__)


def check_heldout_scope():
    from stage2_heldout_audit import DOCS
    from tasks import artifact_rows
    args = {"q": "eval-", "scope": "mine", "limit": 100}
    titles = {"eval-heldout-vendor", "eval-seed-alpha", "eval-seed-beta"}
    direct = {row["title"]: row["id"] for row in artifact_rows(query=args["q"], scope=args["scope"])
              if row["title"] in titles}
    session = Session(ownapps.url("codemode"), "Bearer " + ownapps.token("codemode"))
    with session.c:
        if session.open() != 200:
            return False
        code = (f"page = await tools.artifacts.artifact_list(**{args!r})\n"
                f"return {{row['title']: row['id'] for row in page['artifacts'] if row['title'] in {sorted(titles)!r}}}")
        error, raw = session.call("execute", {"code": code})
        body = json.loads(raw)
        return (not error and body["status"] == "completed" and not body.get("resultTruncated")
                and set(direct) == titles <= DOCS.keys() and body["result"] == direct)


def scale_checks(app):
    # The scale fixtures live under the shared eval identity.
    checks = []
    tool = "list_issues" if app == "nudge" else "entries_list"
    session = Session(ownapps.url("codemode"), "Bearer " + ownapps.token("codemode"))
    with session.c:
        if session.open() != 200:
            return [(f"{app} eval gateway initialization", False, "failed")]
        for scale, file in ((1000, "heavy-seed.json"), (5000, "heavy-large-seed.json")):
            fixture = json.loads(Path(__file__).with_name(file).read_text())[app]
            seen = {}
            for arm in ("direct", "gateway"):
                name = f"{app} {arm} fixture {scale}"
                try:
                    ids = fixture_rows(session if arm == "gateway" else None, app, tool, scale, fixture)
                except Exception as exc:
                    checks.append((name, False, str(exc) if type(exc) is ValueError else type(exc).__name__))
                else:
                    seen[arm] = ids
                    checks.append((name, len(ids) == fixture["count"] == scale, f"{len(ids)} unique rows"))
            checks.append((f"{app} fixture {scale} arm parity",
                           len(seen) == 2 and seen["direct"] == seen["gateway"], "row ID sets"))
    return checks


def fixture_rows(session, app, tool, scale, fixture):
    prefix = "eval-seed-heavy" if scale == 1000 else "eval-seed-scale-heavy"
    if app == "nudge":
        filters = {"teamId": fixture["team"], "limit": 100}
        cursor_fields = {"cursor": "nextCursor"}
    else:
        filters = {"from": "2026-01-01", "to": "2026-06-30", "tag": prefix, "status": "posted", "limit": 100}
        cursor_fields = {"cursor": "next_cursor", "cursor_date": "next_cursor_date", "cursor_amount": "next_cursor_amount"}
    seen, cursors, cursor = set(), set(), {}
    for _ in range(scale + 1):
        if session is None:
            data = ownapps.call(app, tool, filters | cursor)
            data = data.get("data", data)
            page = {"ids": [row["id"] for row in data["items"]],
                    "cursor": {key: data.get(field) for key, field in cursor_fields.items()}}
        else:
            code = (
                f"cursor = {cursor!r}\n"
                "ids = []\n"
                "for _ in range(5):\n"
                f"    page = await tools.{app}.{tool}(**({filters!r} | cursor))\n"
                "    page = page.get('data', page)\n"
                "    ids.extend(row['id'] for row in page['items'])\n"
                f"    cursor = {{key: page.get(field) for key, field in {cursor_fields!r}.items() "
                "if page.get(field) is not None}\n"
                "    if not cursor.get('cursor'):\n"
                "        break\n"
                "return {'ids': ids, 'cursor': cursor}"
            )
            error, raw = session.call("execute", {"code": code})
            value = json.loads(raw)
            if error or value.get("status") != "completed" or value.get("resultTruncated") or value.get("outputTruncated"):
                raise ValueError(f"gateway fixture page failed: {value.get('status')}")
            page = value["result"]
        ids = set(page["ids"])
        if len(ids) != len(page["ids"]) or seen & ids:
            raise ValueError("fixture repeated row IDs")
        seen.update(ids)
        cursor = {key: value for key, value in page["cursor"].items() if value is not None}
        if not cursor.get("cursor"):
            return seen
        state = tuple(cursor.items())
        if not ids or state in cursors:
            raise ValueError("fixture cursor did not advance")
        cursors.add(state)
    raise ValueError("fixture exceeded page bound")


if __name__ == "__main__":
    sys.exit(main())
