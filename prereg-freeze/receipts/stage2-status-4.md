# Stage 2 engineering qualification · 2026-11-25

This is a provisional bundle. No measured wave ran. The branch is `prereg-hardening` and the changes are local.

## Usage and pins

The preregistration now specifies final billed usage on completed runs and the per-request journal for killed runs, flagged `usage_complete: false`. The Claude direct qualification had 65 output tokens summed from assistant events and 493 in the final billing record. Existing timeout and final billing receipts are in the bundle.

Claude Code is **2.1.330** and Codex CLI is **0.169.0**. `pins.json` records launcher SHA-256s. Read-only Aquifer status confirmed the active release. The earlier health receipt records gateway build `f28d3b2910bdf2a9d423b0e72998f224c8cf8f99` from the earlier health receipt, schema 27, release r1, deployment `dep_733661768212217d450c335fea133a45`. Aquifer's returned status and deployment record have no image-digest field. The deployment ID is the pin.

## Live fixture and grader qualification

- **Held-out own apps.** Ten of ten tasks accepted fixture truth and rejected the scripted negative. Each of the three writes had a separate wrong-state attempt. Teardown was checked against the pre-write Artifacts and Nudge snapshots. Positive answers came from the existing independent held-out test fixtures. The canonical fixture hash is recorded on every row.
- **Scale.** Ten of ten tasks at 1,000 rows and ten of ten at 5,000 rows accepted fixture truth and rejected three wrong answers. Each grade reread the scoped live fixture and checked its frozen digest. Scale tasks are read-only. The earlier idempotent seed receipts provide setup evidence. The scripted audit did not delete and recreate the scale fixtures.
- **GitHub.** Ten of ten tasks accepted fixture truth and rejected the scripted negative, with no REST rate-limit failure observed. The audit seeds the immutable private read repository idempotently, independently derives the expected answers, checks the private write baseline and rolls each scratch issue to closed. It uses the frozen grader with a GitHub-only qualification snapshot while Stripe is unavailable. The measured runner still checks combined third-party state. The earlier REST/MCP receipt covers direct and gateway issue-creation parity and +5/+10/+15-second settle reads.

## Pacing, page size and launch qualification

The third-party runner retains a single active attempt and takes a cross-process sandbox lock. Scripted REST mutations use a monotonic two-second dispatch interval. The runner also waits between write attempts and before cleanup. Pacing within a CLI attempt has no upstream enforcement for an extra mutation initiated by the client. All frozen write tasks specify one mutation.

The direct Nudge replay accepted explicit cursor limits of 100, 50, 25, 10, 5, and 1 and walked 5,000 distinct issue IDs for each. The initial replay measured the decoded structured result. The full MCP envelope also carries a text copy. The first full-envelope pages at limits 100, 50 and 25 were 135,998, 68,106 and 34,160 bytes. The complete full-envelope replay at limit 10 covered 500 pages and 5,000 distinct issue IDs. Its worst page was 13,854 bytes. That makes 10 the largest eligible sizing candidate under the 16,384-byte rule. The gateway sample returned 10 rows with an advancing cursor and both truncation flags false. A direct request for 100 returned 100 rows; a request for 101 succeeded with 50, so an oversized request falls back to the default of 50. A shared live limit at the Nudge boundary for gateway and direct arms remains to be enforced and verified.

Fourteen no-task loopback probes covered each client/model × arm once with own-app mounts and once with third-party mounts. Every probe captured its first prompt POST. The transport sent no requests to a model. The observed startup ranges were 0.539–1.126 seconds for own-app and 0.551–2.127 seconds for third-party. Codex used an isolated loopback Responses provider. These are local receipt spans. The bundle also records separate per-mount MCP initialization and tools/list probes. The historical diagnostic placed the 26.5-second gap before Claude's system.init event. The new transport did not reproduce that gap and its separate MCP probes cannot attribute it to any one mount.

## Assignment, analysis and exclusions

The seeded manifest has 1,065 runs in three interleaved waves of 355, including 210 Stripe assignments marked `PENDING-OWNER`. The existing third-party runner reads the third-party subset from the same generator. The parallel launcher follow-up verified the full schedule and wave barriers with 1,065 mocked attempts. The preregistered confirmatory analysis consumes normalized receipts and applies paired task medians, exact signed ranks with midranks, six-test Holm, the correctness gate, stratified paired bootstrap, both-pass and failure-penalty sensitivities, adverse incomplete-usage sensitivity, and the artifact-write omission. The synthetic CLI test and mixed-evidence test covered complete runs, missing external pairs and incomplete usage. The parallel follow-up normalized historical and synthetic receipts and derived conditional upper bounds. A verified 30-dispatch cap is required to use those bounds in the study.

The exclusion validator tests all five closed predicates, rejects treatment-caused events and timeouts, and records replacement links and the cap. The parallel follow-up wired frozen setup and measurement error codes into the launcher. Verified actor identifiers and third-party fixture hashes are still needed. See `stage2-status-5.md` for launcher, receipt, and Nudge boundary details.

## Owner-dependent steps

1. Remove `jira_study` from the gateway's third-party study workspace, leaving `github_study` and `stripe_study`.
2. Enable read/write on Customers, Products, Prices and Payment Intents, and read on Charges, for the dedicated restricted **test-mode** Stripe key. Make the same identity and scopes available to both MCP surfaces.
3. Run `~/projects/codemode-evals/evals/stage2_finish_owner.sh /tmp/cm/prereg`. It loads the supplied credentials, locks the sandbox, seeds the Stripe fixtures, verifies the paginated gateway catalogue and permissions, and attempts direct/gateway cursor and scripted metadata parity on tagged test objects with REST reset checks. That command has not been run under the blocked scopes. The direct Stripe write schema can return a human-confirmation challenge. If it does, that parity check remains open.

This task used **zero model calls**. This stage's CLI timing used a local receiver and the fixture and grader probes used scripted actions. Previous usage qualification calls belong to Stage 2 status 3.
