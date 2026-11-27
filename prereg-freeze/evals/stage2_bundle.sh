#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
root=${1:-/tmp/cm/prereg}
bundle="$root/freeze"
mkdir -p "$bundle/evals" "$bundle/receipts"
cp prereg.md "$bundle/"
cp "$root/stage2-waves.json" "$bundle/run-manifest.json"
cp "${2:-$root/stage2-pins.json}" "$bundle/pins.json"
cp evals/{tasks,grade_answers,tasks_heldout,tasks_thirdparty,seed,seed_thirdparty,heavy,run,mcp,claude_client,request_usage,live_usage,setup_check,execute_metrics,thirdparty,thirdparty_waves,stage2_*,test_stage2,test_stage2_runner,test_heldout,test_live_usage,test_thirdparty}.py "$bundle/evals/"
cp evals/{seed,heavy-seed,heavy-large-seed,pricing,stage2_scratch_baseline,stage2_exclusion_inputs,stock-selected-model,raw-selected-model}.json "$bundle/evals/"
cp evals/stage2_*.sh "$bundle/evals/"
cp codex-inventory-fallback.json "$bundle/receipts/"
for name in gateway-stage2.json gateway-deployment-stage2.json heldout-live-verification.json \
    github-write-parity-final.json thirdparty-fixtures.json stage2-status-4.md stage2-tests-4.txt \
    stage2-heldout-with-hash.jsonl stage2-github.jsonl stage2-heavy-1000.jsonl stage2-heavy-5000.jsonl \
    stage2-page-cap.jsonl stage2-page-envelope-10.jsonl stage2-gateway-page-sample.json stage2-startup.jsonl stage2-startup-thirdparty.jsonl stage2-aq-status.json stage2-codex-catalog-diff.json stage2-mcp-startup-spans.json stage2-nudge-limit-boundary.json \
    stage2-synthetic-{bounds,receipts,analysis}.json stage2-status-5.md stage2-tests-5.txt \
    stage2-page-parity-5.json stage2-scheduler-mock-5.json stage2-bounds-5.json stage2-historical-smoke-5.json \
    stage2-status-6.md stage2-tests-6.txt stripe-seed-receipt.json stripe-parity.jsonl thirdparty-setup.log \
    scoped-gateway-setup.log pre-freeze-setup.log pre-freeze-tests.log; do
    cp "$root/$name" "$bundle/receipts/"
done
for name in final-setup.log final-tests.log final-heavy-1000.jsonl final-heavy-5000.jsonl \
    recheck-scratch-initial.json recheck-scratch-audit.json recheck-tests.log recheck-setup.log \
    machine-ledger-tests.log machine-ledger-setup.log; do
    cp "$root/$name" "$bundle/receipts/"
done
cp "$root/cap-qualification/summary.json" "$bundle/receipts/cap-summary.json"
for client in claude codex; do
    cp "$root/cap-qualification/$client/ledger.jsonl" "$bundle/receipts/cap-$client-live-ledger.jsonl"
    cp "$root/cap-qualification/$client-reconciled/ledger.jsonl" "$bundle/receipts/cap-$client-replayed-ledger.jsonl"
    cp "$root/cap-qualification/$client/"*.usage.jsonl "$bundle/receipts/cap-$client-live-usage.jsonl"
done
cp "$root/timeout-qualification-3/summary.json" "$bundle/receipts/timeout-summary.json"
cp "$root/claude-direct-45s/summary.json" "$bundle/receipts/claude-direct-usage-summary.json"
rm -f "$bundle/STRIPE-PENDING-OWNER.txt"
(
    cd "$bundle"
    # FREEZE.md cites the index hash, so exclude it from the indexed payload.
    find . -type f ! -name SHA256SUMS ! -path ./FREEZE.md -print0 | LC_ALL=C sort -z | xargs -0 sha256sum >SHA256SUMS
    sha256sum --check --quiet SHA256SUMS
)
