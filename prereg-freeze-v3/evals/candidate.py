"""Run a candidate against a disposable local DB and the three eval app accounts.

Run inside codemode's tools/owned-postgres.py, with --gateway and --monty paths,
followed by -- and the qualification command. Never uses the production DB,
service encryption key, browser login, or any non-eval upstream credential.
"""
import argparse
from contextlib import contextmanager
import hashlib
import http.client
import http.server
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import tempfile
import threading
import time
from urllib.parse import urlsplit, parse_qs

from mcp import APPS
from variants import response as variant_response
from variants import request as variant_request

HOST = "codemode.microapps.space"


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gateway", required=True, type=Path)
    ap.add_argument("--monty", required=True, type=Path)
    ap.add_argument("command", nargs=argparse.REMAINDER)
    args = ap.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        ap.error("supply a qualification command after --")
    database = os.environ["DATABASE_URL"]
    db = urlsplit(database)
    if db.hostname != "127.0.0.1" or db.username != "codemode_eval" or db.path != "/postgres" or db.port == 5432:
        raise ValueError("requires the owned-postgres disposable cluster")
    empty = subprocess.check_output(["psql", database, "-Atc",
                                     "SELECT count(*) FROM pg_tables WHERE schemaname='public'"], text=True).strip()
    if empty != "0":
        raise ValueError("candidate database must be empty")
    with candidate(args.gateway, args.monty, database) as (child_env, _):
        return subprocess.call(command, env=child_env)


