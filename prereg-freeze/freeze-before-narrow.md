# Stage 2 freeze candidate

**Status: FROZEN-PENDING-REVIEW.** Engineering qualification passed. The independent cold review remains open.

The local harness commit is `fd42396a4b1cc6e21d6065e529dde6a417ef37c0` on `prereg-hardening`. The manifest assigns 990 runs across three waves of 330, including 210 Stripe runs. Qualification used two prior live cap runs and one live Artifacts read run. There were zero measured runs.

## Qualification evidence

- The live Stage 2 scheduler ran a teardown-less Artifacts title lookup in one Claude Opus 5.5 direct cell. The lookup passed with one MCP call. The scheduler wrote a terminal ledger row with event `finished`, cause `exited`, exit code 0, a count of 3 from `result.num_turns`, and complete usage. The launch ledger, receipt and usage journal are in `receipts/`.
- The full test suite passed 60 tests and 106 subtests. The scheduler regression checks that the terminal row retains the client count and usage completeness when teardown is absent or raises. When teardown raises, the scheduler records `teardown_error` before halting.
- The rerun of `setup_check.py` passed 34/34 checks. Moneybag and Nudge returned matching row ID sets through both arms at 1,000 and 5,000 rows. GitHub's PAT, direct MCP and gateway returned the same study user ID and login. Stripe's restricted-key permission response identified its account, and both MCP surfaces returned the same test-mode customer.
- In the prior cap runs, Claude Code 2.1.330 stopped under `--max-turns 30` with `error_max_turns`, 30 completed assistant usage records and a terminal `num_turns` of 31. Codex CLI 0.169.0 was stopped by the harness at 30 completed-request usage records. The original cap terminal rows were verified by offline replay. The study wall cutoff remains 600 seconds. Provider-internal retries and exact first outbound dispatch time are unobservable.
- At each scale, all ten grader audits accepted the positive and rejected three planted negative answers. The pinned gateway gate remains 34/34. The Stripe sentinel and all 16 direct and gateway parity checks remain cleared.

## SHA-256

The SHA-256 of `SHA256SUMS` is `c501cedab52dc4575e2a086c85a5f52c6bdda7e0d0a9811ea605885c495c9079`. The index covers the payload. This report is stored outside the index to avoid a circular digest.
