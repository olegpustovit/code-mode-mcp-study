from contextlib import contextmanager
import json
from pathlib import Path

import pytest

from live_usage import SpawnFailed
from mcp import gateway_override, token, url
import stage2_candidate
from stage2_binding import amended_inputs
from stage2_runner import gateway_attempt, schedule, study_env
from stage2_waves import manifest
from thirdparty import servers_for


def run_gateway(directory, launch):
    block = manifest()["blocks"][0] | {"pack": "github", "arms": ["codemode"]}
    return schedule({"blocks": [block]}, directory, launch, {}, mock=True,
                    attempt_guard=lambda assigned, arm, _: gateway_attempt(assigned, arm, {}))


def test_retry_gets_a_new_gateway_and_records_ready_time(tmp_path, monkeypatch):
    events = []

    @contextmanager
    def fresh(route, pin, verify):
        assert route == "thirdparty-codemode"
        events.append("ready")
        try:
            yield {}, 1.25
        finally:
            events.append("stop")

    monkeypatch.setattr(stage2_candidate, "fresh", fresh)

    def launch(*_):
        events.append("dispatch")
        if events.count("dispatch") == 1:
            raise SpawnFailed("no dispatch")
        return {"mock": True}

    assert run_gateway(tmp_path, launch)["pending"] == "1"
    assert run_gateway(tmp_path, launch) is None
    assert events == ["ready", "dispatch", "stop"] * 2
    rows = [json.loads(row) for row in (tmp_path / "launch-ledger.jsonl").read_text().splitlines()]
    assert [row["gateway_start_to_ready_s"] for row in rows if row["event"] == "started"] == [1.25, 1.25]


def test_candidate_preflight_failure_precedes_dispatch(tmp_path, monkeypatch):
    @contextmanager
    def fresh(*_):
        raise ValueError("candidate drift")
        yield

    monkeypatch.setattr(stage2_candidate, "fresh", fresh)
    assert run_gateway(tmp_path, lambda *_: pytest.fail("dispatched despite drift"))["pending"] == "1"
    assert not (tmp_path / "launch-ledger.jsonl").exists()


def test_candidate_route_is_used_only_in_gateway_arm(monkeypatch, tmp_path):
    monkeypatch.setattr("run.codex_home", lambda: tmp_path)
    endpoint = "http://127.0.0.1:9876/mcp"
    state = gateway_override.set((endpoint, "scoped-token"))
    try:
        assert url("codemode") == endpoint
        assert token("codemode") == "scoped-token"
        assert servers_for("codemode") == {"codemode": (endpoint, "CODE_MODE_GATEWAY_TOKEN")}
        assert set(servers_for("direct")) == {"github", "stripe"}
        assert study_env("github", "codemode")[1]["CODE_MODE_GATEWAY_TOKEN"] == "scoped-token"
    finally:
        gateway_override.reset(state)
    assert url("codemode") != endpoint


def test_confirmatory_inputs_reject_pilot_directory_and_unpinned_surface(tmp_path):
    pins = {"candidate_gateway": {"surfaces": {"own-codemode": {}, "thirdparty-codemode": {}}}}
    indexed = {Path(name): "dummy" for name in ("prereg.md", "evals/setup_check.py")}
    with pytest.raises(ValueError, match="output directory"):
        amended_inputs(tmp_path / "stage2-measured", pins, indexed)
    directory = tmp_path / "stage2-measured-hints"
    with pytest.raises(ValueError, match="candidate gateway pins"):
        amended_inputs(directory, {}, indexed)
    with pytest.raises(ValueError, match="missing amended bundle input: receipts/thirdparty-fixtures.json"):
        amended_inputs(directory, pins, indexed)
    indexed[Path("receipts/thirdparty-fixtures.json")] = "dummy"
    amended_inputs(directory, pins, indexed)