@contextmanager
def candidate(binary, monty, database, spec=None):
    from mcp import token

    process_env = (os.environ if spec is None else
                   {key: os.environ[key] for key in ("PATH", "SSL_CERT_FILE", "SSL_CERT_DIR") if key in os.environ})
    if spec is None:
        spec = {app: (f"https://{app}.microapps.space/mcp", token(app)) for app in APPS}
    gateway_port = port()
    with tempfile.TemporaryDirectory(prefix="codemode-eval-candidate-") as folder:
        root = Path(folder)
        sources = root / "sources.toml"
        sources.write_text("sources = []\n")
        env = dict(process_env, CODEMODE_DATABASE_URL=database,
                   CODEMODE_BIND=f"127.0.0.1:{gateway_port}", CODEMODE_HOSTNAME=HOST,
                   CODEMODE_SOURCES_FILE=str(sources), CODEMODE_MONTY_BIN=str(monty.resolve()),
                   CODEMODE_ENCRYPTION_KEY=secrets.token_hex(32), CODEMODE_ID_ENABLED="false",
                   CODEMODE_ID_ACCESS_ENABLED="false", CODEMODE_LOG="warn")
        cookie = ""

        def api(method, path, body=None):
            nonlocal cookie
            headers = {"Host": HOST, "Origin": f"https://{HOST}", "Content-Type": "application/json"}
            if cookie:
                headers["Cookie"] = cookie
            connection = http.client.HTTPConnection("127.0.0.1", gateway_port, timeout=90)
            try:
                connection.request(method, path, None if body is None else json.dumps(body), headers)
                response = connection.getresponse()
                raw = response.read()
                if not 200 <= response.status < 300:
                    raise RuntimeError(f"candidate API {method} {path}: HTTP {response.status}")
                if response.getheader("Set-Cookie"):
                    cookie = response.getheader("Set-Cookie").split(";", 1)[0]
                return json.loads(raw) if raw else None
            finally:
                connection.close()

        class Proxy(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def do_GET(self):
                self.send_error(405)

            def do_DELETE(self):
                self.send_error(405)

            def do_POST(self):
                parsed = urlsplit(self.path)
                variant = parse_qs(parsed.query)
                manifest = variant.get("manifest", ["both"])[0]
                playbook = variant.get("playbook", ["on"])[0]
                inline = variant.get("inline_search", ["on"])[0]
                if manifest not in ("both", "instructions", "description") or playbook not in ("on", "off") or inline not in ("on", "off"):
                    self.send_error(400)
                    return
                if parsed.path != "/mcp":
                    self.send_error(404)
                    return
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 <= size <= 1_048_576:
                    self.send_error(413)
                    return
                headers = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "connection", "content-length", "transfer-encoding")}
                headers["Host"] = HOST
                connection = http.client.HTTPConnection("127.0.0.1", gateway_port, timeout=90)
                try:
                    raw = self.rfile.read(size)
                    if inline == "off":
                        raw = json.dumps(variant_request(json.loads(raw), inline)).encode()
                    connection.request("POST", "/mcp", raw, headers)
                    response = connection.getresponse()
                    raw = response.read()
                    if response.status == 200:
                        raw = variant_response(raw, response.getheader("Content-Type", ""), manifest, playbook, inline)
                    self.send_response(response.status)
                    for key, value in response.getheaders():
                        if key.lower() not in ("content-length", "transfer-encoding", "connection"):
                            self.send_header(key, value)
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                finally:
                    connection.close()

        with (root / "gateway.log").open("w") as log:
            gateway = subprocess.Popen([str(binary.resolve())], env=env, stdout=log, stderr=log)
            proxy = None
            try:
                deadline = time.monotonic() + 40
                while True:
                    try:
                        health = api("GET", "/healthz")
                        break
                    except (OSError, http.client.HTTPException):
                        if gateway.poll() is not None or time.monotonic() > deadline:
                            raise RuntimeError("candidate did not become ready") from None
                        time.sleep(.1)
                signed_in = api("POST", "/api/register", {"email": "eval-smoke" + chr(64) + "microapps.space", "password": secrets.token_urlsafe(32)})
                workspace = next(w for w in api("GET", "/api/workspaces") if w["allSources"])
                for app, (endpoint, credential) in spec.items():
                    source = api("POST", "/api/sources", {"slug": app, "kind": "mcp_http", "url": endpoint})
                    api("PUT", f"/api/accounts/{source['id']}", {"credential": credential})
                    api("POST", f"/api/sources/{source['id']}/sync")
                    deadline = time.monotonic() + 60
                    while True:
                        record = api("GET", f"/api/sources/{source['id']}")
                        if record["status"] == "ready":
                            break
                        if time.monotonic() > deadline:
                            raise RuntimeError(f"candidate {app} did not sync")
                        time.sleep(.25)
                    if app == "artifacts":
                        api("PUT", f"/api/workspaces/{workspace['id']}/policies", {"sourceId": source["id"], "sourceRevision": record["revision"], "upstreamName": "artifact_delete", "action": "block"})
                created = api("POST", "/api/tokens", {"name": "eval-codex-candidate", "workspaceId": workspace["id"]})
                token_file = root / "eval-token"
                token_file.touch(mode=0o600)
                token_file.write_text(created["token"])
                proxy = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Proxy)
                threading.Thread(target=proxy.serve_forever, daemon=True).start()
                child_env = dict(os.environ, CODEMODE_EVAL_ENDPOINT=f"http://127.0.0.1:{proxy.server_port}",
                                 CODEMODE_EVAL_TOKEN_FILE=str(token_file), CODEMODE_EVAL_WORKSPACE=workspace["id"],
                                 CODEMODE_EVAL_DATABASE_URL=database, CODEMODE_EVAL_TENANT=signed_in["user"]["tenantId"],
                                 CODEMODE_EVAL_CANDIDATE="true")
                with binary.open("rb") as stream:
                    child_env["CODEMODE_EVAL_BINARY_SHA256"] = hashlib.file_digest(stream, "sha256").hexdigest()
                yield child_env, health
            finally:
                if proxy:
                    proxy.shutdown()
                    proxy.server_close()
                gateway.terminate()
                try:
                    gateway.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    gateway.kill()
                    gateway.wait()


if __name__ == "__main__":
    raise SystemExit(main())
