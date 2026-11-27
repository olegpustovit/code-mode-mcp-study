"""L1: protocol and spec conformance against the deployed gateway. Deterministic, no model.

Prints a JSON list of {id, rule, ok, detail}. Rules without an automated check are listed as unverified.
"""
import json
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

from mcp import CODEMODE, TOKENS, rpc, token

CODEMODE_REPO = Path(__file__).resolve().parents[2] / "codemode"
ERAS = ("2025-11-25", "2026-07-28")


def get(path):
    req = urllib.request.Request(CODEMODE + path, headers={"User-Agent": "codemode-evals/0.1"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def checks():
    out = []

    def check(cid, rule, fn):
        try:
            ok, detail = fn()
        except Exception as e:  # a probe crash is a failed check, not a harness crash
            ok, detail = False, f"probe error: {e}"
        out.append({"id": cid, "rule": rule, "ok": bool(ok), "detail": detail})

    def unauth():
        s, h, _ = rpc("codemode", "tools/list", bearer="")
        www = h.get("WWW-Authenticate") or h.get("www-authenticate") or ""
        return s == 401 and "resource_metadata" in www, f"{s} {www[:120]}"
    check("auth.401", "Unauthenticated /mcp returns 401 with WWW-Authenticate resource metadata", unauth)

    def bad_token():
        s, _, _ = rpc("codemode", "tools/list", bearer="cm_" + "A" * 43)
        return s == 401, f"HTTP {s}"
    check("auth.bad-token", "An unknown personal token is rejected", bad_token)

    def prm(path):
        def f():
            d = get(f"/.well-known/oauth-protected-resource{path}")
            return d.get("resource") == CODEMODE + path and d.get("authorization_servers"), json.dumps(d)[:200]
        return f
    check("auth.prm-mcp", "Protected-resource metadata published for /mcp", prm("/mcp"))
    retired = get("/healthz").get("schemaVersion", 0) >= 27
    def admin_metadata():
        if not retired:
            return prm("/mcp-admin")()
        try:
            get("/.well-known/oauth-protected-resource/mcp-admin")
        except urllib.error.HTTPError as error:
            return error.code == 404, f"HTTP {error.code}"
        return False, "retired resource still has metadata"
    check("auth.prm-admin", "Administration metadata matches the release surface", admin_metadata)


    def as_meta():
        d = get("/.well-known/oauth-authorization-server")
        ok = "S256" in d.get("code_challenge_methods_supported", []) and d.get("registration_endpoint") \
            and d.get("client_id_metadata_document_supported", True)
        return ok, f"pkce={d.get('code_challenge_methods_supported')} dcr={bool(d.get('registration_endpoint'))} cimd={d.get('client_id_metadata_document_supported')}"
    check("auth.as-metadata", "OAuth 2.1 AS metadata: PKCE S256, DCR, CIMD", as_meta)

    def admin_rejects_mcp_token():
        s, _, _ = rpc("codemode", "tools/list", endpoint=CODEMODE + "/mcp-admin")
        return (s == 404 if retired else s in (401, 403)), f"HTTP {s}"
    check("auth.audience", "An /mcp token is rejected at /mcp-admin", admin_rejects_mcp_token)

    for era in ERAS:
        def two_tools(era=era):
            s, _, b = rpc("codemode", "tools/list", version=era)
            names = sorted(t["name"] for t in b["result"]["tools"])
            return s == 200 and names == ["execute", "search"], f"{era}: {names}"
        check(f"surface.tools.{era}", f"/mcp lists exactly search and execute ({era})", two_tools)

        def init(era=era):
            if era >= "2026-07-28":
                s, _, b = rpc("codemode", "server/discover", version=era)
                got = (b or {}).get("result", {}).get("supportedVersions", [])
                return s == 200 and era in got, f"discover supportedVersions={got}"
            s, _, b = rpc("codemode", "initialize", {"protocolVersion": era, "capabilities": {},
                                                    "clientInfo": {"name": "codemode-evals", "version": "0"}}, version=era)
            got = (b or {}).get("result", {}).get("protocolVersion")
            return s == 200 and got == era, f"negotiated {got}"
        check(f"surface.init.{era}", f"{era} handshake (initialize or server/discover)", init)

    def server_info():
        _, _, b = rpc("codemode", "initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                                "clientInfo": {"name": "codemode-evals", "version": "0"}})
        info = b["result"].get("serverInfo", {})
        return info.get("name") not in (None, "", "rmcp"), f"serverInfo={info}"
    check("surface.server-info", "initialize names the server (not the SDK default)", server_info)

    def names_sources():
        _, _, b = rpc("codemode", "tools/list")
        text = " ".join(t["description"] for t in b["result"]["tools"])
        _, _, i = rpc("codemode", "initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                                "clientInfo": {"name": "codemode-evals", "version": "0"}})
        text += " " + (i["result"].get("instructions") or "")
        missing = [a for a in ("artifacts", "moneybag", "nudge") if a not in text.lower()]
        return not missing, f"sources not named in tool descriptions/instructions: {missing}"
    check("surface.discoverable", "Tool descriptions or instructions name the workspace's connected sources (deferred-tool clients search on them)", names_sources)

    def schemas():
        _, _, b = rpc("codemode", "tools/list")
        props = {t["name"]: set(t["inputSchema"].get("properties", {})) for t in b["result"]["tools"]}
        extra = props.get("execute", set()) - {"code"}
        ok = props.get("search") == {"query", "detail", "cursor"} and "code" in props.get("execute", set())
        return ok, f"{ {k: sorted(v) for k, v in props.items()} }" + (f"; undocumented execute fields {sorted(extra)} (AGENTS.md lists only code)" if extra else "")
    check("surface.inputs", "search(query, detail, cursor) and execute(code) input shapes", schemas)

    def smoke():
        tok = TOKENS / "eval-token"
        p = subprocess.run([sys.executable, str(CODEMODE_REPO / "tools/smoke.py"), CODEMODE, "codemode.microapps.space", str(tok)],
                           capture_output=True, text=True, timeout=300)
        tail = (p.stdout + p.stderr).strip().splitlines()[-1:] or [""]
        return p.returncode == 0, tail[0][:200]
    check("smoke.repo", "codemode tools/smoke.py passes against public HTTPS (both eras, errors, truncation)", smoke)

    def token_not_echoed():
        _, _, b = rpc("codemode", "tools/call", {"name": "search", "arguments": {"query": "token"}})
        return token("codemode") not in json.dumps(b), "search output does not contain the bearer"
    check("secrets.search", "Bearer token never appears in tool output", token_not_echoed)
    return out


# Spec rules from AGENTS.md "Rules that must hold" and plan saqdh2xm7jcd; mapped to L1/L2 check ids.
SPEC = [
    ("Never run Monty in the gateway process", ["l2.crash-isolation"]),
    ("The sandbox has no network and no secrets", ["l2.no-network", "l2.no-env", "l2.no-files"]),
    ("Never pass the agent's token to an upstream", ["unverified: needs upstream request log"]),
    ("Tokens are bound to a workspace and resource", ["auth.audience", "auth.prm-mcp", "auth.prm-admin"]),
    ("The gateway validates every frame from a worker", ["unverified: covered by codemode unit tests only"]),
    ("Policies are allow or block; blocked calls raise PermissionError before dispatch", ["l2.blocked"]),
    ("Every execution is audited", ["l2.audit"]),
    ("Tool failures surface as precise, catchable Python exceptions", ["l2.bad-args", "l2.unknown-tool"]),
    ("/mcp exposes exactly search and execute", ["surface.tools.2025-11-25", "surface.tools.2026-07-28"]),
    ("One endpoint serves 2026-07-28 and 2025-11-25 clients", ["surface.init.2025-11-25", "surface.init.2026-07-28"]),
    ("Limit: 60 s execution", ["l2.deadline"]),
    ("Limit: 64 MB per worker", ["l2.memory"]),
    ("Limit: 100 tool calls per execution", ["l2.call-cap", "l2.call-cap-sequential"]),
    ("Limit: 64 KB source", ["l2.source-size"]),
    ("Output truncated at a fixed budget", ["l2.truncation"]),
    ("asyncio.gather runs tool calls concurrently", ["l2.gather"]),
    ("OAuth 2.1 with PKCE, CIMD first, DCR fallback, PATs", ["auth.as-metadata"]),
]


if __name__ == "__main__":
    print(json.dumps(checks(), indent=2))
