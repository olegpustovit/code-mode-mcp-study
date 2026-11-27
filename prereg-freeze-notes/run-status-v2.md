# Stage 2 v2 run status

2026-11-26 11:00:40 UTC — Wave 1, slot 1 pending launch. Zero assignments complete. No posts or incidents.

Coordinator-approved launch command from the study checkout at `7d1cb45`.

```bash
set -a; . ~/projects/researcher/.envrc; set +a; export POSTGRES_BINDIR=/nix/store/REDACTED-postgresql-18.7/bin
uv run evals/stage2_runner.py ~/projects/codemode-evals/prereg-freeze-v2/run-manifest.json ~/projects/codemode-evals/results/stage2-measured-hints ~/projects/codemode-evals/prereg-freeze-v2/evals/stage2_exclusion_inputs.json --reviewed-digest a404ff0edc596c46996a6924c4f6042d39692aab18595aa0a3293cb5306b935d
```

2026-11-26 11:03:27 UTC — Wave 1, slot 1 sealed. Three assignments complete. Foundry pause resolved by posting and importing the readback. No incidents recorded.

2026-11-26 11:29:24 UTC — Wave 1, slot 8 sealed. 18 completed assignments in this wave. Foundry marker verified and imported.

2026-11-26 11:32:34 UTC — Wave 1, slot 9. Host restart interrupted the raw arm after its dispatch marker. 19 assignments finished and eight markers imported. Resuming via the frozen ledger recovery path.

2026-11-26 11:33:34 UTC — Wave 1 stopped at slot 9. 19/330 assignments finished, eight Foundry markers imported. Slot 9 raw arm has no terminal receipt after host restart. Slot 9 host arm remains unlaunched. Resume blocked by the frozen third-party gateway preflight. The re-check setup command reproduced "candidate discovery differs from the reviewed baseline". No slot 9 marker queued. Waves 2 and 3 unstarted.

2026-11-26 — Coordinator intervention (environment only; no frozen file changed): after the host restart the shell locale changed, so per-attempt PostgreSQL clusters (initdb inherits locale) collated `github_study.list_issues` before `github_study.list_issue_types` on one search page, changing the brief/full search hashes. Diagnosis: prereg-freeze-notes/candidate-drift.md. `LC_ALL=C.UTF-8` reproduces the exact reviewed baseline (3 fresh instances). Resume environment now additionally exports `LC_ALL=C.UTF-8`. Slots 1–8 and slot 9's gateway arm ran on the reviewed baseline; slot 9's direct arm (dispatched 11:31:17 UTC, receipt lost to the restart) stays interrupted/missing per the frozen rule; the pin check stopped the run before any dispatch on the drifted surface. To be disclosed in the paper as an operational incident.

2026-11-26 11:40:07 UTC — Wave 1, slot 9 sealed. 20 assignments finished. Foundry pauses resolved through slot 9. Slot 9 raw remains missing after the host restart.

2026-11-26 12:09:26 UTC — Wave 1, slot 17 sealed. 38 assignments finished. Foundry pauses resolved through slot 17. Slot 9 raw remains missing after the host restart.

2026-11-26 12:38:04 UTC — Wave 1, slot 24 sealed. 55 assignments finished. Foundry pauses resolved through slot 24. Slot 9 raw remains missing after the host restart.

2026-11-26 12:55:27 UTC — Wave 1, slot 28 paused. 63 terminal receipts, including the slot 28 Stripe Code Mode cleanup error. Foundry readbacks imported through slot 27. Trying the frozen restoration check before any further dispatch.

2026-11-26 12:58:40 UTC — Wave 1, slot 28 sealed. 64 terminal receipts. Foundry markers verified through slot 28. Frozen recovery verified slot 28 Stripe restoration. Slot 9 raw remains missing.

2026-11-26 13:28:15 UTC — Wave 1, slot 37 sealed. 85 terminal receipts. Foundry markers verified through slot 37. Frozen recovery verified slot 28 Stripe restoration. Slot 9 raw remains missing.

