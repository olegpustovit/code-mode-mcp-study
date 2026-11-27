# Stage 2 engineering qualification · 2026-11-25

Provisional freeze bundle. This pass used local mocks and existing qualification receipts. It made zero model calls, ran zero measurements, changed no service or live fixture, and pushed no commits.

## Completed

- The dated preregistration change makes the Nudge page-size check scripted only. It requests six explicit limits on each surface and records compact serialized reply size, cursor progress, row coverage and truncation. The 990 agent assignments have three waves of 330, including 210 Stripe assignments marked `PENDING-OWNER`. The removed diagnostic accounted for 75 agent assignments. Scale agents use the existing surface defaults and app-scoped mounts. The previously observed direct Nudge fallback was 50 rows. Report the defaults and any explicit requests per arm. Prior live sizing evidence remains in the bundle. The expanded dual-surface replay was exercised with a mock.
- The exclusive scheduler appends and syncs a manifest-bound launch record before each attempt and a terminal record with UTC timing, exit cause and usage completeness after it. Normal resume reuses the terminal receipt. A crash after that receipt is durable recovers the missing terminal ledger event. An unresolved launch is recorded as interrupted and pauses the schedule. One retry on resume is allowed only after a proven CLI spawn failure. The replacement uses the same assignment and has its own launch records.
- Third-party exclusion and replacement selections carry the frozen fixture identity and observed per-arm before/after sandbox object IDs and hashes. GitHub IDs are repository-qualified issue numbers and comment IDs. Stripe records scoped test-fixture object IDs by collection. Both the seed receipt and the per-arm snapshots produce these records. Mock tests cover the exclusion cap, replacement, and evidence on both selections.
- The freeze bundle contains the regenerated manifest, launcher, diagnostic, tests, prior qualification receipts and updated SHA256SUMS.

## Owner-dependent steps

1. Remove `jira_study` from the gateway third-party study workspace and leave `github_study` and `stripe_study`.
2. Give the dedicated restricted Stripe **test-mode** key read/write on Customers, Products, Prices and Payment Intents, and read on Charges. Use the same test identity and scopes on the direct and gateway surfaces.
3. Run `~/projects/codemode-evals/evals/stage2_finish_owner.sh /tmp/cm/prereg` to seed and verify fixtures, scope, catalogue and direct/gateway parity. Resolve any direct Stripe human-confirmation challenge before marking write parity passed.
4. Provide and qualify the Nudge-only and Moneybag-only gateway sandbox credentials via `STUDY_GATEWAY_NUDGE_TOKEN` and `STUDY_GATEWAY_MONEYBAG_TOKEN`. Verify and bind the study actor IDs into `study_actors`, copy the qualified seed receipt’s `fixture_evidence` into `thirdparty_fixtures`, and bind the Stripe assignments in `/tmp/cm/prereg/stage2-waves.json` after qualification passes.
5. After the engineering qualification below, rehash the final bundle, record its manifest and evidence in Foundry, and obtain the independent cold review.

## Outstanding engineering qualification

The ledger counts launcher invocations and retries. Provider-internal retries and the first outbound model request require a request-boundary recorder in each client. Qualify that boundary before enforcing the 30-request budget, using the conditional upper bounds, or assigning zero usage to a timeout. Empty usage journals leave dispatch unknown.
