# Stage 2 engineering freeze

**Status FROZEN-PENDING-RECHECK. Hold wave 1.**

The local harness commit is `1292b6325e7ced946b214a2d1f25591aebf2560c` on `prereg-hardening`. The manifest assigns 990 runs across three waves. This revision used zero model runs and zero measured runs.

- The machine ledger supplies the two enabled exclusions. The original assignment stays in the denominator. The original arm receives at most one retry after proven pre-dispatch failure. Ambiguous dispatches are ineligible for retry.
- After a spawn failure, including exhaustion on the final arm, the runner requires a successful scaffold restoration readback before advancing. Block preflight runs before the next arm start, after outstanding scaffold reconciliation. Repeated preflight drift preserves the original arm and its retry budget.
- Production posting uses the OAuth-connected Research Foundry MCP. The runner queues the sealed block and pauses until the poster submits the exact payload with `add_fact`, reads the matching saved fact through `get_piece`, and saves the item with `stage2_post_blocks.py --receipt`. The direct bearer is optional.
- The synthetic **DRY RUN — not measured** on `fi-codemode-mcp` produced `added:07ed4ccf11378118`. The saved server timestamp is `2026-11-25T22:35:57.547Z`. The local marker matched the stored fact key, exact text, and timestamp. The next synthetic slot remained blocked across resumes until the marker was saved. Foundry's saved timestamp has millisecond precision. At release, compare each measured block's local marker with the corresponding saved Foundry fact.

All 79 tracked tests and 106 subtests passed. The pinned live read-only setup check passed 37/37. All 140 indexed files verified. SHA-256 of `SHA256SUMS` is `deb21349862f56314842f177581ffa27150b4a211a6927fbec3a6dc126478bf4`.
