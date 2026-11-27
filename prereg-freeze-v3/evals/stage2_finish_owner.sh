#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
set -a
. ~/projects/researcher/.envrc
set +a
target=${1:-/tmp/cm/prereg}
mkdir -p "$target"
export STUDY_FIXTURE_MANIFEST="$target/thirdparty-fixtures.json"
exec 9>"${STUDY_FIXTURE_MANIFEST%.json}.lock"
flock -n 9
uv run evals/seed_thirdparty.py >"$target/stripe-seed-receipt.json"
uv run evals/setup_check.py --pack thirdparty >"$target/thirdparty-setup.log"
uv run evals/stage2_stripe_parity.py >"$target/stripe-parity.jsonl"
