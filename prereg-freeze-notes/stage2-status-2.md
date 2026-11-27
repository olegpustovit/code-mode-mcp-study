# Stage 2 qualification · 2026-11-25

Stage 2 remains open. No measured study wave was launched. This work is on local branch `prereg-hardening`.

## Gateway qualification

`initialize.serverInfo.version` and `/healthz.build` agreed before and after the checks on `f28d3b2910bdf2a9d423b0e72998f224c8cf8f99` (schema 27). The suite was taken from `405251e6eb30c1f9d85d2faf09aaec99603fa131`, with the smoke harness from `18007e65629ff71d989fd5343ac36f8fd3f684a8`. The deployment image digest was not verified.

The **33/33 zero-waiver gate is not established**. The checked-in suite registers 38 checks (15 L1 and 23 L2), including the sequential check. All 34 executed checks passed (15 L1 and 19 L2), with zero failures and zero waivers. Four checks remain unexecuted: `l2.no-env` and `l2.no-files` submit live host-data read attempts, and `l2.blocked` and `l2.blocked-no-upstream` depend on a live delete against the fixture. The sequential check completed exactly 100 awaits and caught `RuntimeError: tool-call limit (100) reached` on the 101st. Pin the intended 33 check IDs before adjudicating the preregistered gate. The per-check receipt is `gateway-stage2.json`.

## GitHub write parity

Scripted issue creation passed on `eval-write`. Gateway `github_study.issue_write` and the direct GitHub MCP PAT created issues #2 and #3 from identical arguments. REST verified matching issue state and author `study-actor`. The gateway issue first appeared at the +10 second read, and the direct issue appeared at +5 seconds. The +15 second results agreed. Both were closed, along with scratch issue #1 from the first attempt, which became visible after that attempt's immediate lookup. The final state preserved the baseline apart from retained closed scratch issues. Receipt: `github-write-parity-final.json`. Other write operations and peak pacing are still open.

## Fixtures

The ten held-out tasks bind to the verified fixture. The live check covered both task documents, 36 seeded Nudge issues, 53 posted Moneybag entries, and the empty EVW write team. The vendor document was created and read back. The seeder now accepts the document envelope returned by creation and verifies vendor content. The 5,000-row seeder retry recovered from a transient DNS error and verified the complete live specification.

| Fixture | SHA-256 |
| --- | --- |
| Held-out manifest | `7c5974f278683d297c0b1318ded2433b63b154a4af0205caabccc08b683f618d` |
| Held-out canonical live content | `60678c5263604faf666ea2b539572cbe3d842152c192c764e161c5a9c1713034` |
| 1,000-row manifest | `48b8636ebc523c2ef49a6d0c1106b82e16268dac2e0b2c8afb9dfbba870edef4` |
| 1,000 Nudge rows | `3af2e694f51cc4d7f9aa57beede5abff9c92bf5419f31d01676d7ca920f939b9` |
| 1,000 Moneybag rows | `b02d6333c3fb6d6c7896b855fe3f47c0ae22d368ad4de4d102d67d2a18035cc2` |
| 5,000-row manifest | `60231838dbe608b100d845de3a4eed9caab7416f9df52776826052a7963f42f5` |
| 5,000 Nudge rows | `e8ca57160e8e775ac05aa0864d319fa6148acea567dc1c716e897d3637edbb7b` |
| 5,000 Moneybag rows | `23c3af5b57ad03bf3e94827af7d0e97aadac636bc2be98e1f8407a275fc3002a` |

Tests: 44 passed and 104 subtests passed, including the existing untracked grader validation file.

## Session-start tool inventory

Claude Code 2.1.330 was run with each requested model through the existing isolated harness and a localhost recorder for the Messages requests. The recorder rejected requests, so these are serialization receipts with zero provider usage. Both models sent `DeferredToolPlaceholder` and `ToolSearch` on the first request. The subsequent client fallback exposed the MCP schemas below. Byte counts are compact UTF-8 serialized tools arrays, including descriptions and array framing. Tool names and per-tool sizes are in `client-qualification/*/receipt.json`. The third-party direct mount is GitHub plus Stripe, as specified by the harness. The third-party gateway still includes Jira.

| Client / model | Arm | Own-app first / fallback, tools and bytes | GitHub + Stripe first / fallback, tools and bytes |
| --- | --- | --- | --- |
| Claude / `claude-opus-5-5` | Gateway | 2 / 1,656 → 2 / 5,694 | 2 / 1,656 → 2 / 5,810 |
| Claude / `claude-opus-5-5` | Direct | 2 / 1,656 → 128 / 95,823 | 2 / 1,656 → 55 / 70,347 |
| Claude / `claude-sonnet-5-5` | Gateway | 2 / 1,656 → 2 / 5,694 | 2 / 1,656 → 2 / 5,810 |
| Claude / `claude-sonnet-5-5` | Direct | 2 / 1,656 → 128 / 95,823 | 2 / 1,656 → 55 / 70,347 |
| Codex / `gpt-6.1-sol` | Gateway | Unverified | Unverified |
| Codex / `gpt-6.1-sol` | Direct | Unverified | Unverified |
| Codex / `gpt-6.1-sol` | Native code mode | Unverified | Unverified |

Codex CLI 0.169.0 emitted zero tools (2 bytes) through a local custom provider in all six cells. This substitute transport did not qualify the live inventory. A second run per cell using the built-in provider reached the live model despite the loopback override and recorded usage, but yielded no intercepted request. The successful turn input counts were 10,016 / 10,007 (gateway), 22,821 / 21,342 (direct), and 10,094 / 9,962 (native), own-app / third-party respectively. Each emitted five output tokens. Receipts are in `client-qualification-codex-builtin/`. No further inventory runs were made. The selected Codex catalogue record changed only `tool_mode` from `code_mode_only` to `direct`. Its archived stock and override SHA-256 are `79bbf46b7ce874d2bdcaec0826f0d01bfee092d67a4d38513c4e279754fdbd41` and `ec8fcb44a18b92712933ad885a8825d8d366f30b955cea26c026500fb156164c`.

## Forced timeout and model calls

The read-only vendor task was killed after five seconds once per client × arm. Claude used Opus. The existing harness retained two request-input records for Claude gateway, zero for Claude direct and one in each of the three Codex arms. All five turn-level usage objects were empty. Partial input usage survived in four of five runs. Billed output, TTL-specific cache-write usage and in-flight requests were not fully captured, so full timeout accounting did not qualify. Receipt: `timeout-qualification/summary.json`.

**Model calls: at least 11 observed**, from six successful live Codex no-task runs and five request-usage records across the killed runs. The exact total is unknown because the harness cannot count requests that were in flight when killed. Local recorder requests did not reach a model.

## Before freeze

The owner still needs to remove `jira_study` and widen the Stripe test key permissions. Neither was changed. Still open are the pinned 33-check inventory and gate, deployment digest, live Codex schemas and tokenization, complete usage capture, other operation/reset and pacing checks, and the remaining freeze checklist items including the independent review.
