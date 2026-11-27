# /// script
# dependencies = ["httpx"]
# ///
"""Run a frozen Stage 2 manifest in slot order, one matched block at a time."""
import argparse
from contextlib import ExitStack, contextmanager, nullcontext
from datetime import UTC, datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from live_usage import SpawnFailed
from stage2_binding import UPSTREAM_ROUTES, digest
from stage2_receipts import MODELS


def now():
    return datetime.now(UTC).isoformat()


def write(path, value):
    temporary = path.with_suffix(".tmp")
    with temporary.open("w") as output:
        json.dump(value, output)
        output.flush()
        os.fsync(output.fileno())
    temporary.replace(path)
    sync_dir(path.parent)


def append_entry(path, value):
    """Publish a complete entry with create-only semantics."""
    with NamedTemporaryFile(mode="w", dir=path.parent) as temporary:
        json.dump(value, temporary)
        temporary.flush()
        os.fsync(temporary.fileno())
        os.link(temporary.name, path)
        sync_dir(path.parent)


def sync_dir(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def usage_digest(folder, row):
    name = row.get("usage_receipt")
    if name is None:
        return None
    if Path(name).name != name:
        raise ValueError("usage journal must be inside its attempt folder")
    return digest(folder / name)


class PredispatchPending(RuntimeError):
    def __init__(self, reason, *, restored=True):
        super().__init__(reason)
        self.restored = restored


class BlockPreflightPending(RuntimeError):
    pass


def retry_sequence(previous):
    if previous is None:
        return 1
    if previous["event"] in {"predispatch_pending", "spawn_failed"} and previous["try"] == 1:
        return previous["try"] + 1
    return None


def phase_path(folder, arm, sequence, phase):
    return folder / f"{arm}.{sequence}.{phase}.json"


def run_arm(block, arm, folder, launch, ledger, latest, manifest_id, restore=None, align=None, recover=None,
            attempt_guard=None):
    receipt = folder / f"{arm}.json"
    checkpoint = folder / f"{arm}.scored.json"
    key = (folder.name, arm)
    previous = latest.get(key)

    def record(event, started_at, sequence, cause=None, usage_complete=None, **fields):
        if event != "started" and "upstream_versions" in latest[key]:
            fields["upstream_versions"] = latest[key]["upstream_versions"]
        row = {"manifest_id": manifest_id, **{k: block[k] for k in ("slot", "wave", "pack", "cell", "task")},
               "attempt": folder.name, "arm": arm, "try": sequence, "event": event,
               "launch_kind": "retry" if sequence > 1 else "original",
               "started_at": started_at, "recorded_at": now(), "exit_cause": cause,
               "usage_complete": usage_complete, **fields}
        with ledger.open("a") as stream:
            stream.write(json.dumps(row) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        if not latest:
            sync_dir(ledger.parent)
        latest[key] = row

    def finish(row, started_at, sequence):
        exit_code = row.get("exit")
        cause = ("teardown_error" if row.get("teardown_error") else
                 "mock" if row.get("mock") else
                 ("exited" if exit_code >= 0 else "signal") if isinstance(exit_code, int) else exit_code)
        record("finished", started_at, sequence, cause, row.get("usage_complete"),
               finished_at=row["finished_at"], exit_code=exit_code,
               receipt_sha256=digest(receipt), usage_sha256=usage_digest(folder, row),
               client_count=row.get("client_count"), client_count_basis=row.get("client_count_basis"))

    def persist(row, started_at, sequence):
        row = row | {k: block[k] for k in ("slot", "task", "cell", "pack", "wave")} | {
            "arm": arm, "attempt": folder.name, "launch_utc": started_at, "finished_at": now(),
        }
        write(receipt, row)
        finish(row, started_at, sequence)
        return row

    def restore_scaffold(sequence):
        intent = phase_path(folder, arm, sequence, "scaffold")
        try:
            if not intent.exists() or recover(Path(json.loads(intent.read_text())["path"])):
                return
        except Exception as exc:
            raise PredispatchPending("scaffold restoration pending", restored=False) from exc
        raise PredispatchPending("scaffold restoration pending", restored=False)

    def dispatch(sequence, ready_s, versions):
        started_at = now()
        startup = {} if ready_s is None else {"gateway_start_to_ready_s": ready_s}
        if versions is not None:
            startup["upstream_versions"] = versions
        record("started", started_at, sequence, **startup)
        try:
            if recover is None:
                row = launch(block, arm, folder)
            else:
                def mark(phase, value):
                    append_entry(phase_path(folder, arm, sequence, phase), value | {"at": now()})
                row = launch(block, arm, folder, mark)
        except SpawnFailed as exc:
            record("spawn_failed", started_at, sequence, str(exc), False, finished_at=now(), dispatched=False)
            restore_scaffold(sequence)
            raise
        except Exception as exc:
            if isinstance(exc, PredispatchPending) or (recover is not None and not phase_path(folder, arm, sequence, "dispatch").exists()):
                reason = str(exc) if isinstance(exc, PredispatchPending) else type(exc).__name__
                record("predispatch_pending", started_at, sequence, reason, finished_at=now(), dispatched=False)
                restore_scaffold(sequence)
                raise PredispatchPending(reason) from exc
            record("launch_error", started_at, sequence, type(exc).__name__, finished_at=now())
            raise
        row = persist(row, started_at, sequence)
        if row.get("teardown_error"):
            raise RuntimeError(f"cleanup failed for slot {block['slot']}, arm {arm}")
        if "provider_quota" in row.get("throttles", []):
            raise RuntimeError(f"provider quota interrupted slot {block['slot']}, arm {arm}; resume after reset")
        return row


    if not receipt.exists() and checkpoint.exists() and previous and previous["event"] == "started":
        scored = json.loads(checkpoint.read_text())
        persist(scored | {"score_before_cleanup": scored["pass"], "pass": False,
                         "teardown_error": "interrupted after scoring"},
                previous["started_at"], previous["try"])
        previous = latest[key]

    if receipt.exists():
        row = json.loads(receipt.read_text())
        if not previous:
            raise RuntimeError(f"receipt has no ledger start for {folder.name}/{arm}")
        if previous["event"] == "started":
            finish(row, previous["started_at"], previous["try"])
        elif previous["event"] != "finished":
            raise RuntimeError(f"receipt conflicts with launch ledger for {folder.name}/{arm}")
        elif previous.get("receipt_sha256") != digest(receipt) or previous.get("usage_sha256") != usage_digest(folder, row):
            raise RuntimeError(f"receipt or usage differs from ledger for {folder.name}/{arm}")
        if row.get("teardown_error") and not restoration_matches(folder, arm, receipt):
            if restore is None or not restore(block, row):
                raise RuntimeError(f"cleanup failed for slot {block['slot']}, arm {arm}")
            write(folder / f"{arm}.restored.json", {"receipt_sha256": digest(receipt), "verified_at": now()})
        return row
    if previous:
        dispatched = phase_path(folder, arm, previous["try"], "dispatch")
        if previous["event"] == "started":
            if recover is not None and not dispatched.exists():
                record("predispatch_pending", previous["started_at"], previous["try"],
                       "interrupted before dispatch", dispatched=False, finished_at=now())
                previous = latest[key]
            else:
                record("interrupted", previous["started_at"], previous["try"], "missing_terminal_receipt")
        if previous["event"] != "finished" and recover is not None:
            restore_scaffold(previous["try"])
    if (folder / f"{arm}.started").exists():
        raise RuntimeError(f"legacy start marker requires reconciliation for {folder.name}/{arm}")
    sequence = retry_sequence(previous)
    if sequence is None:
        return None
    versions = align() if align else None
    with attempt_guard(block, arm, sequence) if attempt_guard else nullcontext() as ready_s:
        return dispatch(sequence, ready_s, versions)


@contextmanager
def lock(path):
    with path.open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


@contextmanager
def gateway_attempt(block, arm, pins):
    if arm != "codemode":
        yield
        return
    from setup_check import hint_free_surface
    from stage2_candidate import fresh

    route = "thirdparty-codemode" if block["pack"] in ("github", "stripe") else "own-codemode"
    with ExitStack() as stack:
        try:
            _, ready_s = stack.enter_context(fresh(route, pins, hint_free_surface))
        except Exception as exc:
            raise BlockPreflightPending(f"candidate startup or pin verification failed: {type(exc).__name__}") from exc
        yield ready_s


def valid_upstream_versions(versions):
    return (isinstance(versions, dict) and set(versions) == set(UPSTREAM_ROUTES)
            and all(isinstance(value, str) and value.strip() for value in versions.values()))


def load_ledger(data, manifest, manifest_id, directory, amendment=None):
    assignments = {(str(block["slot"]), arm): block for block in manifest["blocks"] for arm in block["arms"]}
    latest = {}
    for line in data.splitlines(keepends=True):
        if not line.endswith(b"\n"):
            raise ValueError("partial launch ledger")
        entry = json.loads(line)
        key = entry["attempt"], entry["arm"]
        block = assignments.get(key)
        if (block is None or entry["manifest_id"] != manifest_id or
                any(entry[field] != block[field] for field in ("slot", "task", "cell", "pack", "wave"))):
            raise ValueError(f"unexpected ledger assignment for {key}")
        prior = latest.get(key)
        event = entry["event"]
        if event == "started":
            if entry["try"] != retry_sequence(prior) or entry["try"] is None:
                raise ValueError(f"invalid launch retry for {key}")
        elif (event not in {"finished", "predispatch_pending", "spawn_failed", "interrupted", "launch_error"}
              or prior is None or prior["event"] != "started" or prior["try"] != entry["try"]):
            raise ValueError(f"invalid terminal transition for {key}")
        if amendment and block["slot"] >= amendment["first_slot"]:
            versions = entry.get("upstream_versions")
            if (not valid_upstream_versions(versions)
                    or (event != "started" and versions != prior.get("upstream_versions"))):
                raise ValueError(f"invalid upstream version record for {key}")
        if event in {"predispatch_pending", "spawn_failed"} and (
                entry.get("dispatched") is not False or
                (event == "predispatch_pending" and
                 phase_path(directory / entry["attempt"], entry["arm"], entry["try"], "dispatch").exists())):
            raise ValueError(f"pre-dispatch state conflicts with the dispatch journal for {key}")
        latest[key] = entry
    return latest


def manifest_digest(manifest):
    return hashlib.sha256(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def window_fact(window, path, reviewed_digest):
    return {"piece": "fi-codemode-mcp", "fact": json.dumps(
        window | {"window_sha256": digest(path), "reviewed_digest": reviewed_digest}, sort_keys=True)}


def window_end(window, block, manifest_id, data):
    end = window["ledger_bytes"]
    if (window["manifest_id"] != manifest_id or window["slot"] != block["slot"] or
            window["wave"] != block["wave"] or not 0 < end <= len(data) or
            hashlib.sha256(data[:end]).hexdigest() != window["ledger_sha256"]):
        raise ValueError(f"invalid ledger window for slot {block['slot']}")
    return end


def block_review_digest(frozen, block, amendment):
    if amendment and block["slot"] >= amendment["first_slot"]:
        return amendment["reviewed_digest"]
    return frozen.get("reviewed_digest")


def close_block(directory, block, manifest_id, ledger, latest, frozen, mock, add_fact, amendment=None):
    attempt = str(block["slot"])
    folder = directory / attempt
    path = folder / "window.json"
    data = ledger.read_bytes()
    reviewed_digest = block_review_digest(frozen, block, amendment)
    if not path.exists():
        entries = [latest[attempt, arm] for arm in block["arms"]]
        append_entry(path, {
            "manifest_id": manifest_id, "slot": block["slot"], "wave": block["wave"],
            "start": next(entry["started_at"] for line in data.splitlines()
                          if (entry := json.loads(line))["attempt"] == attempt), "end": max(entry["recorded_at"] for entry in entries),
            "sealed_at": now(), "ledger_bytes": len(data), "ledger_sha256": hashlib.sha256(data).hexdigest(),
        } | ({"reviewed_digest": reviewed_digest} if amendment and block["slot"] >= amendment["first_slot"] else {}))
    window = json.loads(path.read_text())
    window_end(window, block, manifest_id, data)
    if not mock:
        queue = directory / "foundry-queue"
        queue.mkdir(exist_ok=True)
        sync_dir(directory)
        pending = queue / f"{attempt}.json"
        fact = window_fact(window, path, reviewed_digest)
        if not pending.exists():
            append_entry(pending, fact)
        if json.loads(pending.read_text()) != fact:
            raise ValueError("block window differs from the Foundry queue")
        if not (queue / f"{attempt}.posted.json").exists():
            if add_fact is not None:
                from stage2_post_blocks import post

                post(directory, attempt, add_fact)
                return True
            return False
        from stage2_post_blocks import validate_posted

        validate_posted(queue, attempt, fact)
    return True


def schedule(manifest, directory, launch, frozen, *, mock=False, preflight=None, restore=None, recover=None,
             add_fact=None, attempt_guard=None, amendment=None):
    blocks = manifest["blocks"]
    if [b["slot"] for b in blocks] != list(range(1, len(blocks) + 1)):
        raise ValueError("slots must be contiguous and ordered")
    if [b["wave"] for b in blocks] != sorted(b["wave"] for b in blocks):
        raise ValueError("waves must be ordered")
    directory.mkdir(parents=True, exist_ok=True)
    with lock(directory / "schedule.lock"):
        if any(directory.glob("*.skip.json")):
            raise ValueError("signed skip artifacts are unsupported")
        manifest_id = manifest_digest(manifest)
        ledger = directory / "launch-ledger.jsonl"
        latest = load_ledger(ledger.read_bytes(), manifest, manifest_id, directory, amendment) if ledger.exists() else {}
        binding = directory / "binding.json"
        expected = {"manifest": manifest, "frozen": frozen, "mock": mock}
        if binding.exists() and json.loads(binding.read_text()) != expected:
            raise ValueError("resume requires the original manifest, exclusions and launcher mode")
        if not binding.exists():
            if amendment:
                raise ValueError("upstream amendment requires the existing schedule binding")
            if attempt_guard and any(path.name != "schedule.lock" for path in directory.iterdir()):
                raise ValueError("amended measurement requires a new output directory")
            write(binding, expected)
        for block in blocks:
            aligned = False

            def align():
                nonlocal aligned
                if not amendment and (preflight is None or aligned):
                    return
                try:
                    versions = preflight(block)
                    if amendment and not valid_upstream_versions(versions):
                        raise ValueError("preflight did not observe both upstream versions")
                except Exception as exc:
                    raise BlockPreflightPending(f"block preflight failed: {type(exc).__name__}") from exc
                aligned = True
                return versions

            if block["binding"] == "PENDING-OWNER" and not mock:
                raise RuntimeError("schedule pauses at the first pending owner assignment")
            attempt = str(block["slot"])
            folder = directory / attempt
            if not folder.exists():
                folder.mkdir()
                sync_dir(directory)
            if not (folder / "window.json").exists():
                if amendment and block["slot"] < amendment["first_slot"]:
                    raise ValueError("upstream amendment requires previously sealed slots")
                for arm in block["arms"]:
                    try:
                        run_arm(block, arm, folder, launch, ledger, latest, manifest_id, restore, align, recover,
                                attempt_guard)
                    except BlockPreflightPending as exc:
                        return {"pending": attempt, "reason": str(exc)}
                    except (PredispatchPending, SpawnFailed) as exc:
                        entry = latest[attempt, arm]
                        if (isinstance(exc, PredispatchPending) and not exc.restored) or retry_sequence(entry):
                            return {"pending": attempt, "reason": str(exc)}
            if not close_block(directory, block, manifest_id, ledger, latest, frozen, mock, add_fact, amendment):
                return {"pending": attempt, "reason": "post block fact to Research Foundry"}


def restoration_matches(folder, arm, receipt):
    path = folder / f"{arm}.restored.json"
    return path.is_file() and json.loads(path.read_text())["receipt_sha256"] == digest(receipt)


def selected_receipts(directory, *, expected_binding=None, missing=None, exclusions=None, amendment=None, attempt_versions=None):
    from stage2_exclusions import fixture_exclusion, ledger_exclusion

    binding = json.loads((directory / "binding.json").read_text())
    if expected_binding is not None and binding != expected_binding:
        raise ValueError("analysis requires a matching live schedule binding")
    manifest = binding["manifest"]
    if any(directory.glob("*.skip.json")):
        raise ValueError("signed skip artifacts are unsupported")
    manifest_id = manifest_digest(manifest)
    data = (directory / "launch-ledger.jsonl").read_bytes()
    latest = load_ledger(data, manifest, manifest_id, directory, amendment)
    offset = 0
    for block in manifest["blocks"]:
        attempt = str(block["slot"])
        folder = directory / attempt
        window = json.loads((folder / "window.json").read_text())
        end = window_end(window, block, manifest_id, data)
        if offset >= end:
            raise ValueError(f"invalid ledger window for {attempt}")
        entries = [json.loads(line) for line in data[offset:end].splitlines()]
        if any(entry["attempt"] != attempt for entry in entries):
            raise ValueError(f"ledger window includes another slot: {attempt}")
        offset = end
        if not binding["mock"]:
            from stage2_post_blocks import validate_posted

            validate_posted(directory / "foundry-queue", attempt,
                            window_fact(window, folder / "window.json", block_review_digest(binding["frozen"], block, amendment)))
        rows = []
        reasons = {}
        excluded = []
        for arm in block["arms"]:
            entry = latest.pop((attempt, arm))
            if attempt_versions is not None:
                attempt_versions[block["slot"], arm] = entry.get("upstream_versions")
            if entry["event"] != "finished":
                if entry["event"] == "started" or retry_sequence(entry) is not None:
                    raise ValueError(f"unresolved retry for {attempt}/{arm}")
                reasons[arm] = entry["exit_cause"]
                if predicate := ledger_exclusion(entry, binding["frozen"]):
                    excluded.append({"slot": block["slot"], "arm": arm, "predicate": predicate,
                                     "recorded_at": entry["recorded_at"]})
                continue
            path = folder / f"{arm}.json"
            row = json.loads(path.read_text())
            fields = {field: block[field] for field in ("slot", "task", "cell", "pack", "wave")}
            fields |= {"attempt": attempt, "arm": arm}
            if ((row.get("teardown_error") and not restoration_matches(folder, arm, path))
                    or any(value != row.get(field) for field, value in fields.items())
                    or entry["receipt_sha256"] != digest(path)
                    or entry["usage_sha256"] != usage_digest(folder, row)):
                raise ValueError(f"unreconciled receipt for {attempt}/{arm}")
            rows.append((row, folder / row["usage_receipt"]))
        if rows and rows[0][0]["arm"] == block["arms"][0]:
            first = rows[0][0]
            if predicate := fixture_exclusion(block, first, binding["frozen"]):
                excluded.append({"slot": block["slot"], "recorded_at": first["launch_utc"]} | predicate)
                reasons.setdefault(first["arm"], predicate["predicate"])
        if reasons:
            if missing is not None:
                missing.append({key: block[key] for key in ("slot", "task", "cell", "pack", "wave")} |
                               {"reasons_by_arm": reasons})
            if exclusions is not None:
                exclusions.extend(excluded)
        else:
            yield from rows
    if latest or offset != len(data):
        raise ValueError("launch ledger contains unsealed entries")


def study_env(pack, arm):
    import run

    if pack in ("github", "stripe"):
        mount = "thirdparty"
        child_env = dict(os.environ, CODEX_HOME=str(run.codex_home()))
        child_env.pop("STUDY_FOUNDRY_MCP_TOKEN", None)
        child_env.pop("SSH_AUTH_SOCK", None)
        child_env.pop("CODE_MODE_ADMIN_TOKEN", None)
    else:
        allowed_env = {"CODEX_HOME", "HOME", "PATH", "LANG", "SSL_CERT_FILE", "SSL_CERT_DIR",
                       "CLAUDE_CONFIG_DIR"}
        mount = "standard"
        child_env = run.env()
        if arm == "codemode":
            allowed_env.add("CODEMODE_EVAL_TOKEN")
        else:
            allowed_env.update(("EVAL_ARTIFACTS_TOKEN", "EVAL_MONEYBAG_TOKEN", "EVAL_NUDGE_TOKEN"))
        child_env = {key: value for key, value in child_env.items() if key in allowed_env}
    from mcp import gateway_override
    if arm == "codemode" and (gateway := gateway_override.get()):
        variable = "CODE_MODE_GATEWAY_TOKEN" if mount == "thirdparty" else "CODEMODE_EVAL_TOKEN"
        child_env[variable] = gateway[1]
    return mount, child_env


def launch_study(block, arm, folder, configurations=None, mark=None):
    import heavy
    from mcp import gateway_override
    import run
    import tasks_heldout
    import tasks_thirdparty

    pack = block["pack"]
    client = block["cell"].split("-", 1)[0]
    raw_catalog = None
    if arm == "raw":
        catalog = Path(__file__).with_name("raw-selected-model.json")
        raw_catalog = Path(os.environ.get("STUDY_CODEX_DIRECT_CATALOG", catalog)).read_bytes()
        if hashlib.sha256(raw_catalog).hexdigest() != "ec8fcb44a18b92712933ad885a8825d8d366f30b955cea26c026500fb156164c":
            raise ValueError("Codex direct catalogue differs from frozen override")
    mount, child_env = study_env(pack, arm)
    if mount == "thirdparty":
        tasks = tasks_thirdparty.TASKS
    elif pack == "heldout":
        tasks = tasks_heldout.TASKS
    else:
        heavy.select_fixture(int(pack.rsplit("-", 1)[1]))
        tasks = heavy.tasks()
    task = next(task for task in tasks if task["id"] == block["task"])
    if pack == "heldout":
        task = task | {"preserve": lambda: tasks_heldout.preservation_snapshot({"seed": run.SEED})}
    def launch_check(actual):
        if configurations is None:
            return
        expected = configurations[f"{mount}/{block['cell']}/{arm}"]
        if arm == "codemode" and (gateway := gateway_override.get()):
            expected = expected | {"argv": [
                part.replace('mcp_servers.codemode.url="https://codemode.microapps.space/mcp"',
                             f'mcp_servers.codemode.url="{gateway[0]}"')
                for part in expected["argv"]
            ]}
        if actual != expected:
            raise ValueError("effective client arguments or environment differ from reviewed launch configuration")

    return run.one(task, arm, block["wave"] - 1, MODELS[block["cell"]], child_env,
                   folder, client=client, raw_catalog=raw_catalog, pack=mount, study=True, launch_check=launch_check,
                   score_checkpoint=lambda row: write(folder / f"{arm}.scored.json", row),
                   scaffold_intent=(lambda intent: mark("scaffold", {"path": str(intent.resolve())})) if mark else None,
                   before_spawn=(lambda: mark("dispatch", {})) if mark else None)


def main():
    parser = argparse.ArgumentParser()
    for arg in ("manifest", "directory", "exclusions"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--mock", action="store_true")
    parser.add_argument("--reviewed-digest", help="SHA-256 of the independently reviewed SHA256SUMS")
    args = parser.parse_args()
    if args.mock:
        manifest = json.loads(args.manifest.read_text())
        frozen = json.loads(args.exclusions.read_text())
    else:
        from stage2_binding import amended_inputs, inputs, reviewed_fixture_receipt, verify_clients
        bundle = args.manifest.resolve().parent
        if (not args.reviewed_digest or args.manifest.resolve() != bundle / "run-manifest.json"
                or args.exclusions.resolve() != bundle / "evals/stage2_exclusion_inputs.json"):
            parser.error("live launch requires the reviewed bundle inputs and index digest")
        manifest, frozen, pins, indexed = inputs(bundle, args.reviewed_digest)
        amended_inputs(args.directory, pins, indexed)
        receipt = reviewed_fixture_receipt(bundle, indexed, os.environ.get("STUDY_FIXTURE_MANIFEST"))
        amendment = pins.get("upstream_amendment")
        if amendment:
            amendment = amendment | {"reviewed_digest": args.reviewed_digest}
        frozen = frozen | {"reviewed_digest": amendment["previous_digest"] if amendment else args.reviewed_digest}

    if args.mock:
        schedule(manifest, args.directory, lambda *_: {"mock": True}, frozen, mock=True)
    else:
        from stage2_scratch import JOURNAL
        from thirdparty import bind_fixture_receipt, fixture_expectations

        if any(b["binding"] == "PENDING-OWNER" for b in manifest["blocks"]):
            parser.error("the frozen manifest still has owner-dependent assignments")
        JOURNAL.mkdir(mode=0o700, parents=True, exist_ok=True)
        with lock(JOURNAL / "thirdparty-fixtures.lock"), bind_fixture_receipt(receipt):
            bound = fixture_expectations().get("fixture_evidence")
            if not bound or set(bound) != {"github", "stripe"} or bound != frozen.get("thirdparty_fixtures"):
                parser.error("the live third-party fixture identities must match the frozen exclusions")
            if not frozen["study_actors"]:
                parser.error("bind the verified study actors before launch")
            from stage2_heldout_audit import verify_live
            from stage2_launch_configs import capture_configs
            from stage2_scratch import restore_scaffold
            from tasks_heldout import preservation_digest, preservation_snapshot
            from tasks_thirdparty import snapshot
            import run

            first_check = True

            def preflight(_):
                nonlocal first_check
                if first_check:
                    verify_clients(pins)
                    from setup_check import check_setup

                    setup_args = argparse.Namespace(pack="all", record_actors=None, record_surfaces=None,
                                                    verify_surfaces=True)
                    if check_setup(setup_args, pins):
                        raise ValueError("live setup did not match reviewed inputs")
                    if capture_configs() != pins["launch_configurations"]:
                        raise ValueError("effective launch configurations differ from reviewed pins")
                    first_check = False
                verify_live(frozen["fixture_hashes"]["heldout"])
                if amendment:
                    from setup_check import surface_signatures, verified_upstream_versions

                    return verified_upstream_versions(surface_signatures(skip_gateways=True), pins,
                                                      allow_version_drift=True)

            def restore(block, row):
                baseline = row.get("restoration_baseline")
                if not baseline:
                    return False
                if block["pack"] in ("github", "stripe"):
                    from tasks_thirdparty import restoration_verified, snapshot
                    return restoration_verified(snapshot(), block["task"], row["run"], baseline)
                return (block["pack"] == "heldout"
                        and preservation_digest(preservation_snapshot({"seed": run.SEED})) == baseline)

            from stage2_post_blocks import add_foundry_fact

            bearer = os.environ.get("STUDY_FOUNDRY_MCP_TOKEN")

            def add_fact(fact):
                return add_foundry_fact(fact, bearer)

            result = schedule(
                manifest, args.directory,
                lambda block, arm, folder, mark: launch_study(block, arm, folder, pins["launch_configurations"], mark),
                frozen, preflight=preflight, restore=restore, amendment=amendment,
                recover=lambda intent: restore_scaffold(intent, snapshot), add_fact=add_fact if bearer else None,
                attempt_guard=lambda block, arm, sequence: gateway_attempt(block, arm, pins["candidate_gateway"]))
            if result:
                print(json.dumps(result))


if __name__ == "__main__":
    import signal

    def interrupted(_signum, _frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupted)
    main()
