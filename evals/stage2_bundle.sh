#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

bundle=prereg-freeze-v2
artifacts=${1:?supply candidate artifact pin JSON}
qualification=${2:?supply completed candidate qualification JSON}
tests=${3:?supply the full test log}
setup=${4:?supply the live setup log}

jq -e '(.ready_s | length) == 2 and all(.ready_s[]; length == 3)
    and (.learned_execute_sha256 | length) == 2
    and .github_write.reset and .stripe_parity
    and (.scale_checks | length) == 12 and all(.scale_checks[]; .[1])
    and .model_calls == 0 and .measured_runs == 0' "$qualification" >/dev/null
jq -sS '.[1] as $artifacts | .[2].surfaces as $surfaces | .[0]
    | del(.hint_free_gateway) | .candidate_gateway = ($artifacts + {surfaces: $surfaces})' \
    "$bundle/pins.json" "$artifacts" "$qualification" > "$bundle/pins.next.json"
mv "$bundle/pins.next.json" "$bundle/pins.json"
cp prereg.md "$bundle/"
cp evals/{candidate,mcp,setup_check,stage2_analysis,stage2_binding,stage2_candidate,stage2_candidate_qualification,stage2_runner,tasks_thirdparty,test_stage2_hints,thirdparty,variants}.py "$bundle/evals/"
cp evals/{stage2_bundle.sh,stage2_candidate_sources.json} "$bundle/evals/"
cp "$artifacts" "$bundle/receipts/candidate-artifacts.json"
cp "$qualification" "$bundle/receipts/candidate-qualification.json"
cp "$tests" "$bundle/receipts/candidate-tests.log"
cp "$setup" "$bundle/receipts/candidate-setup.log"
(
    cd "$bundle"
    find . -type f ! -path ./SHA256SUMS ! -path ./FREEZE.md -printf '%P\0' |
        LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS
    sha256sum --check --quiet SHA256SUMS
)
bundle_sha=$(sha256sum "$bundle/SHA256SUMS" | cut -d ' ' -f 1)
bundle_count=$(wc -l < "$bundle/SHA256SUMS")
cat > "$bundle/FREEZE.md" <<EOF_FREEZE
# Stage 2 disposable-gateway engineering freeze

**Status FROZEN-PENDING-RECHECK. Hold wave 1.**

This bundle records the coordinator's 2026-11-26 deviation. The 990-assignment manifest is preserved. The original 14 completed assignments remain pilot evidence. Collection restarts at slot 1 in \`results/stage2-measured-hints\` after independent re-check.

The launcher binds the complete indexed third-party receipt before preflight and uses its verified bytes for preflight and the snapshot oracle.

Every gateway attempt uses a new loopback process and an empty PostgreSQL 18.7 database. The launcher syncs the pack's frozen source specification, checks the reviewed discovery surface and records start-to-ready time before dispatch. The production SQL-reset qualification remains historical evidence.

The Aquifer release 1 gateway and Monty matched the copied ARM64 artifacts. This x86-64 qualification used a native release build of gateway commit \`f28d3b2910bdf2a9d423b0e72998f224c8cf8f99\` and a native build of Monty 1.5.0. See [artifact provenance](receipts/candidate-artifacts.json) for hashes and build commands.

Three fresh instances per mount matched the descriptor and search pins. Search binds tool content and saved script names and descriptions. Each instance generates its own UUIDs for imported scripts. Two fresh third-party instances independently learned a GitHub list-issues hint after passing the clean baseline check. The scripted fixtures and scratch write checks passed. See [qualification](receipts/candidate-qualification.json), [live setup](receipts/candidate-setup.log) and [offline test results](receipts/candidate-tests.log). Zero model calls and zero measured runs were made.

All $bundle_count indexed files verified. SHA-256 of \`SHA256SUMS\` is \`$bundle_sha\`.
EOF_FREEZE
printf '%s\n' "$bundle_sha"
