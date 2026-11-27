# /// script
# dependencies = []
# ///
"""Measure the first no-task prompt request at a local receiving boundary."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import time
from unittest.mock import patch

import live_usage
import run
from thirdparty_waves import CELLS

PROMPT = "Stage 2 startup qualification. Reply with OK."


def trial(cell, arm, raw_catalog, pack, base_env):
    client = cell.split("-")[0]
    model = {"claude-opus-5.5": "claude-opus-5-5", "claude-sonnet-5.5": "claude-sonnet-5-5",
             "codex-gpt-6.1-sol": "gpt-6.1-sol"}[cell]
    started = None
    received = None

    class Receiver(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            nonlocal received
            received_at = time.monotonic()
            body = self.rfile.read(int(self.headers.get("content-length", 0)))
            path = self.path.split("?")[0]
            if path.endswith(("/messages", "/responses")) and PROMPT.encode() in body and received is None:
                received = received_at
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"type":"error","error":{"type":"invalid_request_error","message":"startup probe"}}')

    popen = live_usage.subprocess.Popen
    with ThreadingHTTPServer(("127.0.0.1", 0), Receiver) as server, TemporaryDirectory() as tmp:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        base_url = f"http://127.0.0.1:{server.server_port}"

        def launch(command, *args, env, **kwargs):
            nonlocal started
            if client == "claude":
                env = env | {"ANTHROPIC_BASE_URL": base_url, "ANTHROPIC_API_KEY": "local-startup-probe-placeholder"}
            else:
                env = env | {"OPENAI_BASE_URL": base_url + "/v1", "CODEX_API_KEY": "local-startup-probe"}
                options = {
                    "model_provider": "startup_probe",
                    "model_providers.startup_probe.name": "Startup probe",
                    "model_providers.startup_probe.wire_api": "responses",
                    "model_providers.startup_probe.base_url": base_url + "/v1",
                    "model_providers.startup_probe.env_key": "CODEX_API_KEY",
                    "model_providers.startup_probe.request_max_retries": 0,
                    "model_providers.startup_probe.stream_max_retries": 0,
                }
                command = [*command[:-1], *(arg for key, value in options.items()
                                           for arg in ("-c", f"{key}={json.dumps(value)}")), command[-1]]
            started = time.monotonic()
            return popen(command, *args, env=env, **kwargs)

        task = {"id": "startup", "prompt": PROMPT, "tags": ["qualification"],
                "grade": lambda ctx: (False, "local startup probe"), "teardown": None}
        try:
            with patch.object(live_usage.subprocess, "Popen", launch), patch.object(run, "PREAMBLE", ""):
                row = run.one(task, arm, 0, model, base_env, Path(tmp), client=client,
                              raw_catalog=raw_catalog if arm == "raw" else None, pack=pack, timeout=20)
        finally:
            server.shutdown()
            worker.join()
    return {"cell": cell, "arm": arm, "pack": pack, "local_receipt_seconds": round(received - started, 6) if received else None,
            "exit": row["exit"], "wall_seconds": row["wall_s"], "provider": "loopback no-task probe"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("raw_catalog", type=Path)
    parser.add_argument("--pack", choices=("heldout", "thirdparty"), default="heldout")
    args = parser.parse_args()
    base_env = run.env()
    catalog = args.raw_catalog.read_bytes()
    for cell, arms in CELLS.items():
        for arm in arms:
            print(json.dumps(trial(cell, arm, catalog, args.pack, base_env)), flush=True)
