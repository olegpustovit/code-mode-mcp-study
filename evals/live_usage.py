"""Journal usage events while the client is still running."""
import json
import os
from pathlib import Path
import subprocess
import time


class SpawnFailed(RuntimeError):
    """The CLI could not start and therefore could not dispatch."""


def run(command, *, cwd, env, receipt, client, timeout, request_limit=None, study=False, timing=None, launch_check=None, before_spawn=None):
    root = Path(cwd)
    stdout = root / "stdout"
    stderr = root / "stderr"
    offsets = {}
    previous = None
    complete = native_limit = False
    requests = {}

    with receipt.open("x") as journal, stdout.open("wb") as out, stderr.open("wb") as err:
        def save(event):
            journal.write(json.dumps(event) + "\n")
            journal.flush()
            os.fsync(journal.fileno())

        def drain():
            nonlocal previous, complete, native_limit
            paths = [stdout] if client == "claude" else sorted(
                (Path(env["CODEX_HOME"]) / "sessions").rglob("rollout-*.jsonl"))
            for path in paths:
                with path.open("rb") as stream:
                    stream.seek(offsets.get(path, 0))
                    while (line := stream.readline()).endswith(b"\n"):
                        offsets[path] = stream.tell()
                        try:
                            event = json.loads(line)
                        except ValueError:
                            continue
                        kind = event.get("type")
                        if client == "claude":
                            if kind == "assistant":
                                message = event.get("message") or {}
                                usage = message.get("usage") or {}
                                key = message.get("id")
                                if key and "input_tokens" in usage and requests.get(key) != usage:
                                    requests[key] = usage
                                    save({"type": "assistant", "id": key, "usage": usage})
                            elif kind == "result":
                                native_limit = event.get("subtype") == "error_max_turns"
                                if usage := event.get("usage"):
                                    complete = native_limit or not event.get("is_error")
                                    row = {"type": "result", "usage": usage}
                                    if isinstance(event.get("num_turns"), int):
                                        row["num_turns"] = event["num_turns"]
                                    save(row)
                        elif kind == "event_msg":
                            payload = event.get("payload") or {}
                            info = payload.get("info") or {}
                            total = info.get("total_token_usage")
                            last = info.get("last_token_usage")
                            if payload.get("type") == "token_count" and last and total and total != previous:
                                previous = total
                                requests[len(requests)] = last
                                save({"type": "token_count", "usage": last, "total": total})
                            elif payload.get("type") == "task_complete":
                                complete = True

        if launch_check is not None:
            from stage2_binding import launch_signature
            launch_check(launch_signature(command, cwd, env))
        save({"usage_complete": False})
        if before_spawn is not None:
            before_spawn()
        started = time.monotonic()
        try:
            process = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err)
        except (FileNotFoundError, PermissionError) as exc:
            if request_limit is None and not study:
                raise
            code = ("CLI_EXECUTABLE_NOT_FOUND" if isinstance(exc, FileNotFoundError)
                    else "CLI_EXEC_PERMISSION_DENIED")
            raise SpawnFailed(code) from exc
        with process:
            deadline = started + timeout
            limited = False
            try:
                while process.poll() is None:
                    drain()
                    if request_limit is not None and len(requests) >= request_limit:
                        limited = True
                        process.kill()
                        process.wait()
                        break
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        process.kill()
                        process.wait()
                        break
                    time.sleep(min(0.05, remaining))
                else:
                    remaining = 1
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
                if timing is not None:
                    timing["wall_s"] = time.monotonic() - started
                drain()
            rc = "request_limit" if limited else "timeout" if remaining <= 0 else process.returncode
        if native_limit and rc != "timeout":
            rc = "request_limit"
        complete = complete and (rc == 0 or native_limit) and bool(requests)
        save({"usage_complete": complete, "exit": rc})
    return stdout.read_text(errors="replace"), stderr.read_text(errors="replace"), rc, complete, list(requests.values())


def partial_total(requests, client):
    from request_usage import counts
    total = {}
    for usage in requests:
        for key, value in (counts(usage, client) | {"output_tokens": usage.get("output_tokens", 0)}).items():
            total[key] = total.get(key, 0) + value
    return total