@pytest.fixture
def reviewed_launch(tmp_path, monkeypatch):
    import stage2_binding
    from thirdparty import fingerprint

    receipt_path = Path("receipts/thirdparty-fixtures.json")
    path = tmp_path / receipt_path
    path.parent.mkdir()
    evidence = {"github": {}, "stripe": {}}
    receipt = {"fixture_evidence": evidence, "sha256": "read-hash",
               "write_baseline_sha256": fingerprint({"issues": []})}
    path.write_text(json.dumps(receipt))
    indexed = {name: stage2_binding.digest(path) for name in (
        receipt_path, Path("prereg.md"), Path("evals/setup_check.py"))}
    pins = {"candidate_gateway": {"surfaces": {"own-codemode": {}, "thirdparty-codemode": {}}},
            "launch_configurations": {}}
    frozen = {"thirdparty_fixtures": evidence, "study_actors": ["actor"],
              "fixture_hashes": {"heldout": "heldout-hash"}}
    monkeypatch.setattr(stage2_binding, "inputs", lambda *_: ({"blocks": []}, frozen, pins, indexed))
    monkeypatch.setattr(stage2_binding, "verify_clients", lambda _: None)
    monkeypatch.setattr("stage2_scratch.JOURNAL", tmp_path / "journal")
    monkeypatch.setattr("stage2_heldout_audit.verify_live", lambda _: None)
    monkeypatch.setattr("stage2_launch_configs.capture_configs", lambda: {})
    monkeypatch.setattr("sys.argv", ["stage2_runner", str(tmp_path / "run-manifest.json"),
                       str(tmp_path / "stage2-measured-hints"),
                       str(tmp_path / "evals/stage2_exclusion_inputs.json"),
                       "--reviewed-digest", "reviewed"])
    monkeypatch.delenv("STUDY_FIXTURE_MANIFEST", raising=False)
    return path, receipt


@pytest.mark.parametrize("field", ["sha256", "write_baseline_sha256", "unrelated_field"])
def test_external_receipt_change_rejected_before_scheduling(reviewed_launch, field, monkeypatch):
    import stage2_runner

    path, receipt = reviewed_launch
    external = path.with_name("external.json")
    external.write_text(json.dumps(receipt | {field: "altered"}))
    monkeypatch.setenv("STUDY_FIXTURE_MANIFEST", str(external))
    monkeypatch.setattr(stage2_runner, "schedule", lambda *_a, **_kw: pytest.fail("scheduled with altered receipt"))
    with pytest.raises(ValueError, match="external third-party fixture receipt differs"):
        stage2_runner.main()


def test_changed_indexed_expectation_rejected_before_scheduling(reviewed_launch, monkeypatch):
    import stage2_runner

    path, receipt = reviewed_launch
    path.write_text(json.dumps(receipt | {"sha256": "altered"}))
    monkeypatch.setattr(stage2_runner, "schedule", lambda *_a, **_kw: pytest.fail("scheduled with altered receipt"))
    with pytest.raises(ValueError, match="fixture receipt differs from reviewed index"):
        stage2_runner.main()


@pytest.mark.parametrize("use_external", [False, True])
def test_preflight_and_oracle_keep_the_same_receipt(reviewed_launch, use_external, monkeypatch):
    import setup_check
    import stage2_runner
    import tasks_thirdparty

    path, receipt = reviewed_launch
    external = path.with_name("external.json")
    external.write_bytes(path.read_bytes())
    if use_external:
        monkeypatch.setenv("STUDY_FIXTURE_MANIFEST", str(external))
    monkeypatch.setattr("thirdparty.MANIFEST", external)
    state = {"write": {"issues": []}}
    monkeypatch.setattr(tasks_thirdparty, "snapshot", lambda: state)
    monkeypatch.setattr(tasks_thirdparty, "fixture_receipt", lambda _: {"sha256": receipt["sha256"]})

    def setup(*_):
        assert setup_check.fixture_expectations() == receipt
        return 0

    def schedule(*_args, preflight, **_kwargs):
        preflight(None)
        for source in (path, external):
            source.write_text(json.dumps(receipt | {"sha256": "different after preflight"}))
        assert tasks_thirdparty.verified_snapshot() == state
        assert setup_check.fixture_expectations() == receipt

    monkeypatch.setattr(setup_check, "check_setup", setup)
    monkeypatch.setattr(stage2_runner, "schedule", schedule)
    stage2_runner.main()
