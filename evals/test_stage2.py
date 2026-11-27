from collections import Counter
from decimal import Decimal
from fractions import Fraction

from stage2_analysis import ENDPOINTS, COMPARISONS, CONFIRMATORY, analyze, loss_bound, signed_rank
from stage2_exclusions import predicate, replacements
from stage2_waves import manifest
from thirdparty import pace_write


def test_assignment_and_synthetic_analysis():
    assignment = manifest()
    assert assignment == manifest()
    assert [sum(len(block["arms"]) for block in assignment["blocks"] if block["wave"] == wave)
            for wave in (1, 2, 3)] == [330, 330, 330]
    assert all(block["binding"] == "assigned" for block in assignment["blocks"])
    assert sum(len(block["arms"]) for block in assignment["blocks"] if block["pack"] == "stripe") == 210
    starts = Counter((b["pack"], b["cell"], b["arms"][0]) for b in assignment["blocks"]
                     if b["wave"] == 1 and b["pack"] in CONFIRMATORY and len(b["arms"]) == 2)
    assert set(starts.values()) == {5}
    scale_starts = Counter((b["pack"].rsplit("-", 1)[1], b["cell"], b["arms"][0])
                           for b in assignment["blocks"] if b["wave"] == 1
                           and b["pack"].startswith("scale-") and len(b["arms"]) == 2)
    assert set(scale_starts.values()) == {5}
    bounds = {cell: dict.fromkeys(ENDPOINTS, Decimal(100)) for cell, _ in COMPARISONS}
    receipts = [
        {key: block[key] for key in ("cell", "pack", "task", "wave")} |
        {"arm": arm, "pass": True, "usage_complete": True, "tokens": 1 if arm == "codemode" else 10,
         "cost_usd": "0.000000001" if arm == "codemode" else "0.000000010"}
        for block in assignment["blocks"] if block["pack"] in CONFIRMATORY
        for arm in block["arms"]
    ]
    assert len(receipts) == 570
    # One unavailable Claude repeat must not invalidate either Codex contrast.
    index = next(i for i, row in enumerate(receipts) if row["cell"] == "claude-opus-5.5"
                 and row["pack"] == "github" and row["arm"] == "codemode")
    receipts.pop(index)
    partial = next(row for row in receipts if row["cell"] == "codex-gpt-6.1-sol"
                   and row["arm"] == "codemode")
    partial.update(usage_complete=False, tokens=0, cost_usd="0")
    result = analyze(assignment, receipts, bounds)
    assert abs(-loss_bound(0, [10, 10, 10]) + 0.09503385) < 1e-7
    assert signed_rank([Fraction(1), Fraction(2), Fraction(1, 2)]) == (.75, 2)
    assert signed_rank([Fraction(1)]) == (1., 0)
    claude, *codex = result["all"]
    assert not claude["correctness_gate"] and claude["endpoints"]["tokens"]["holm_p"] == 1
    assert all(item["correctness_gate"] and item["endpoints"]["cost_usd"]["efficiency_win"] for item in codex)
    assert all(item["endpoints"]["tokens"]["imputed_runs"] == 1 for item in codex)
    assert not any(item["correctness_gate"] for item in result["drop_artifact_writes"])


def test_exploratory_build_era_preserves_primary_and_counts_mixed_pairs():
    from stage2_binding import UPSTREAM_ROUTES

    cell, comparator = COMPARISONS[0]
    blocks = [{"slot": wave, "wave": wave, "pack": pack, "task": pack, "cell": assigned_cell,
               "arms": ["codemode", *arms]}
              for assigned_cell, arms in ((cell, [comparator]), (COMPARISONS[1][0], ["host", "raw"]))
              for pack in ("github", "heldout") for wave in (1, 2, 3)]
    for slot, block in enumerate(blocks, 1):
        block["slot"] = slot
    assignment = {"blocks": blocks}
    receipts = [{key: block[key] for key in ("wave", "pack", "task", "cell")} |
                {"arm": arm, "pass": arm == "codemode" or block["wave"] != 2, "usage_complete": True,
                 "tokens": 5, "cost_usd": "0.00001"}
                for block in blocks for arm in block["arms"]]
    bounds = {cell: dict.fromkeys(ENDPOINTS, Decimal(100)) for cell, _ in COMPARISONS}
    old = dict(zip(UPSTREAM_ROUTES, ("old", "stripe")))
    new = dict(zip(UPSTREAM_ROUTES, ("new", "stripe")))
    versions = {(2, "codemode"): new, (2, comparator): new, (3, "codemode"): new, (3, comparator): old}
    report = analyze(assignment, receipts, bounds, upstream={
        "attempt_versions": versions, "first_slot": 2, "legacy_versions": old,
    })
    sensitivity = report.pop("upstream_build_era")
    assert report == analyze(assignment, receipts, bounds)
    first = sensitivity["contrasts"][0]
    assert first["mixed_era_pairs"] == 1
    assert [item["assigned_pairs"] for item in first["within_era"]] == [1, 1]
    fit = first["era_term"]["pass_difference"]
    assert fit["reference"] == old
    assert fit["intercept"] == 0
    assert [term["offset"] for term in fit["terms"]] == [1, 0]