2026-11-26 13:58:29 UTC — Wave 1, slot 44 sealed. 102 terminal receipts. Foundry markers verified through slot 44. Frozen recovery verified slot 28 Stripe restoration. Slot 9 raw remains missing.

2026-11-26 14:29:10 UTC — Wave 1, slot 50 sealed. 116 terminal receipts. Foundry markers verified through slot 50. Frozen recovery verified slot 28 Stripe restoration. Slot 9 raw remains missing.

2026-11-26 15:01:17 UTC — Wave 1 stopped before slot 58 dispatch. 133 terminal receipts. Foundry markers verified and imported through slot 57. With LC_ALL=C.UTF-8, both the frozen runner and the standalone preflight returned 38/39. The sole failure was live surface versions and schemas match pins. Slot 9 raw remains missing and slot 28 Stripe restoration was verified. Waves 2 and 3 unstarted.

2026-11-26 15:14:42 UTC — Resuming wave 1 at slot 58 under independently reviewed v3 (ca086ba), with the pinned PostgreSQL 18.7 and LC_ALL=C.UTF-8. 133 terminal receipts and 57 verified Foundry markers at resume. Earlier incidents remain in the ledger.

2026-11-26 15:17:45 UTC — Wave 1, slot 58 sealed under v3. 135 terminal receipts. Foundry markers verified through slot 58. Prior incidents remain recorded.

2026-11-26 15:49:47 UTC — Wave 1, slot 66 sealed under v3. 152 terminal receipts. Foundry markers verified through slot 66. Prior incidents remain recorded.

2026-11-26 16:16:53 UTC — Wave 1, slot 72 sealed under v3. 166 terminal receipts. Foundry markers verified through slot 72. Prior incidents remain recorded.

2026-11-26 16:47:40 UTC — Wave 1, slot 80 sealed under v3. 187 terminal receipts. Foundry markers verified through slot 80. Prior incidents remain recorded.

2026-11-26 17:25:21 UTC — Wave 1, slot 87 sealed under v3. 205 terminal receipts. Foundry markers verified through slot 87. Prior incidents remain recorded.

2026-11-26 17:54:25 UTC — Wave 1, slot 95 sealed under v3. 223 terminal receipts. Foundry markers verified through slot 95. Prior incidents remain recorded.

2026-11-26 18:24:06 UTC — Wave 1, slot 102 sealed under v3. 239 terminal receipts. Foundry markers verified through slot 102. Prior incidents remain recorded.

2026-11-26 18:53:17 UTC — Wave 1, slot 110 sealed under v3. 257 terminal receipts. Foundry markers verified through slot 110. Prior incidents remain recorded.

2026-11-26 19:21:00 UTC — Wave 1, slot 116 sealed under v3. 272 terminal receipts. Foundry markers verified through slot 116. Prior incidents remain recorded.

2026-11-26 19:50:51 UTC — Wave 1, slot 122 sealed under v3. 287 terminal receipts. Foundry markers verified through slot 122. Prior incidents remain recorded.

2026-11-26 20:18:03 UTC — Wave 1, slot 129 sealed under v3. 301 terminal receipts. Foundry markers verified through slot 129. Prior incidents remain recorded.

2026-11-26 20:48:54 UTC — Wave 1, slot 136 sealed under v3. 319 terminal receipts. Foundry markers verified through slot 136. Prior incidents remain recorded.

2026-11-26 21:06:33 UTC — Wave 1, slot 140 sealed under v3. 329 terminal receipts. Foundry markers verified through slot 140. Prior incidents remain recorded.

2026-11-26 21:07:02 UTC — Wave 1 barrier held after slot 140. 329 terminal receipts and one missing arm (slot 9 raw). Frozen ledger reader verified the sealed prefix, and all 140 marker keys, timestamps and texts matched fresh Foundry readbacks. Waves 2 and 3 unstarted.

2026-11-26 21:07:40 UTC — Coordinator cleared the wave 1 barrier. Resuming at wave 2 slot 141 under v3 with LC_ALL=C.UTF-8 and pinned PostgreSQL.

