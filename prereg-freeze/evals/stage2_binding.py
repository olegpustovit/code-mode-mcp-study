"""Verify reviewed bundle bytes before using a study input."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
from urllib.request import Request, urlopen


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify_bundle(bundle, reviewed_digest):
    index = bundle / "SHA256SUMS"
    if digest(index) != reviewed_digest:
        raise ValueError("bundle index differs from independently reviewed digest")
    indexed = {}
    for line in index.read_text().splitlines():
        expected, name = line.split("  ", 1)
        path = Path(name)
        if path.is_absolute() or ".." in path.parts or path in indexed:
            raise ValueError("invalid bundle index path")
        if digest(bundle / path) != expected:
            raise ValueError(f"reviewed bundle mismatch: {path}")
        indexed[path] = expected
    for name in ("run-manifest.json", "pins.json", "evals/stage2_exclusion_inputs.json",
                 "evals/stage2_analysis.py", "evals/stage2_runner.py", "evals/stage2_binding.py",
                 "evals/stage2_scratch.py", "evals/stage2_scratch_baseline.json",
                 "evals/stage2_exclusions.py", "evals/stage2_post_blocks.py"):
        if Path(name) not in indexed:
            raise ValueError(f"missing reviewed input: {name}")
    root = Path(__file__).resolve().parent.parent
    for path, expected in indexed.items():
        if path.parts[0] == "evals" and digest(root / path) != expected:
            raise ValueError(f"running harness differs from reviewed bundle: {path}")
    return indexed


def verify_clients(pins):
    for client, expected in pins["clients"].items():
        binary = shutil.which(client)
        if not binary or digest(Path(binary)) != expected["launcher_sha256"]:
            raise ValueError(f"{client} launcher hash mismatch")
        result = subprocess.run([binary, "--version"], capture_output=True, text=True,
                                check=True, timeout=10)
        if result.stdout.strip() != expected["version"]:
            raise ValueError(f"{client} launcher version mismatch")


def inputs(bundle, reviewed_digest):
    verify_bundle(bundle, reviewed_digest)
    return tuple(json.loads((bundle / name).read_text()) for name in (
        "run-manifest.json", "evals/stage2_exclusion_inputs.json", "pins.json"))


def verify_gateway(pins):
    from mcp import CODEMODE
    expected = pins["gateway"]
    if CODEMODE != "https://codemode.microapps.space":
        raise ValueError("unexpected own-app gateway route")
    request = Request(CODEMODE + "/healthz", headers={"User-Agent": "codemode-stage2-preflight"})
    with urlopen(request, timeout=15) as response:
        health = json.load(response)
    if (health.get("build") != expected["build"] or health.get("schemaVersion") != expected["schema"]
            or health.get("identityAccessEnforced") is not expected["identity_access_enforced"]
            or health.get("status") != "ok"):
        raise ValueError("gateway runtime attestation differs from reviewed pin")


def verify_evidence(envelope, manifest_id, attempt, block, frozen):
    """Validate the independently signed, arm-blind evidence for one attempt."""
    from stage2_exclusions import utc

    binding = {key: block[key] for key in ("slot", "start", "end", "service", "endpoint")}
    payload = verify_review(envelope, binding | {
        "kind": "evidence-complete", "manifest_id": manifest_id, "attempt": attempt,
    }, frozen)
    completed = utc(payload["completed_at"])
    if not utc(block["start"]) <= utc(block["end"]) <= completed:
        raise ValueError("review completion precedes interval close")
    sources = frozen["evidence_sources"]
    records = payload["sources"]
    if not isinstance(records, dict) or not isinstance(payload["events"], list):
        raise ValueError("invalid review sources or events")
    for event in payload["events"]:
        source = sources[event["kind"]]
        if isinstance(source, dict):
            source = source[event["service"]]
        record = records[event["source_id"]]
        if record["source"] != source or utc(record["observed_at"]) > completed:
            raise ValueError("evidence source or observation time differs from frozen policy")
        if utc(event["timestamp"]) > completed:
            raise ValueError("event timestamp follows review completion")
    for record in records.values():
        if (not isinstance(record["content"], str) or record["source"] not in {
                value for source in sources.values() for value in
                (source.values() if isinstance(source, dict) else (source,))} or
                utc(record["observed_at"]) > completed):
            raise ValueError("invalid evidence source record")
    return payload["events"]


def verify_review(envelope, expected, frozen):
    if frozen.get("exclusion_policy") == "machine-ledger":
        raise ValueError("signed review is disabled for this freeze")

    import base64
    from tempfile import TemporaryDirectory

    payload = envelope["payload"]
    if any(payload.get(key) != value for key, value in expected.items()):
        raise ValueError("signed review does not bind to the requested scope")
    key = frozen.get("exclusion_reviewer_public_key")
    if not key:
        raise ValueError("no reviewed independent evidence key is installed")
    if sha256(key.encode()).hexdigest() != frozen.get("exclusion_reviewer_fingerprint"):
        raise ValueError("reviewer key fingerprint differs from the pin")
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    with TemporaryDirectory() as temporary:
        folder = Path(temporary)
        (folder / "key").write_text(key)
        (folder / "payload").write_bytes(encoded)
        (folder / "signature").write_bytes(base64.b64decode(envelope["signature"], validate=True))
        result = subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", str(folder / "key"),
                                 "-rawin", "-in", str(folder / "payload"), "-sigfile", str(folder / "signature")],
                                capture_output=True, timeout=10)
        if result.returncode:
            raise ValueError("invalid exclusion evidence signature")
    return payload


def launch_signature(command, cwd, env):
    argv = [part.replace(str(cwd), "<run-dir>") for part in command[:-1]]
    return {"argv": argv, "environment_keys": sorted(env),
            "claudeai_mcp": env.get("ENABLE_CLAUDEAI_MCP_SERVERS")}


def verify_deployment(pins):
    expected = pins["gateway"]
    result = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "private-host.example.test",
                             "aq", "status", "codemode", "--json"],
                            capture_output=True, text=True, check=True, timeout=15)
    status = json.loads(result.stdout)
    matches = [deploy for deploy in status["deploys"] if deploy["release_number"] == status["release"]
               and deploy["status"] == "succeeded"]
    if (status["state"] != "active" or status["release"] != expected["release"]
            or status["hostname"] != "codemode.microapps.space" or not matches
            or matches[0]["id"] != expected["deployment_id"]):
        raise ValueError("gateway release or deployment ID drift")