def test_exclusion_predicates_and_replacement_cap():
    start, end = "2026-11-25T00:00:00Z", "2026-11-25T00:10:00Z"
    block = dict(pack="github", cell="codex", service="github", endpoint="issues", start=start, end=end, slot=1)
    frozen = dict(fixture_hashes={}, thirdparty_fixtures={"github": {"fixture_hash": "sha"}},
                  study_actors={"eval"}, gateway_build="build",
                  models={"codex": "model"}, setup_errors={"spawn"}, measurement_errors={"writer"})
    cases = [
        {"kind": "fixture", "pre_hash": "other"},
        {"kind": "incident", "provider_wide": True, "independent": True, "endpoint": "issues",
         "service": "github", "start": start, "end": end},
        {"kind": "pin", "verified": True, "pin": "model", "observed": "other"},
        {"kind": "setup", "dispatched": False, "code": "spawn"},
        {"kind": "measurement", "independent": True, "infrastructure_loss": True,
         "treatment_caused": False, "timeout": False, "code": "writer"},
    ]
    for number, evidence in enumerate(cases, 1):
        evidence.update(id=str(number), timestamp=start)
        assert predicate(block, evidence, frozen) == number
        assert predicate(block, evidence | {"timeout": True}, frozen) is None
        assert predicate(block, evidence | {"treatment_caused": True}, frozen) is None
    external = {"id": "fixture", "timestamp": start, "kind": "fixture", "post_hash": "other",
                "independent": True, "actor": "outside"}
    assert predicate(block, external, frozen) == 1
    assert predicate(block, external | {"actor": "eval"}, frozen) is None
    assert predicate(block, cases[3] | {"code": "unknown"}, frozen) is None
    scheduled = [block | {"slot": i} for i in range(1, 11)]
    result = replacements(scheduled, {1: cases, 2: cases}, frozen)
    assert result["paused"]
    assert [row["replacement"] for row in result["decisions"]] == ["1-replacement-1", None]


def test_pacing_uses_monotonic_dispatch(monkeypatch):
    current = [10.]
    sleeps = []
    monkeypatch.setattr("thirdparty._last_write", None)
    monkeypatch.setattr("thirdparty.time.monotonic", lambda: current[0])

    def sleep(seconds):
        sleeps.append(seconds)
        current[0] += seconds

    monkeypatch.setattr("thirdparty.time.sleep", sleep)
    pace_write()
    current[0] += .25
    pace_write()
    pace_write()
    assert sleeps == [1.75, 2.]


def test_usage_imputation_uses_only_two_arms_and_keeps_above_envelope():
    from stage2_analysis import contrast

    cell = "codex-gpt-6.1-sol"
    tasks = [("github", "incomplete"), ("github", "observed")]
    rows = {}
    for pack, task in tasks:
        for wave in (1, 2, 3):
            for arm in ("codemode", "raw", "host"):
                usage = 1000 if arm == "host" else 4 if task == "incomplete" else 20
                complete = not (arm == "codemode" and task == "incomplete")
                if not complete and wave == 3:
                    usage = 150
                rows[cell, pack, task, wave, arm] = {
                    "pass": True, "usage_complete": complete,
                    **dict.fromkeys(ENDPOINTS, Decimal(usage)),
                }
    report = contrast(rows, tasks, cell, "raw", {cell: dict.fromkeys(ENDPOINTS, Decimal(100))})
    endpoint = report["endpoints"]["tokens"]
    assert endpoint["above_nominal"] == 1
    assert endpoint["primary"]["per_task"][0]["gateway_median"] == "4"
    assert endpoint["adverse"]["per_task"][0]["gateway_median"] == "100"
    assert report["per_pack_correctness"]["github"]["passes"] == [6, 6]