2026-11-26 21:11:32 UTC — Wave 2, slot 141 sealed under v3. 2 terminal receipts this wave. Foundry markers verified through slot 141.

2026-11-26 21:46:29 UTC — Wave 2, slot 145 sealed. 13 terminal receipts this wave. Foundry markers verified through slot 145. The control session restarted while the runner was at its posting pause.

2026-11-26 22:13:07 UTC — Wave 2 slot 151 direct paused before dispatch with TimeoutError. Resuming under the frozen retry rule.

2026-11-26 22:16:27 UTC — Wave 2, slot 151 sealed. 26 terminal receipts. Foundry markers verified through slot 151.

2026-11-26 22:49:06 UTC — Wave 2, slot 158 sealed. 43 terminal receipts. Foundry markers verified through slot 158.

2026-11-26 23:20:09 UTC — Wave 2, slot 164 sealed. 57 terminal receipts. Foundry markers verified through slot 164.

2026-11-26 23:49:58 UTC — Wave 2, slot 170 sealed. 71 terminal receipts. Foundry markers verified through slot 170.

2026-11-27 00:19:00 UTC — Wave 2, slot 179 sealed. 92 terminal receipts. Foundry markers verified through slot 179.

2026-11-27 00:51:02 UTC — Wave 2, slot 186 sealed. 109 terminal receipts. Foundry markers verified through slot 186.

2026-11-27 01:18:59 UTC — Wave 2, slot 192 sealed. 123 terminal receipts. Foundry markers verified through slot 192.

2026-11-27 01:49:31 UTC — Wave 2, slot 200 sealed. 141 terminal receipts. Foundry markers verified through slot 200.

2026-11-27 02:18:52 UTC — Wave 2, slot 208 sealed. 161 terminal receipts. Foundry markers verified through slot 208.

2026-11-27 02:52:58 UTC — Wave 2, slot 216 sealed. 179 terminal receipts. Foundry markers verified through slot 216.

2026-11-27 03:22:04 UTC — Wave 2, slot 224 sealed. 196 terminal receipts. Foundry markers verified through slot 224.

2026-11-27 03:52:02 UTC — Wave 2, slot 232 sealed. 215 terminal receipts. Foundry markers verified through slot 232.

2026-11-27 04:20:48 UTC — Wave 2, slot 238 sealed. 230 terminal receipts. Foundry markers verified through slot 238.

2026-11-27 04:54:18 UTC — Wave 2, slot 245 sealed. 247 terminal receipts. Foundry markers verified through slot 245.

2026-11-27 05:14:42 UTC — Wave 2 slot 250 paused with preflight JSONDecodeError. Retrying unchanged preflight with the frozen runner.

2026-11-27 05:19:10 UTC — Wave 2, slot 250 sealed. 259 terminal receipts. Foundry markers verified through slot 250.

2026-11-27 05:48:44 UTC — Wave 2, slot 257 sealed. 275 terminal receipts. Foundry markers verified through slot 257.

2026-11-27 06:18:11 UTC — Wave 2, slot 263 sealed. 290 terminal receipts. Foundry markers verified through slot 263.

2026-11-27 06:47:05 UTC — Wave 2, slot 269 sealed. 305 terminal receipts. Foundry markers verified through slot 269.

2026-11-27 07:17:39 UTC — Wave 2, slot 276 sealed. 320 terminal receipts. Foundry markers verified through slot 276.

2026-11-27 07:36:43 UTC — Wave 2, slot 280 sealed. 330 terminal receipts. Foundry markers verified through slot 280.

2026-11-27 07:37:25 UTC — Held at the wave 2 barrier. All 330 wave 2 assignments have terminal receipts. The slot 151 predispatch timeout and slot 250 preflight JSONDecodeError both cleared on frozen resume. These incident types fall outside restoration and missing-data cases. Frozen ledger reconciliation and fresh Foundry readbacks matched through all 280 sealed slots. Wave 3 unstarted.

