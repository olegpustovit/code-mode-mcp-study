"""L3/L4 runner: run isolated client tasks and grade on app state.

Arms: codemode (only the codemode MCP) and direct (the apps' MCP servers directly, same eval accounts).
Usage: python3 evals/run.py [--repeats 3] [--jobs 6] [--arms codemode,direct] [--tasks id,id] [--out results/x.json]
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import hashlib
import json
import os
import re
import secrets
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import urlencode

from mcp import TOKENS, token, url
from tasks import TASKS, safe_teardown
from execute_metrics import metrics as execute_metrics
from live_usage import partial_total, run as run_with_usage
from request_usage import codex_first_request, claude_first_request, fresh_after_first

ROOT = Path(__file__).resolve().parents[1]
SEED = json.loads((ROOT / "evals/seed.json").read_text())
PREAMBLE = "Use only the MCP tools you have been given; do not run shell commands. Task: "
# Codex ships ChatGPT connectors (codex_apps) bound to the owner's real accounts; every run must disable them,
# plus anything else that is not the MCP under test. Codex's own deferred MCP tool search stays on (realistic).
ISOLATION = [f for feat in ("apps", "plugins", "remote_plugin", "browser_use", "browser_use_external", "computer_use",
                            "in_app_browser", "image_generation", "multi_agent", "skill_search", "tool_suggest",
                            "shell_tool", "unified_exec")
             for f in ("-c", f"features.{feat}=false")] + ["-c", 'web_search="disabled"']


def codex_home():
    """Isolated CODEX_HOME: shares only auth.json, so personal skills/config never leak into runs."""
    home = ROOT / ".codex-home"
    home.mkdir(exist_ok=True)
    link = home / "auth.json"
    if not link.exists():
        link.symlink_to(Path.home() / ".codex/auth.json")
    return home


def mcp_flags(arm, manifest="both", playbook="on", deferral="default", inline="on", pack="standard"):
    servers = {"codemode": "CODEMODE_EVAL_TOKEN"} if arm == "codemode" else \
        {a: f"EVAL_{a.upper()}_TOKEN" for a in ((pack,) if pack in ("nudge", "moneybag") else ("artifacts", "moneybag", "nudge"))}
    servers = {name: (url(name), variable) for name, variable in servers.items()}
    if pack == "thirdparty":
        from thirdparty import servers_for
        servers = servers_for(arm)
    flags = []
    for name, (endpoint, env) in servers.items():
        if name == "codemode" and (manifest != "both" or playbook != "on" or inline != "on"):
            endpoint += "?" + urlencode(dict(manifest=manifest, playbook=playbook, inline_search=inline))
        flags += ["-c", f'mcp_servers.{name}.url="{endpoint}"',
                  "-c", f'mcp_servers.{name}.bearer_token_env_var="{env}"',
                  "-c", f'mcp_servers.{name}.default_tools_approval_mode="approve"']
        if deferral != "default" or arm == "raw":
            omitted = ["direct" if deferral == "on" else "deferred"]
            flags += ["-c", f'mcp_servers.{name}.omit_tools_from={json.dumps(omitted)}']
    return flags


def deferral_flags(mode, tool_suggest="default"):
    if mode == "default":
        return []
    return ["-c", "features.code_mode=true", "-c", f"features.tool_suggest={'false' if tool_suggest == 'off' else 'true'}",
            "-c", f"features.code_mode_tool_search={'true' if mode == 'on' else 'false'}"]


def client_flags(arm):
    if arm == "raw":
        return ["-c", "features.code_mode_host=false", "-c", "features.code_mode=false"]
    return []


def experiment_jobs(tasks, arms, repeats, deferral, gateway_deferral="default"):
    for repeat in range(repeats):
        for index, task in enumerate(tasks):
            modes = (["on", "off"] if (index + repeat) % 2 == 0 else ["off", "on"]) if deferral == "compare" else [deferral]
            for arm in arms:
                if (arm if arm == "codemode" else "direct") in task["arms"]:
                    for mode in modes:
                        yield task, arm, repeat, gateway_deferral if arm == "codemode" and gateway_deferral != "default" else mode


def env():
    e = dict(os.environ, CODEX_HOME=str(codex_home()))
    e["CODEMODE_EVAL_TOKEN"] = token("codemode")
    for a in ("artifacts", "moneybag", "nudge"):
        e[f"EVAL_{a.upper()}_TOKEN"] = (TOKENS / f"eval-sources/{a}").read_text().strip()
    return e


def parse(jsonl):
    trace, answer, usage, shell = [], "", {}, 0
    answer_trace_end = 0
    for line in jsonl.splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        it = ev.get("item") or {}
        if ev.get("type") == "item.completed":
            if it.get("type") == "mcp_tool_call":
                result = it.get("result") or {}
                res = json.dumps(result)
                failed = bool(it.get("error")) or it.get("status") == "failed" or result.get("isError") is True or result.get("is_error") is True
                stdout_bytes = None
                # Codex's event format drops MCP isError; retain the gateway's explicit execution status.
                if it.get("server") == "codemode" and it.get("tool") == "execute":
                    bodies = [result.get("structuredContent")]
                    for content in result.get("content", []):
                        try:
                            bodies.append(json.loads(content.get("text", "")))
                        except (ValueError, TypeError):
                            continue
                    for execution in bodies:
                        if not isinstance(execution, dict):
                            continue
                        if execution.get("status") in ("failed", "timed_out", "expired"):
                            failed = True
                        if isinstance(execution.get("output"), str):
                            stdout_bytes = len(execution["output"].encode("utf-8"))
                trace.append({"server": it.get("server"), "tool": it.get("tool"), "arguments": it.get("arguments"),
                              "error": failed,
                              "result_bytes": len(res.encode("utf-8")), "stdout_bytes": stdout_bytes})
            elif it.get("type") == "agent_message":
                answer = it.get("text", "")
                answer_trace_end = len(trace)
            elif it.get("type") == "command_execution":
                shell += 1
        if ev.get("type") == "turn.completed":
            for k, v in (ev.get("usage") or {}).items():
                usage[k] = usage.get(k, 0) + v
    if answer:
        for call in reversed(trace[:answer_trace_end]):
            if call["server"] == "codemode" and call["tool"] == "execute":
                call["last_execute_before_answer"] = True
                break
    return trace, answer, usage, shell


def trace_metrics(trace):
    executes = [c for c in trace if c["server"] == "codemode" and c["tool"] == "execute"]
    last_success = max((i for i, call in enumerate(executes) if not call["error"]), default=0)
    client_calls = sum(c["server"] in ("codex", "claude", "builtin") for c in trace)
    final_output = next((call.get("stdout_bytes") for call in executes if call.get("last_execute_before_answer")), None)
    return {**execute_metrics(trace), "mcp_calls": len(trace) - client_calls, "total_tool_calls": len(trace),
            "client_tool_calls": client_calls, "execute_calls": len(executes),
            "execute_errors": sum(c["error"] for c in executes),
            "execute_errors_followed_by_success": sum(c["error"] for c in executes[:last_success]),
            "pre_execute_calls": next((i for i, c in enumerate(trace) if c["server"] == "codemode" and c["tool"] == "execute"), len(trace)),
            "search_result_bytes": [c["result_bytes"] for c in trace if c["server"] == "codemode" and c["tool"] == "search"],
            "found_mcp": any(c["server"] not in ("codex", "claude", "builtin") for c in trace),
            "search_calls": sum(c["tool"] == "search" for c in trace),
            "tool_errors": sum(c["error"] for c in trace),
            "result_bytes": sum(c["result_bytes"] for c in trace),
            "final_execute_output_bytes": final_output,
            "final_answer_after_large_output": final_output > 8192 if final_output is not None else None}


def one(t, arm, rep, model, base_env, transcripts, manifest="both", playbook="on", deferral="default", inline="on", client="codex", tool_suggest="default", capture_requests=False, raw_catalog=None, pack="standard", timeout=600, study=False, launch_check=None, score_checkpoint=None, scaffold_intent=None, before_spawn=None):
    run_id = secrets.token_hex(8 if pack == "thirdparty" else 3)
    cmd = ["codex", "exec", "--json", "--skip-git-repo-check", "-s", "read-only", *ISOLATION, *mcp_flags(arm, manifest, playbook, deferral, inline, pack), *deferral_flags(deferral, tool_suggest), *client_flags(arm)]
    if study:
        cmd += ["-c", 'model_reasoning_effort="medium"']
    if model:
        cmd += ["-m", model]
    ctx = {"run": run_id, "seed": SEED}
    if scaffold_intent is not None:
        ctx["scaffold_intent"] = scaffold_intent
    if snapshot := t.get("snapshot"):
        ctx["before"] = snapshot(ctx)
    if study and pack == "thirdparty":
        from tasks_thirdparty import fixture_evidence
        ctx["record_fixture_evidence"] = True
        ctx["fixture_evidence"] = {"before": fixture_evidence(ctx["before"], t["service"])}
    if preserve := t.get("preserve"):
        baseline = preserve()
    values = t["prompt_values"](ctx) if "prompt_values" in t else {}
    prompt = PREAMBLE + t["prompt"].format(run=run_id, **values)
    thirdparty_write = pack == "thirdparty" and "write" in t["tags"]
    if thirdparty_write:
        from thirdparty import WRITE_INTERVAL
        time.sleep(WRITE_INTERVAL)
    timing = {}
    requests = []
    usage_receipt = transcripts / f"{t['id']}.{arm}.{rep}.{run_id}.usage.jsonl"
    with tempfile.TemporaryDirectory() as cwd:
        child_env = base_env
        if pack == "thirdparty":
            from thirdparty import servers_for
            variables = {variable for _, variable in servers_for(arm).values()}
            child_env = {name: value for name, value in base_env.items()
                         if name in variables | {"HOME", "PATH", "USER", "LANG", "TZ", "SSL_CERT_FILE",
                                                  "SSL_CERT_DIR", "TERM", "XDG_RUNTIME_DIR"}}
        if arm == "raw" and raw_catalog is not None:
            catalog = Path(cwd) / "direct-model-catalog.json"
            catalog.write_bytes(raw_catalog)
            cmd += ["-c", f"model_catalog_json={json.dumps(str(catalog))}"]
        if client == "codex":
            home = Path(cwd) / "codex-home"
            home.mkdir(mode=0o700)
            (home / "auth.json").symlink_to(Path(base_env["CODEX_HOME"]) / "auth.json")
            child_env = dict(child_env, CODEX_HOME=str(home))
        if client == "claude":
            from claude_client import invoke
            out, err, rc, usage_complete, live_requests = invoke(
                prompt, arm, model, child_env, cwd, pack, receipt=usage_receipt, timeout=timeout, study=study, timing=timing, launch_check=launch_check, before_spawn=before_spawn)
        else:
            out, err, rc, usage_complete, live_requests = run_with_usage(
                cmd + [prompt], cwd=cwd, env=child_env, receipt=usage_receipt, client=client, timeout=timeout, request_limit=30 if study else None, timing=timing, launch_check=launch_check, before_spawn=before_spawn)
        if client == "codex" and capture_requests:
            requests = codex_first_request(home)
    wall = round(timing["wall_s"], 3)
    if pack == "thirdparty":
        from thirdparty import SERVERS
        variables = [variable for _, variable in SERVERS.values()]
    else:
        variables = ["CODEMODE_EVAL_TOKEN", "EVAL_ARTIFACTS_TOKEN", "EVAL_MONEYBAG_TOKEN", "EVAL_NUDGE_TOKEN"]
    for variable in variables:
        if secret := base_env.get(variable):
            out, err = out.replace(secret, "<redacted>"), err.replace(secret, "<redacted>")
    (transcripts / f"{t['id']}.{arm}.{rep}.{run_id}.jsonl").write_text(out)
    (transcripts / f"{t['id']}.{arm}.{rep}.{run_id}.err").write_text(err)
    if client == "claude":
        from claude_client import parse as parse_claude
        trace, answer, usage, shell = parse_claude(out)
        if capture_requests:
            requests = claude_first_request(out)
    else:
        trace, answer, usage, shell = parse(out)
    client_count = len(live_requests)
    count_basis = "completed request usage records"
    if client == "claude":
        for line in reversed(out.splitlines()):
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if event.get("type") == "result":
                if isinstance(event.get("num_turns"), int):
                    client_count = event["num_turns"]
                    count_basis = "result.num_turns"
                break
    if not usage_complete:
        usage = partial_total(live_requests, client)
    ctx.update(answer=answer, trace=trace)
    try:
        ok, detail = t["grade"](ctx)
    except Exception as e:
        ok, detail = False, f"grader error: {e}"
        if pack == "thirdparty":
            ctx["unexpected_state"] = True
    # "codex" is Codex's built-in resource listing (list_mcp_resources), not a third-party connector.
    allowed = {"claude" if client == "claude" else "codex"} | ({"codemode"} if arm == "codemode" else {"artifacts", "moneybag", "nudge"})
    if pack == "thirdparty":
        from thirdparty import servers_for
        allowed = {client, *servers_for(arm)}
        if shell or rc != 0:
            ok, detail = False, f"invalid client exit or shell use; {detail}"
    if study:
        allowed = {client} | {name for name in ("codemode", "nudge", "moneybag", "artifacts", "github", "stripe")
                              if f"mcp_servers.{name}.url=" in " ".join(cmd)}
        if shell or rc != 0:
            ok, detail = False, f"invalid client exit or shell use; {detail}"
    foreign = sorted({c["server"] for c in trace} - allowed)
    if foreign:  # a call outside the MCP under test (e.g. a ChatGPT connector) invalidates the run
        ok, detail = False, f"CONTAMINATED servers={foreign}; {detail}"
    diagnostics = out + err
    throttle_patterns = {
        "http_429": r"HTTP 429",
        "secondary_limit": r"secondary rate limit|abuse detection",
        "stripe_global_rate": r"global-rate",
        "stripe_endpoint_rate": r"endpoint-rate",
        "stripe_concurrency": r"(?:global|endpoint)-concurrency",
        "provider_quota": r"insufficient_quota|usage_limit_reached|credit balance is too low|out of extra usage",
    }
    throttles = [name for name, pattern in throttle_patterns.items()
                 if re.search(pattern, diagnostics, re.IGNORECASE)]
    row = {"task": t["id"], "tags": t["tags"], "arm": arm, "repeat": rep, "tool_deferral": deferral, "run": run_id, "pass": bool(ok),
            "detail": str(detail)[:300], "exit": rc, "wall_s": wall, "usage": usage, "usage_complete": usage_complete,
            "client_count": client_count, "client_count_basis": count_basis,
            "usage_receipt": usage_receipt.name, **trace_metrics(trace),
            "shell_commands": shell, "answer": answer[:400],
            "contaminated": foreign,
            "http_429": diagnostics.count("HTTP 429"), "throttles": throttles,
            **({"request_input_usage": requests,
                "fresh_after_first": fresh_after_first(usage, requests)} if capture_requests else {})}

    if preserve:
        from tasks_heldout import preservation_digest
        row["restoration_baseline"] = preservation_digest(baseline)
        if "read" in t["tags"]:
            try:
                changed = preserve() != baseline
            except Exception:
                changed = True
            if changed:
                row |= {"pass": False, "teardown_error": "read preservation check failed"}
                if score_checkpoint:
                    score_checkpoint(row)
                return row
    if pack == "thirdparty":
        row.update(state_hashes=ctx.get("state_hashes"), unexpected_state=bool(ctx.get("unexpected_state")))
        if study:
            from tasks_thirdparty import fingerprint, restoration_state
            row["fixture_evidence"] = ctx["fixture_evidence"]
            row["restoration_baseline"] = fingerprint(restoration_state(ctx["before"], t["id"], run_id))
            if ctx.get("unexpected_state"):
                row["pass"] = False
        receipt = transcripts / f"{t['id']}.{arm}.{rep}.{run_id}.grade.json"
        with receipt.open("x") as output:
            json.dump(row, output)
            output.flush()
            os.fsync(output.fileno())
        if study and ctx.get("unexpected_state"):
            row |= {"pass": False, "teardown_error": "unexpected fixture changes"}
            if score_checkpoint:
                score_checkpoint(row)
            return row
        if ctx.get("unexpected_state"):
            raise RuntimeError(f"unexpected fixture changes, inspect {receipt}")
        if t.get("teardown"):
            if thirdparty_write:
                time.sleep(WRITE_INTERVAL)
            if not study:
                t["teardown"](ctx)
        if not study:
            return row | {"teardown_error": None}
    if score_checkpoint:
        score_checkpoint(row)
    cleanup_error = safe_teardown(t, ctx, capture_all=study)
    if pack == "thirdparty" and study and not cleanup_error:
        from tasks_thirdparty import restoration_verified, snapshot as thirdparty_snapshot
        try:
            if not restoration_verified(thirdparty_snapshot(), t["id"], run_id, row["restoration_baseline"]):
                cleanup_error = "post-cleanup third-party fixture mismatch"
        except Exception:
            cleanup_error = "post-cleanup third-party fixture unavailable"
    if preserve and not cleanup_error:
        try:
            if preserve() != baseline:
                cleanup_error = "post-cleanup fixture mismatch"
        except Exception:
            cleanup_error = "post-cleanup fixture unavailable"
    return row | {"teardown_error": cleanup_error, "pass": row["pass"] and (cleanup_error is None or not study)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--arms", default="codemode,direct")
    ap.add_argument("--tasks", default="")
    ap.add_argument("--model", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--pack", choices=("standard", "heavy", "heavy-large", "aggregation", "thirdparty"), default="standard",
                    help="aggregation: strict histogram and sum tasks using the 1,000-row heavy fixtures")
    ap.add_argument("--client", choices=("codex", "claude"), default="codex", help="E7: Claude Code print/stream-json instead of Codex")
    ap.add_argument("--manifest-placement", choices=("both", "instructions", "description"), default="both", help="E2: candidate prompt placement")
    ap.add_argument("--playbook", choices=("on", "off"), default="on", help="E3: candidate usage contract")
    ap.add_argument("--tool-deferral", choices=("default", "on", "off", "compare"), default="default", help="E5: current Codex code_mode_tool_search on/off, with matching MCP exposure")
    ap.add_argument("--inline-search", choices=("on", "off"), default="on", help="E4: disable the inline search binding in code submissions (starter recipes do not use it)")
    ap.add_argument("--gateway-deferral", choices=("default", "off"), default="default", help="qualified gateway-only profile; direct arm retains its default client configuration")
    ap.add_argument("--tool-suggest", choices=("default", "off"), default="default", help="probe whether native tool suggestions are needed for the two-tool gateway")
    ap.add_argument("--blocks", action="store_true", help="discard one warm-up from metrics per arm, then complete that arm before the next")
    ap.add_argument("--raw-model-catalog", type=Path, help="isolated Codex catalog with the selected model in direct tool mode")
    ap.add_argument("--dry-config", action="store_true", help="print third-party MCP configs without resolving tokens or spawning a client")
    ap.add_argument("--study-cell", choices=("claude-opus-5.5", "codex-gpt-6.1-sol", "claude-sonnet-5.5"))
    ap.add_argument("--qualification", action="store_true", help="run separate readonly third-party qualification prompts")
    ap.add_argument("--wave", type=int, choices=(1, 2, 3), help="run one wave for a third-party study cell")
    a = ap.parse_args()
    if a.dry_config:
        if a.pack != "thirdparty":
            ap.error("--dry-config requires the thirdparty pack")
        from claude_client import configuration
        print(json.dumps({
            "claude": {arm: configuration(arm, a.pack) for arm in ("codemode", "direct")},
            "codex": {arm: [*ISOLATION, *mcp_flags(arm, pack=a.pack), *client_flags(arm)]
                      for arm in ("codemode", "raw", "host")},
        }, indent=2))
        return
    if a.pack == "thirdparty":
        from thirdparty_waves import CELLS
        if not a.study_cell or not (a.wave or a.qualification) or not a.model or a.client != a.study_cell.split("-")[0]:
            ap.error("thirdparty requires --study-cell, --wave, an explicit --model and the matching --client")
        if a.jobs not in (1, 2) or a.blocks or a.repeats != 3 or a.tool_deferral != "default" or a.gateway_deferral != "default":
            ap.error("thirdparty requires the three-wave design, default surfaces and at most two workers")
        if a.qualification and (a.wave or a.tasks):
            ap.error("qualification uses its own prompts and does not take --wave or --tasks")
        a.arms = ",".join(CELLS[a.study_cell])
    elif a.qualification:
        ap.error("--qualification requires the thirdparty pack")

    if a.gateway_deferral != "default" and a.tool_deferral != "default":
        ap.error("use either the matched deferral experiment or the qualified gateway profile")
    if a.client == "claude" and (a.manifest_placement != "both" or a.playbook != "on" or a.inline_search != "on" or a.tool_deferral != "default" or a.gateway_deferral != "default" or a.tool_suggest != "default"):
        ap.error("Claude comparison currently uses the unmodified server surface; Codex ablation flags do not apply")
    if (a.manifest_placement != "both" or a.playbook != "on" or a.inline_search != "on") and os.environ.get("CODEMODE_EVAL_CANDIDATE") != "true":
        ap.error("prompt ablations require the disposable candidate proxy")
    arms = a.arms.split(",")
    if (a.repeats < 1 or a.jobs < 1 or len(set(arms)) != len(arms)
            or not set(arms) <= {"codemode", "direct", "raw", "host"}):
        ap.error("choose distinct valid arms and positive repeats/jobs")
    if a.client == "claude" and "host" in arms:
        ap.error("Codex host mode has no Claude arm")
    if "raw" in arms and a.tool_deferral != "default":
        ap.error("raw MCP requires the default tool exposure")
    if a.blocks and a.tool_deferral == "compare":
        ap.error("each block needs one prompt prefix per arm")
    raw_catalog = None
    if a.raw_model_catalog:
        if a.client != "codex" or "raw" not in arms or not a.model:
            ap.error("a raw model catalog requires a Codex raw arm and an explicit model")
        raw_catalog = a.raw_model_catalog.read_bytes()
        models = json.loads(raw_catalog)["models"]
        if len(models) != 1 or models[0].get("slug") != a.model or models[0].get("tool_mode") != "direct":
            ap.error("raw model catalog must contain only the selected model with tool_mode=direct")
    available = TASKS
    fixture_manifest = None
    if a.pack == "thirdparty":
        from thirdparty import MANIFEST
        from tasks_thirdparty import TASKS as thirdparty_tasks, qualification_tasks
        import fcntl
        # Protect the shared sandbox against concurrent invocations on the study host.
        sandbox_lock = MANIFEST.with_suffix(".lock").open("a")
        try:
            fcntl.flock(sandbox_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            ap.error("another third-party study run owns the sandbox")
        subprocess.run(["uv", "run", str(ROOT / "evals/setup_check.py"), "--pack", "thirdparty"], check=True)
        available = qualification_tasks() if a.qualification else thirdparty_tasks
        fixture_manifest = json.loads(MANIFEST.read_text())
    elif a.pack != "standard":
        import heavy
        if a.pack == "heavy-large":
            heavy.large_fixture()
        if not heavy.MANIFEST.is_file():
            ap.error("seed the selected heavy fixture pack first")
        fixture_manifest = json.loads(heavy.MANIFEST.read_text())
        available = heavy.aggregation_tasks() if a.pack == "aggregation" else heavy.tasks()
        if a.pack == "aggregation" and any(fixture_manifest[app]["count"] < 150 for app in ("nudge", "moneybag")):
            ap.error("aggregation checks require at least 150 rows per app")
    picked = [t for t in available if not a.tasks or t["id"] in a.tasks.split(",")]
    if not picked:
        ap.error("no tasks matched the selected pack")
    stamp = dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ")
    out = Path(a.out) if a.out else ROOT / f"results/evals-{stamp}.json"
    if out.exists():
        ap.error(f"receipt already exists: {out}; choose a new output path")
    transcripts = ROOT / "results/transcripts" / stamp
    transcripts.mkdir(parents=True, exist_ok=True)
    if a.pack == "thirdparty":
        from thirdparty_waves import blocks as study_blocks
        base_env = dict(os.environ, CODEX_HOME=str(codex_home()))
        task_by_id = {t["id"]: t for t in picked}
        scheduled = [
            [(task_by_id[block["task"]], arm, a.wave - 1, "default") for arm in block["arms"]]
            for block in study_blocks()
            if block["wave"] == a.wave and block["cell"] == a.study_cell and block["task"] in task_by_id
        ]
        if a.qualification:
            scheduled = [[(task, arm, -1, "default") for arm in arms] for task in picked]
        jobs = [job for block in scheduled for job in block]
    else:
        base_env = env()
        jobs = list(experiment_jobs(picked, arms, a.repeats, a.tool_deferral, a.gateway_deferral))
    if any(not any(job[1] == arm for job in jobs) for arm in arms):
        ap.error("each arm must have at least one eligible task")
    rows, warmups = [], []
    harness_commit = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    harness_dirty = bool(subprocess.check_output(["git", "-C", str(ROOT), "status", "--porcelain", "--", "evals"], text=True).strip())
    def run(job):
        t, arm, rep, mode = job
        # The scale fixtures belong to the eval identity, which exposes all three own apps.
        return one(t, arm, rep, a.model, base_env, transcripts, a.manifest_placement,
                   a.playbook, mode, a.inline_search, a.client, a.tool_suggest, a.blocks or a.pack == "thirdparty", raw_catalog, a.pack)

    blocks = scheduled if a.pack == "thirdparty" else [[job for job in jobs if job[1] == arm] for arm in arms] if a.blocks else [jobs]
    for block in blocks:
        if a.blocks:
            t, arm, _, mode = next((job for job in block if "read" in job[0]["tags"]), block[0])
            if a.pack != "standard":
                t = next(task for task in TASKS if task["id"] == "art-codeword")
            warmups.append(run((t, arm, -1, mode)))
            print(f"Warm-up {arm} {t['id']}: exit={warmups[-1]['exit']}, pass={warmups[-1]['pass']}", flush=True)
        if a.pack == "thirdparty":
            # One active attempt keeps both shared tenants quiescent during snapshot and reset.
            for job in block:
                rows.append(run(job))
                if "write" in job[0]["tags"]:
                    from thirdparty import WRITE_INTERVAL
                    time.sleep(WRITE_INTERVAL)
            continue
        with cf.ThreadPoolExecutor(a.jobs) as pool:
            futs = [pool.submit(run, job) for job in block]
            for f in cf.as_completed(futs):
                row = f.result()
                rows.append(row)
                print(f"{'PASS' if row['pass'] else 'FAIL'} {row['task']:<22} {row['arm']:<8} r{row['repeat']} {row['tool_deferral']} "
                      f"{row['wall_s']:>6}s in={row['usage'].get('input_tokens', 0):>7} mcp={row['mcp_calls']} {row['detail'][:70]}", flush=True)
    with out.open("x") as receipt:
        receipt.write(json.dumps({"stamp": stamp, "model": a.model or f"{a.client} default", "repeats": a.repeats,
                               "jobs": a.jobs, "client": a.client, "client_version": subprocess.check_output([a.client, "--version"], text=True).strip(),
                               "harness_commit": harness_commit, "harness_dirty": harness_dirty,
                               "candidate_binary_sha256": os.environ.get("CODEMODE_EVAL_BINARY_SHA256"),
                               "arms": arms, "manifest_placement": a.manifest_placement, "playbook": a.playbook,
                               "tool_deferral": a.tool_deferral, "gateway_deferral": a.gateway_deferral, "tool_suggest": a.tool_suggest,
                               "inline_search": a.inline_search,
                               "blocked_arms": a.blocks, "warmups_excluded": warmups,
                               "codex_arm_flags": {arm: client_flags(arm) for arm in arms} if a.client == "codex" else None,
                               "raw_model_catalog_sha256": hashlib.sha256(raw_catalog).hexdigest() if raw_catalog else None,
                               "pack": a.pack, "fixture_manifest": fixture_manifest,
                               "study_cell": a.study_cell, "wave": a.wave, "qualification": a.qualification,
                               "rows": sorted(rows, key=lambda r: (r["task"], r["arm"], r["repeat"], r["tool_deferral"]))}, indent=2))
    print("wrote", out)


if __name__ == "__main__":
    main()
