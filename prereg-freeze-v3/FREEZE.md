# Stage 2 upstream-build amendment freeze

**Status FROZEN-PENDING-RECHECK. Hold wave 1 at slot 58.**

The coordinator's 2026-11-26 amendment applies from wave 1 slot 58. It preserves the v2 assignment manifest, exclusions, existing binding and the 57 sealed v2 blocks. The slot 9 interruption remains in the ledger. Slot 58 has no attempt record. Seals from slot 58 onward use this bundle's reviewed digest.

Direct GitHub and Stripe MCP preflights verify the same endpoints, server metadata and full tool descriptors as v2 and record each upstream `server_info.version` as a covariate. Own-app and disposable candidate versions remain pinned. See the [amendment](prereg.md), the [drift investigation](receipts/slot58-drift.md), the [live setup receipt](receipts/upstream-setup.log) and the [test receipt](receipts/upstream-tests.log).

All 184 indexed files verified. SHA-256 of `SHA256SUMS` is `cd870af5165cf926894f63839d0128d946322f603b0b002036cbfdb6555645ca`. This cover sheet is outside the index so it can record the digest.

After independent re-check and approval, resume from the v3 commit with this command. The runner walks the previously sealed prefix and begins new attempts at wave 1 slot 58.

```bash
cd ~/projects/codemode-evals
set -a
. ~/projects/researcher/.envrc
set +a
export LC_ALL=C.UTF-8
export POSTGRES_BINDIR=/nix/store/REDACTED-postgresql-18.7/bin
uv run evals/stage2_runner.py \
  ~/projects/codemode-evals/prereg-freeze-v3/run-manifest.json \
  ~/projects/codemode-evals/results/stage2-measured-hints \
  ~/projects/codemode-evals/prereg-freeze-v3/evals/stage2_exclusion_inputs.json \
  --reviewed-digest cd870af5165cf926894f63839d0128d946322f603b0b002036cbfdb6555645ca
```

Preparation used offline tests and live discovery and read-only fixture checks. No measured runs or model calls were made.
