# Stage 2 engineering qualification · 2026-11-25

Stage 2 remains open. No measured study wave started. The changes are local on `prereg-hardening`.

## Timeout usage

The runner writes an append-only, flushed and fsynced per-attempt `.usage.jsonl` receipt while each client runs. Claude Code journals assistant request usage keyed by message ID and the separate final result usage in both arms. Codex journals the isolated rollout's distinct cumulative `token_count` events and preserves last-request and cumulative counters. Failed or killed runs carry `usage_complete: false`; when CLI totals are absent, the run records the sum of observed request usage as a lower bound. An absent usage event leaves the accounting unknown. The tests exercise incremental writes before kill, duplicate events and Claude's final result.

One forced five-second timeout was run in each of the five study cells on the held-out vendor read. All receipts report `usage_complete: false`.

| Client | Arm | Completed request records | Input tokens including cached and written | Output tokens |
| --- | --- | ---: | ---: | ---: |
| Claude Opus | Gateway | 2 | 9,219 | 26 |
| Claude Opus | Direct MCP | 0 observed | Unknown | Unknown |
| Codex GPT-6.1-Sol | Gateway | 1 | 10,077 | 33 |
| Codex GPT-6.1-Sol | Direct MCP | 1 | 22,879 | 18 |
| Codex GPT-6.1-Sol | Native code mode | 1 | 10,158 | 57 |

Receipts and summaries are in `/tmp/cm/prereg/timeout-qualification-3/`. Claude direct emitted only its startup event before timeout. The synthetic test verifies the shared Claude writer persists an assistant event before a kill. That five-second probe observed live completed-request capture in four cells.

The 45-second follow-up ran the same own-app read once with Claude Opus 5.5 in the direct arm. It passed and exited normally in 34.2 seconds. All four distinct assistant request IDs and their usage objects matched the stream, and the journal retained the final usage record and `usage_complete: true`. The final record reports 29,404 input tokens (10 fresh, 24,038 cache-read and 5,356 one-hour cache writes) and 493 output tokens. The assistant records sum to 65 output tokens, so those events alone do not reconcile with billed output. This closes the missing live request observation. A kill after a completed request remains unobserved for this cell. Receipts are in `/tmp/cm/prereg/claude-direct-45s/`.

## Codex model-visible inventory

Six no-task attempts used the built-in Codex provider, one per arm in each of the two packs. Both base URL overrides targeted loopback, and Codex rollout tracing was enabled. All six attempts stopped at workspace routing discovery before a model request. Neither the recorder nor the traces yielded a Responses tools payload. Counts and schema bytes are unknown for every arm. The third-party dry-run wrapper also raised a teardown-key error after each failed client exit. The per-attempt journals and trace errors establish the client outcome independently of that wrapper. Evidence is in `/tmp/cm/prereg/codex-inventory-3/`.

The fallback used existing Codex 0.169.0 session logs and fresh server-side `tools/list` reads for both packs. The only named qualification call in the selected logs was `nudge.get_access_context` in own-app direct MCP. No structured tool calls appeared in the other five cells. The failed routing traces exposed no tool names. The receipt lists every server-side tool name and the bytes of each available input and output schema. Descriptor array bytes below are measured per server and summed for multi-server arms.

| Pack | Gateway | Direct MCP | Client code mode |
| --- | ---: | ---: | ---: |
| Own-app | 2 tools / 5,700 B | 128 / 232,825 B | 128 / 232,825 B |
| Third-party | 2 tools / 5,847 B | 55 / 152,609 B | 55 / 152,609 B |

The dated preregistration deviation defines this approximation and leaves model-visible schema counts, bytes and tokens unknown. The receipt is `codex-inventory-fallback.json`.

## Binary gateway gate

**PASS on the amended 34-check gate**, with zero failures and zero waivers. The preregistration lists the exact 15 L1 and 19 L2 checks, the binary rule and the receipt hash. The existing receipt records the sequential cap of 100 completed awaits and an error on the 101st. The dated pre-freeze deviation excludes two live host-data probes and two checks that rely on a live delete whose scratch-only scope was unverified.

The suite pin is `405251e6eb30c1f9d85d2faf09aaec99603fa131`, with smoke harness `18007e65629ff71d989fd5343ac36f8fd3f684a8`. Read-only Aquifer status confirmed live release `r1`, deployment `dep_733661768212217d450c335fea133a45`, active on `private-host.example.test`. The live health build matches both check-suite observations at `f28d3b2910bdf2a9d423b0e72998f224c8cf8f99`, schema 27. The deployment identifier is pinned. An image digest remains unverified.

Jira removal and Stripe permissions remain owner-blocked.

**Model calls.** Five completed requests observed during timeout validation. In-flight requests at kill are uncounted. Zero observed model calls during the inventory attempts, which encountered a pre-dispatch routing failure.

The 45-second follow-up observed four additional completed Claude requests. The fallback used zero new model calls.

## Remaining before freeze

- Remove `jira_study` from the study gateway and widen the Stripe test key permissions. Recheck paginated gateway inventory, scopes and task-operation parity on scratch fixtures.
- Finish the fixture and grader audits, verify immutable fingerprints and write/reset isolation, exercise cursor continuation, settle reads, pacing and exclusion handling, and pin the deterministic Nudge page cap.
- Qualify remaining usage cases, including Claude direct forced timeout after a completed request, mid-request failure, the request ceiling, startup spans and numeric usage bounds. Check the partial Claude output accounting against the final result.
- Verify the gateway image digest and pin client builds, flags, mounts and catalogue diff. Carry the Codex inventory limitation into the report.
- Validate the wave manifest, blind exclusion and analysis scripts. Hash the freeze bundle, record it in Foundry when authorized, and resolve a fresh independent cold review before measured runs.