2026-11-27 07:37:57 UTC — Coordinator cleared Wave 2. Slot 145 control restart resolved at posting with no interrupted assignment. Slot 151 predispatch timeout resolved by frozen retry. Slot 250 JSONDecodeError resolved by unchanged frozen preflight on resume. Wave 3 starts at slot 281 under v3.

2026-11-27 07:43:00 UTC — Wave 3, slot 281 sealed. 2 terminal receipts. Foundry markers verified through slot 281.

2026-11-27 08:13:18 UTC — Wave 3, slot 288 sealed. 18 terminal receipts. Foundry markers verified through slot 288.

2026-11-27 08:40:41 UTC — Wave 3, slot 296 sealed. 37 terminal receipts. Foundry markers verified through slot 296.

2026-11-27 09:08:04 UTC — Wave 3, slot 302 sealed. 51 terminal receipts. Foundry markers verified through slot 302.

2026-11-27 09:37:49 UTC — Wave 3, slot 310 sealed. 69 terminal receipts. Foundry markers verified through slot 310.

2026-11-27 10:08:31 UTC — Wave 3, slot 317 sealed. 86 terminal receipts. Foundry markers verified through slot 317.

2026-11-27 10:36:05 UTC — Wave 3, slot 325 sealed. 105 terminal receipts. Foundry markers verified through slot 325.

2026-11-27 11:06:17 UTC — Wave 3, slot 331 sealed. 118 terminal receipts. Foundry markers verified through slot 331.

2026-11-27 11:34:54 UTC — Wave 3, slot 338 sealed. 135 terminal receipts. Foundry markers verified through slot 338.

2026-11-27 12:07:02 UTC — Wave 3, slot 345 sealed. 152 terminal receipts. Foundry markers verified through slot 345.

2026-11-27 12:34:20 UTC — Wave 3, slot 352 sealed. 169 terminal receipts. Foundry markers verified through slot 352.

2026-11-27 13:07:26 UTC — Wave 3, slot 360 sealed. 188 terminal receipts. Foundry markers verified through slot 360.

2026-11-27 13:37:22 UTC — Wave 3, slot 367 sealed. 205 terminal receipts. Foundry markers verified through slot 367.

2026-11-27 14:07:20 UTC — Wave 3, slot 374 sealed. 221 terminal receipts. Foundry markers verified through slot 374.

2026-11-27 14:38:02 UTC — Wave 3, slot 382 sealed. 239 terminal receipts. Foundry markers verified through slot 382.

2026-11-27 15:05:05 UTC — Wave 3, slot 387 sealed. 252 terminal receipts. Foundry markers verified through slot 387.

2026-11-27 15:36:21 UTC — Wave 3, slot 392 sealed. 263 terminal receipts. Foundry markers verified through slot 392.

2026-11-27 15:36:35 UTC — Wave 3 slot 393 paused. {"pending": "393", "reason": "block preflight failed: JSONDecodeError"}. Retrying via frozen resume.

2026-11-27 15:48:52 UTC — Wave 3 slot 394 paused. RuntimeError: cleanup failed for slot 394, arm codemode. Retrying via frozen resume.

2026-11-27 16:03:43 UTC — Wave 3, slot 397 sealed. 275 terminal receipts. Foundry markers verified through slot 397.

2026-11-27 16:32:33 UTC — Wave 3, slot 403 sealed. 290 terminal receipts. Foundry markers verified through slot 403.

2026-11-27 17:05:23 UTC — Wave 3, slot 409 sealed. 304 terminal receipts. Foundry markers verified through slot 409.

2026-11-27 17:39:18 UTC — Wave 3, slot 415 sealed. 318 terminal receipts. Foundry markers verified through slot 415.

2026-11-27 18:05:22 UTC — Wave 3, slot 420 sealed. 330 terminal receipts. Foundry markers verified through slot 420.

2026-11-27 18:06:04 UTC — Collection complete. Terminal receipts by wave: 329, 330, 330. Slot 393 preflight retry passed. Slot 394 Stripe restoration verified on frozen resume. Slot 9 raw remains missing. No provider quota pauses. Frozen ledger reconciliation passed and all 420 markers matched fresh Foundry readbacks.
