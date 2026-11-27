# Slot 58 surface drift

2026-11-26 UTC, `prereg-amend-hints` at `7d1cb45`. The preflight stopped on a **GitHub remote MCP build ID change**. The full tool descriptor fingerprint is identical. The launch ledger ends at slot 57, and the last GitHub assignment ended at slot 51.

## Field comparison

Compared a fresh `setup_check.py --verify-surfaces ... --record-surfaces ...` snapshot with the five direct-route entries in `prereg-freeze-v2/pins.json`. The private scratch snapshot was recorded at 15:02:03 UTC in `/tmp/slot58.nOzdwdNm/surfaces.json`. The amended check evaluates the two fresh local candidates separately from the direct routes.

| Route | Result |
| --- | --- |
| GitHub direct | Only `server_info.version` differs. Endpoint, remaining server metadata, count (46), and descriptor SHA-256 match. |
| Stripe direct | All fields match, including count (9) and full descriptor hash. |
| Artifacts, Moneybag, Nudge direct | All fields match for each route, including counts (21, 92, 15) and full descriptor hashes. |
| Third-party candidate | Slot 58 candidate check passed. Binary and runtime checks, candidate server metadata, MCP descriptor and execute-description hashes, and brief/full search hashes and counts (55 paths each) match. |
| Owned-app candidate | Slot 58 candidate check passed. The same fields match, with 128 search paths at each detail level. |

GitHub's version changed from `github-mcp-server/remote-dd048c8a5b6bb1d8d3b9b9fdb707d8705a0d0816` to `github-mcp-server/remote-da6d0ccac0f97c7c26a8c0c3b118cee081ed0d67`. The canonical descriptor SHA-256 is `20a9988639600dfba5032dfb131595aaab84496d0791a1b9f4c2231ed3248cf2` in both snapshots. The hash covers the full name-keyed `tools/list` objects, including every description, input schema, output schema where present, and other descriptor fields. There are zero changed tool definitions and thus zero old/new tool bodies to show. The hosted gateway entries in the original surface map are excluded by the amended verifier because the measured gateway arms use fresh local candidate instances.

## Cause and timing

The new build ID came directly from `initialize` at GitHub's remote MCP endpoint. Three more independent snapshots from 15:02:43 through 15:02:46 UTC returned the same new ID, count, and hash. The observations support a remote build rollout or routing to a new build. They do not establish the exact rollout time, fleet-wide consistency, or the server-side changes in the build. The direct probe uses no candidate database and has no search pagination ordering dependency from the earlier locale incident. Read-only Aquifer status showed Artifacts r8 last deployed at 11:54:36 UTC on November 26, and Moneybag r1 and Nudge r1 on November 19. All precede the last passing check, and the owned routes match their pins.

In `run-v2.log`, the final 39/39 check precedes slot 57's first start at 14:51:25.546 UTC. The next preflight failed on the surface comparison, and the runner log was last written at 14:56:36.681 UTC. The separate slot 58 preflight again had the single failure by 15:01:05.977 UTC. Those observations bracket the detected transition between the slot 57 preflight and the slot 58 preflight. The logs lack a wall-clock timestamp for the individual MCP initialization, and neither failing preflight printed the values being compared. The fresh snapshot identifies the mismatch reproduced immediately afterward.

## Dispatched assignments and materiality

The ledger has 134 starts, 133 terminal completions, and one prior interruption (slot 9). Slot 58 has no ledger event or dispatch marker. The last GitHub block, slot 51 (`gh-comment`), finished its gateway arm at 14:32:22.195 UTC and its direct arm at 14:34:39.599 UTC, before the later passing check for slot 57. Slots 52–57 used the owned-app mounts. There is no evidence that a measured assignment used the new GitHub build. The ledger does not attest upstream build IDs for individual sessions, so a transient or staggered rollout earlier cannot be excluded.

All GitHub tools exposed to the study retain the same names, descriptions, and schemas. Both candidate discovery surfaces match, and the recorded slot 58 preflight passed its read-only fixture and identity checks. The immediate blocked task, slot 58's `heavy-nudge-4`, uses the owned-app surface. The next GitHub block is slot 59 (`gh-urgent-beta`, raw/host/gateway). Direct and raw clients and the Codex host code-mode arm mount the same GitHub endpoint and credential that the candidate mounts as `github_study`. The build change is shared at the upstream endpoint. Direct and client code-mode sessions can receive the new initialization metadata while the gateway presents its own unchanged MCP metadata and discovery surface. Version-sensitive client behavior, tool implementation changes, error handling, and latency remain possible. Equal upstream exposure and unchanged descriptors do not establish equal runtime effects across arms. Stripe tasks on the third-party mount also have GitHub available, so any follow-up should account for all third-party blocks.

## Options

1. Keep the frozen version requirement and leave collection paused. Resume under the existing bundle if the old build returns and the complete preflight passes.
2. Seek independent approval of a prospective amendment before resuming. Record both exact build IDs and the first block after the change, keep descriptor hashes and all other checks strict, and record the observed upstream version for subsequent third-party blocks. Preserve completed blocks and the interruption. Report build-era sensitivity or separate estimates where the schedule gives enough support. Report confounding with collection order where it does not.
3. If the study requires one GitHub implementation throughout, use a demonstrably fixed upstream for a newly reviewed collection or report the sealed partial dataset with its scope. A fixed equivalent endpoint has not been established.

The first standalone replay lacked the frozen fixture receipt and finished at 34/39. With `STUDY_FIXTURE_MANIFEST` pointed at the indexed receipt, the repeat reproduced 38/39 with only the surface pin failure and produced a byte-identical direct-route snapshot.

The diagnosis used discovery and read-only checks. No frozen files were edited, and no measured assignments or model calls were launched.
