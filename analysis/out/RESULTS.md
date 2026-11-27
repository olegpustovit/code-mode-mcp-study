# Code-mode receipt analysis

Run `uv run analysis/analyze.py` from the package root. Use `--out DIR` for a fresh output directory. The package includes sanitized receipts and Splice exports. The scripts run offline calculations.

## Estimands

The task is the unit. In the original three-repeat packs, a task median requires all three values for the metric. Arm medians are medians of these task medians. Pooled attempt medians appear as a report-reconciliation column. Recorded success is an attempt count using the original grade. Recorded failures are included in A, B and C. Missing metrics are blank with coverage shown. G uses passing rows and includes a task in a paired contrast if both arms have passing data.

Paired differences and ratios are trial minus control and trial divided by control. W is the smaller signed-rank sum. The two-sided exact p-value enumerates sign flips of the nonzero differences' midranks, including tied ranks. The exact sign test likewise excludes zeros. Differences are rounded at 12 decimal places for tie detection. Ratios use positive pairs only and display their denominator. Percentile 95% bootstrap intervals use 10,000 paired task resamples and seed 20261124. Tests and intervals are descriptive and unadjusted for multiplicity. They do not model repeat-level variability or establish equivalence. The five-task Splice 0.2 tests are underpowered, with a minimum two-sided exact p of 0.0625.

## Receipt filters and interpretation

- **A. Claude Code 2.1.326.** `agent-efficiency-claude-final.json`, all rows from the two named arms, paired on the 38 direct task IDs. The two gateway IDs absent from direct form the code-only rows. The exact Claude model ID and model-request telemetry are **NOT FOUND**. Assistant stream events can split a single response, so they are not a request count.
- **B. Codex CLI 0.169.0 / GPT-6.1-Sol.** `v7-standard.json` and `v7-e5-pinned-standard.json`, `arm=codemode`, each against `next-w2-codex-standard.json`, `arm=host`. Match the 38 W2 host task IDs and retain the two gateway-only task IDs separately. Dates and stamps are in the sources table. W2 host was recorded in a separate session at 2026-11-17 21:05:31 UTC. Pinned E5 started 2026-11-17 23:59:44 UTC and v7 started 2026-11-18 00:16:17 UTC. Treat these as historical matched-task comparisons. Standard categories use the overlapping `tasks/tasks.py` tags.
- **C. E8.** At each scale select `codemode` and `host` from the main receipt and `raw` from the corresponding raw receipt. Each has ten task IDs and three attempts per task. Request count is the length of recorded request-accounting rows. Uncached input is submitted input less cache reads. Fresh-after-request-one uses the receipt's reconciled field. Cost is API-equivalent USD using the checked-in price card, including raw context bounds, with per-run estimates cross-checked against `heavy_cost.measure_e8` pooled bounds. At 5,000 rows/app, both gateway comparisons have mismatched correctness. The paired gateway/host figures for that scale are descriptive.
- **D. Execute taxonomy.** All 120 gateway rows per cohort, with per-run taxonomy fields derived from transcripts. Code shapes were classified with `tasks/execute_metrics.py`. Shape totals include failed executes. The disjoint figure assigns these to Error first. Classes use structured outcome and fixed error-text patterns. A recovery is an error followed by a successful execute in the same attempt. Feedback markers count explicit shape-related phrases in recorded error strings and are a lower-bound text heuristic. Probe is a program shape and can itself complete a task.
- **E. Splice 0.2 / Claude Opus 5.5.** Archive `receipt-rows.csv`, exclude the three `ff8a777` rows and two blank-commit failed rows. The pre-agent seed crash has no row. Use six 15-run cells. Final uses both arms at `33e1f28`. v2 is `a4218a3`, v3 is `26ace8e`, and v1 is the remaining eligible code-mode rows. All three early code cohorts share the remaining direct rows. The archive’s call headline counts Splice calls. Total tool calls appear separately. Input tokens are fresh uncached tokens. Archive “fresh tokens” subtracts cache reads from total tokens and therefore includes uncached input, cache writes and output. Fresh input including writes appears separately. Costs use the four recorded price components from `comparison.json`. Final cost shares are available per arm. The exact Claude Code CLI build is **NOT FOUND**.
- **F. Deterministic checks.** Count all `l1.json` objects and `l2.json` checks by the receipt's `ok` flag. Use `l2.json` latency fields and the count extracted from the sequential-check detail. Native and hardened counts are the published case totals in `aggregation-guard-release.json` under `local`. The later 10 live smoke attempts are the eight standard rows plus two aggregation rows, from the two receipt paths in that release record.
- **G. Splice 0.4.** `editor/evals/results.tsv`, commit prefixes shown in the sensitivity table, `claude` direct and `claude+code` gateway. Report every pass/fail row in cell counts, including voiceover. Voiceover microphone failure is attributed to NO_DEVICE by the report. The TSV itself has outcomes and check counts but no error strings or per-row hardware identifier. The efficiency filter excludes voiceover and uses the median of available passing attempts in other tasks. The main group has 21 paired tasks. Calls, wall and total tokens are available. Turns, disaggregated token classes, cost, exact model and CLI build are **NOT FOUND** for these sweeps in the supplied records. The pinned `gif-teaser` definition uses `agent_said` for one check. The task-oracle table checks every pinned definition for that helper.

## Figures

- [1. Claude shared-task uncached input](figure-1-claude.svg)
- [2. Codex v7 and W2 shared-task uncached input](figure-2-codex.svg)
- [3. E8 task-median costs and calls](figure-3-e8.svg). Bars show cost bounds. The asterisk identifies the scale with quality mismatch.
- [4. Splice 0.2 task-median ratios, v1 and final](figure-4-splice.svg). Each round uses its respective direct comparator.
- [5. Gateway execute outcomes](figure-5-executes.svg). The error class table provides the breakdown within Error.

Each figure is also available as a 300 dpi PNG with the same stem.

## Reconciliation

- [Standard and heavy medians](median-reconciliation.md) places each report value alongside the pooled recomputation and the task-level estimate. The v7 report uses shared rows in its comparison table and all 120 gateway rows in its version headline. E8 report cost numbers are pooled medians. Its displayed input, wall and cost figures are rounded or truncated. The table exposes the numeric differences, including 91,980.5 and 93,378.5 host input tokens and 27.25 and 33.55 host wall seconds. Fresh-after-request-one is a separate quantity from uncached input.
- [E8 pricing gates](e8-price-gates.md) uses the pooled cost estimator and original gate eligibility. Ratios in paired tables instead take the geometric mean across matched task medians. The 5,000-row raw cohort has 15/15 Moneybag and 0/15 Nudge. At that scale gateway also has one failed attempt, so its paired host comparison has a quality mismatch.
- [Execute taxonomy](execute-taxonomy.md) takes discovery and probes over all executes. [The stacked figure](figure-5-executes.svg) takes successful discovery, probe and work over the same denominator with errors assigned to their own segment. Pinned E5 is a separate receipt from historical E5-off. The earlier E5 146/70/197 partition and the subsequent 33.9%/22.0% historical E5 values use different code-shape conventions and are outside this replay. The Claude 234/234 final cohort supersedes the 231/234 original recorded cohort.
- [Splice 0.2 version reconciliation](splice-version-reconciliation.md) compares every archive geometric-mean ratio to its recomputation. The archived “fresh tokens” ratio reproduces when output is included. The separately computed fresh input plus writes has ratios of 1.219, 1.214, 1.041 and 0.963 for v1 through final, against the archive’s 1.182, 1.172, 1.015 and 0.948. The v1 cost change and final cost change use paired geometric ratios. The pooled mean cost in the report uses an arithmetic mean over attempts. The two estimands are separate. [Final arithmetic means](splice-final-means.md) and [cost shares](splice-cost-shares.md) retain that basis. The 95 archived rows and 90 analyzed rows use the archive's selection. The 0.3 plan's later 98/96 recap lacks a join to those rows.
- [Splice 0.4 cell counts](sweep-cells.md) show nominal versus actual rows. Current TSV `aaefcb0e6` is 126/132, with 63/66 per arm, and has zero extra rows. This differs from the addendum's prose tally of 127/133 for the final group. The extra passing code-mode hand-off row belongs to `18c700ad2`, which is 127/133. `36a6e76ad` is 128/134, omits record-two-windows, and has five repeats per arm each for crop-autozoom and gif-teaser. `3d5073c39` is 124/132, with six voiceover failures and failed direct record-two-windows and code-mode gif-teaser attempts. The later report's nominal summary and final result refer to different groups. The report's remote microphone-equipped 6/6 is outside these same-hardware counts.
- Deterministic L1 and L2 reproduce the report counts. Latest native and hardened counts are 158 cases each in the release receipt. The native/hardened fields are counts, and the receipt does not separate passed counts. The live smoke is an outcome check with its own denominator.

## Tables with source rows

- [arm-medians](arm-medians.md) · [CSV](arm-medians.csv)
- [deterministic-cases](deterministic-cases.md) · [CSV](deterministic-cases.csv)
- [deterministic-metrics](deterministic-metrics.md) · [CSV](deterministic-metrics.csv)
- [deterministic-summary](deterministic-summary.md) · [CSV](deterministic-summary.csv)
- [e8-price-gates](e8-price-gates.md) · [CSV](e8-price-gates.csv)
- [execute-errors](execute-errors.md) · [CSV](execute-errors.csv)
- [execute-outcomes](execute-outcomes.md) · [CSV](execute-outcomes.csv)
- [execute-taxonomy](execute-taxonomy.md) · [CSV](execute-taxonomy.csv)
- [median-reconciliation](median-reconciliation.md) · [CSV](median-reconciliation.csv)
- [paired](paired.md) · [CSV](paired.csv)
- [pass-counts](pass-counts.md) · [CSV](pass-counts.csv)
- [sources](sources.md) · [CSV](sources.csv)
- [splice-cost-shares](splice-cost-shares.md) · [CSV](splice-cost-shares.csv)
- [splice-final-means](splice-final-means.md) · [CSV](splice-final-means.csv)
- [splice-version-reconciliation](splice-version-reconciliation.md) · [CSV](splice-version-reconciliation.csv)
- [splice-versions](splice-versions.md) · [CSV](splice-versions.csv)
- [sweep-cells](sweep-cells.md) · [CSV](sweep-cells.csv)
- [sweep-oracles](sweep-oracles.md) · [CSV](sweep-oracles.csv)
- [sweep-sensitivity](sweep-sensitivity.md) · [CSV](sweep-sensitivity.csv)
- [sweep-task-medians](sweep-task-medians.md) · [CSV](sweep-task-medians.csv)
- [task-medians](task-medians.md) · [CSV](task-medians.csv)

## Run timestamps

| study | receipt | arm | start |
| --- | --- | --- | --- |
| Claude shared | agent-efficiency-claude-final.json | codemode | 2026-11-17 18:01:55 UTC |
| Claude shared | agent-efficiency-claude-final.json | direct | 2026-11-17 18:01:55 UTC |
| Codex shared | v7-standard.json | codemode | 2026-11-18 00:16:17 UTC |
| Codex shared | v7-e5-pinned-standard.json | codemode | 2026-11-17 23:59:44 UTC |
| Codex shared | next-w2-codex-standard.json | host | 2026-11-17 21:05:31 UTC |
| E8 1000 | next-e8-codex-heavy.json | codemode | 2026-11-17 21:17:07 UTC |
| E8 1000 | next-e8-codex-heavy.json | host | 2026-11-17 21:17:07 UTC |
| E8 1000 | next-e8-codex-raw-heavy.json | raw | 2026-11-17 21:30:33 UTC |
| E8 5000 | next-e8-codex-heavy-large.json | codemode | 2026-11-17 21:22:56 UTC |
| E8 5000 | next-e8-codex-heavy-large.json | host | 2026-11-17 21:22:56 UTC |
| E8 5000 | next-e8-codex-raw-heavy-large.json | raw | 2026-11-17 21:42:03 UTC |

## Recorded pass counts

| study | category | arm | receipt | tasks | correct | attempts |
| --- | --- | --- | --- | --- | --- | --- |
| Claude shared | all | Direct MCP | agent-efficiency-claude-final.json | 38 | 114 | 114 |
| Claude shared | all | Gateway | agent-efficiency-claude-final.json | 38 | 114 | 114 |
| Claude shared code-only | all | Gateway | agent-efficiency-claude-final.json | 2 | 6 | 6 |
| Claude shared full gateway | all | Gateway | agent-efficiency-claude-final.json | 40 | 120 | 120 |
| Codex shared | all | Native host | next-w2-codex-standard.json | 38 | 114 | 114 |
| Codex shared | all | v7 | v7-standard.json | 38 | 113 | 114 |
| Codex shared code-only | all | v7 | v7-standard.json | 2 | 6 | 6 |
| Codex shared full gateway | all | v7 | v7-standard.json | 40 | 119 | 120 |
| Codex shared | all | E5 pinned | v7-e5-pinned-standard.json | 38 | 114 | 114 |
| Codex shared code-only | all | E5 pinned | v7-e5-pinned-standard.json | 2 | 6 | 6 |
| Codex shared full gateway | all | E5 pinned | v7-e5-pinned-standard.json | 40 | 120 | 120 |
| E8 1000 | all | codemode | next-e8-codex-heavy.json | 10 | 30 | 30 |
| E8 1000 | all | host | next-e8-codex-heavy.json | 10 | 30 | 30 |
| E8 1000 | all | raw | next-e8-codex-raw-heavy.json | 10 | 30 | 30 |
| E8 5000 | all | codemode | next-e8-codex-heavy-large.json | 10 | 29 | 30 |
| E8 5000 | all | host | next-e8-codex-heavy-large.json | 10 | 30 | 30 |
| E8 5000 | all | raw | next-e8-codex-raw-heavy-large.json | 10 | 15 | 30 |
| Splice 0.2 | all | direct | Splice archive rs6zd6dc2ryj receipt-rows.csv | 5 | 15 | 15 |
| Splice 0.2 | all | code | Splice archive rs6zd6dc2ryj receipt-rows.csv | 5 | 15 | 15 |
| Splice 0.2 | all | fixed | Splice archive rs6zd6dc2ryj receipt-rows.csv | 5 | 15 | 15 |
| Splice 0.2 | all | index | Splice archive rs6zd6dc2ryj receipt-rows.csv | 5 | 15 | 15 |
| Splice 0.2 | all | direct_final | Splice archive rs6zd6dc2ryj receipt-rows.csv | 5 | 15 | 15 |
| Splice 0.2 | all | final | Splice archive rs6zd6dc2ryj receipt-rows.csv | 5 | 15 | 15 |

| commit | arm | correct | attempts | voiceover_failed | other_failed |
| --- | --- | --- | --- | --- | --- |
| aaefcb0e6 | claude | 63 | 66 | 3 | 0 |
| aaefcb0e6 | claude+code | 63 | 66 | 3 | 0 |
| 3d5073c39 | claude | 62 | 66 | 3 | 1 |
| 3d5073c39 | claude+code | 62 | 66 | 3 | 1 |
| 36a6e76ad | claude | 64 | 67 | 3 | 0 |
| 36a6e76ad | claude+code | 64 | 67 | 3 | 0 |
| 18c700ad2 | claude | 63 | 66 | 3 | 0 |
| 18c700ad2 | claude+code | 64 | 67 | 3 | 0 |

## Paired effects

| study | trial | control | metric | n | W | p_exact | sign_p_exact | median_difference | geometric_ratio | ci_low | ci_high |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Claude shared | Gateway | Direct MCP | input | 38 | 132 | 0.000319503800711 | 0.0138529652613 | -7228.5 | 0.747443932533 | 0.634790489931 | 0.855951205649 |
| Claude shared | Gateway | Direct MCP | uncached | 38 | 24 | 5.52972778678e-09 | 6.03853550274e-07 | -2179 | 0.592707336259 | 0.490019126635 | 0.704901369673 |
| Claude shared | Gateway | Direct MCP | output | 38 | 275 | 0.169032067155 | 0.0138529652613 | 97.5 | 1.10785231447 | 0.962957001364 | 1.25766163551 |
| Claude shared | Gateway | Direct MCP | wall | 38 | 0 | 7.27595761418e-12 | 7.27595761418e-12 | -24.15 | 0.325354139964 | 0.305646901056 | 0.347640188851 |
| Claude shared | Gateway | Direct MCP | mcp_calls | 38 | 175.5 | 0.147272044793 | 0.473129659891 | 0 | 0.894547948821 | 0.703939192617 | 1.10605160765 |
| Codex shared | v7 | Native host | input | 38 | 1 | 1.45519152284e-11 | 2.83762346953e-10 | -40601.5 | 0.505313424507 | 0.457851293683 | 0.558613127593 |
| Codex shared | v7 | Native host | uncached | 38 | 50 | 2.28217686526e-07 | 6.03853550274e-07 | -6255.5 | 0.589313366489 | 0.489775590287 | 0.706309336132 |
| Codex shared | v7 | Native host | output | 38 | 152.5 | 0.00111597311479 | 0.0138529652613 | -39 | 0.861023390148 | 0.785855655275 | 0.94073362655 |
| Codex shared | v7 | Native host | wall | 38 | 21 | 3.25235305354e-09 | 5.39876054972e-09 | -5.4 | 0.703502760746 | 0.653156510409 | 0.75799724895 |
| Codex shared | v7 | Native host | mcp_calls | 38 | 42 | 5.81666827202e-05 | 0.00371916592121 | -1 | 0.706653003065 | 0.587165753875 | 0.84754161779 |
| Codex shared | v7 | Native host | requests | 38 | 0 | 9.31322574615e-10 | 9.31322574615e-10 | -1 | 0.724241348526 | 0.675933833225 | 0.77482006424 |
| Codex shared | E5 pinned | Native host | input | 38 | 4 | 5.09317032993e-11 | 5.39876054972e-09 | -32446 | 0.614555285202 | 0.549510786856 | 0.683000161088 |
| Codex shared | E5 pinned | Native host | uncached | 38 | 141 | 0.000567902352486 | 0.00509764329763 | -5826.5 | 0.717747195393 | 0.575146669896 | 0.899566650201 |
| Codex shared | E5 pinned | Native host | output | 38 | 358 | 0.860614337034 | 0.627102570157 | -2.5 | 1.02596175375 | 0.9600795924 | 1.09914626486 |
| Codex shared | E5 pinned | Native host | wall | 38 | 266.5 | 0.133541661351 | 0.255875079543 | -0.5 | 0.943915671319 | 0.879870615837 | 1.01489072284 |
| Codex shared | E5 pinned | Native host | mcp_calls | 38 | 139 | 0.537294268608 | 1 | 0 | 0.998565475821 | 0.82033703882 | 1.20470255013 |
| Codex shared | E5 pinned | Native host | requests | 38 | 27.5 | 0.0171356201172 | 0.0127258300781 | 0 | 0.923572612411 | 0.872148078558 | 0.975321322664 |
| E8 1000 | codemode | host | mcp_calls | 10 | 0 | 0.0625 | 0.0625 | -3 | 0.611849470528 | 0.43903408433 | 0.835462829826 |
| E8 1000 | codemode | host | requests | 10 | 13.5 | 0.609375 | 0.7265625 | -1 | 0.855103239299 | 0.687280154845 | 1.0887805497 |
| E8 1000 | codemode | host | input | 10 | 13 | 0.16015625 | 0.75390625 | -39245 | 0.625780034885 | 0.412828034058 | 0.959665828103 |
| E8 1000 | codemode | host | fresh_after_first | 10 | 10 | 0.083984375 | 0.34375 | -13781.5 | 0.32328709364 | 0.132380137803 | 0.796409738891 |
| E8 1000 | codemode | host | uncached | 10 | 11 | 0.10546875 | 0.34375 | -10784 | 0.533864799254 | 0.29272128418 | 0.98678591867 |
| E8 1000 | codemode | host | wall | 10 | 19 | 0.431640625 | 0.75390625 | 1.05 | 1.05970133732 | 0.941018422846 | 1.19558726133 |
| E8 1000 | codemode | host | cost_low | 10 | 11 | 0.10546875 | 0.34375 | -0.024323 | 0.634643047755 | 0.398400626739 | 1.01685964831 |
| E8 1000 | codemode | host | cost_high | 10 | 11 | 0.10546875 | 0.34375 | -0.024323 | 0.634643047755 | 0.398400626739 | 1.01685964831 |
| E8 5000 | codemode | host | mcp_calls | 10 | 0 | 0.001953125 | 0.001953125 | -27 | 0.135243763126 | 0.0933915217033 | 0.18662983637 |
| E8 5000 | codemode | host | requests | 10 | 9.5 | 0.1484375 | 0.5078125 | -1.5 | 0.779611968183 | 0.626604846745 | 0.981473318085 |
| E8 5000 | codemode | host | input | 10 | 7 | 0.037109375 | 0.34375 | -40888.5 | 0.558762302825 | 0.394459003738 | 0.802742368642 |
| E8 5000 | codemode | host | fresh_after_first | 10 | 3 | 0.009765625 | 0.109375 | -8136 | 0.312078275022 | 0.176558541208 | 0.547917408193 |
| E8 5000 | codemode | host | uncached | 10 | 3 | 0.009765625 | 0.109375 | -8300 | 0.41197599688 | 0.265203195076 | 0.632200560858 |
| E8 5000 | codemode | host | wall | 10 | 10 | 0.083984375 | 0.34375 | -4.3 | 0.873070186248 | 0.778240936242 | 0.975258741911 |
| E8 5000 | codemode | host | cost_low | 10 | 3 | 0.009765625 | 0.109375 | -0.021238 | 0.529680190398 | 0.390628929672 | 0.717261912753 |
| E8 5000 | codemode | host | cost_high | 10 | 3 | 0.009765625 | 0.109375 | -0.021238 | 0.529680190398 | 0.390628929672 | 0.717261912753 |
| Splice 0.2 | code | direct | turns | 5 | 0 | 0.0625 | 0.0625 | -10 | 0.514979325027 | 0.4321446522 | 0.613691975256 |
| Splice 0.2 | code | direct | splice_calls | 5 | 0 | 0.0625 | 0.0625 | -10 | 0.36547880399 | 0.276652572031 | 0.469543468669 |
| Splice 0.2 | code | direct | duration_s | 5 | 3 | 0.3125 | 0.375 | -2.8 | 0.840460529621 | 0.690041980002 | 1.02366801198 |
| Splice 0.2 | code | direct | cost_usd | 5 | 5 | 0.625 | 1 | 0.0262558 | 1.05996225622 | 0.897282449567 | 1.27498132511 |
| Splice 0.2 | fixed | direct | turns | 5 | 0 | 0.0625 | 0.0625 | -8 | 0.513170036789 | 0.46840802215 | 0.563975333549 |
| Splice 0.2 | fixed | direct | splice_calls | 5 | 0 | 0.0625 | 0.0625 | -8 | 0.366078444302 | 0.322830012385 | 0.430537178942 |
| Splice 0.2 | fixed | direct | duration_s | 5 | 2 | 0.1875 | 0.375 | -10 | 0.839208436861 | 0.738750217527 | 0.981773122256 |
| Splice 0.2 | fixed | direct | cost_usd | 5 | 4 | 0.4375 | 0.375 | 0.026889 | 1.03972495884 | 0.944507890958 | 1.11563874602 |
| Splice 0.2 | index | direct | turns | 5 | 0 | 0.0625 | 0.0625 | -10 | 0.500384593083 | 0.439576755231 | 0.569604143109 |
| Splice 0.2 | index | direct | splice_calls | 5 | 0 | 0.0625 | 0.0625 | -10 | 0.345610087419 | 0.275098245703 | 0.428362637525 |
| Splice 0.2 | index | direct | duration_s | 5 | 1 | 0.125 | 0.375 | -5.3 | 0.771918330839 | 0.644417115821 | 0.921509908848 |
| Splice 0.2 | index | direct | cost_usd | 5 | 4 | 0.4375 | 1 | -0.0192324 | 0.923949387562 | 0.811309903451 | 1.02890417597 |
| Splice 0.2 | final | direct_final | turns | 5 | 0 | 0.0625 | 0.0625 | -9 | 0.517154780682 | 0.419884284904 | 0.603726227839 |
| Splice 0.2 | final | direct_final | splice_calls | 5 | 0 | 0.0625 | 0.0625 | -9 | 0.367801029178 | 0.255959063885 | 0.478097870335 |
| Splice 0.2 | final | direct_final | duration_s | 5 | 2 | 0.1875 | 0.375 | -6.4 | 0.81414469383 | 0.638445226609 | 0.973295508637 |
| Splice 0.2 | final | direct_final | cost_usd | 5 | 0 | 0.0625 | 0.0625 | -0.0195692 | 0.86591045069 | 0.751636821778 | 0.963955996189 |
| Splice 0.4 aaefcb0e6 | claude+code | claude | calls | 21 | 3 | 4.76837158203e-06 | 0.000221252441406 | -4 | 0.565390980457 | 0.478393564218 | 0.67232131062 |
| Splice 0.4 aaefcb0e6 | claude+code | claude | wall_s | 21 | 113 | 0.945744514465 | 0.663623809814 | -1 | 0.976067018906 | 0.882831314024 | 1.07602092918 |
| Splice 0.4 aaefcb0e6 | claude+code | claude | tokens | 21 | 57 | 0.0420799255371 | 0.0783538818359 | -48114 | 0.843047914483 | 0.728262634182 | 0.983171114863 |
| Splice 0.4 3d5073c39 | claude+code | claude | calls | 21 | 3 | 7.62939453125e-06 | 0.000402450561523 | -4 | 0.549099544989 | 0.454788625827 | 0.661235030966 |
| Splice 0.4 3d5073c39 | claude+code | claude | wall_s | 21 | 80.5 | 0.232351303101 | 0.189247131348 | -3.1 | 0.930738491831 | 0.825845527758 | 1.05152136914 |
| Splice 0.4 3d5073c39 | claude+code | claude | tokens | 21 | 49 | 0.0194730758667 | 0.0783538818359 | -53225 | 0.804507785501 | 0.679110254975 | 0.949979298271 |
| Splice 0.4 36a6e76ad | claude+code | claude | calls | 20 | 6 | 2.28881835938e-05 | 0.00257682800293 | -5 | 0.575184979778 | 0.471990503965 | 0.696961898746 |
| Splice 0.4 36a6e76ad | claude+code | claude | wall_s | 20 | 91 | 0.621513366699 | 0.823802947998 | 1.25 | 1.0190704557 | 0.892885539899 | 1.16077035491 |
| Splice 0.4 36a6e76ad | claude+code | claude | tokens | 20 | 61 | 0.105398178101 | 0.11531829834 | -28667 | 0.864842982226 | 0.722807117777 | 1.02228640656 |
| Splice 0.4 18c700ad2 | claude+code | claude | calls | 21 | 1.5 | 2.86102294922e-06 | 2.09808349609e-05 | -5 | 0.527336069875 | 0.450581795811 | 0.61734508851 |
| Splice 0.4 18c700ad2 | claude+code | claude | wall_s | 21 | 83 | 0.268447875977 | 0.383310317993 | -2.4 | 0.92741724469 | 0.828720608156 | 1.04225597141 |
| Splice 0.4 18c700ad2 | claude+code | claude | tokens | 21 | 33 | 0.00285720825195 | 0.0266036987305 | -81571 | 0.793089012449 | 0.692603577939 | 0.916164075008 |

## Execute counts

| arm | receipt | executes | discovery | probe | work | errors | discovery_fraction | probe_fraction | error_fraction | recovered | recovery_fraction | feedback_markers |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Claude gateway | agent-efficiency-claude-final.json | 321 | 97 | 3 | 221 | 7 | 0.302180685358 | 0.00934579439252 | 0.0218068535826 | 7 | 1 | 0 |
| E5 pinned | v7-e5-pinned-standard.json | 408 | 140 | 109 | 159 | 9 | 0.343137254902 | 0.267156862745 | 0.0220588235294 | 9 | 1 | 0 |
| v7 | v7-standard.json | 299 | 33 | 52 | 214 | 13 | 0.110367892977 | 0.173913043478 | 0.0434782608696 | 13 | 1 | 0 |

## Check counts

| suite | source | filter | correct | count |
| --- | --- | --- | --- | --- |
| L1 | l1.json | all check objects | 13 | 15 |
| L2 | l2.json | all check objects | 17 | 18 |
| Native | aggregation-guard-release.json | local.cases |  | 158 |
| Hardened ARM | aggregation-guard-release.json | local.hardened_arm |  | 158 |
| Live smoke | release-gate-wk2_fhuq/smoke.json | all receipt rows | 8 | 8 |
| Live smoke | release-gate-9fram81o/smoke.json | all receipt rows | 8 | 8 |
| Live smoke | release-gate-oo1xzdus/smoke.json | all receipt rows | 2 | 2 |

[Privacy audit](PRIVACY.md)

## H. Wall-time decomposition

All comparisons use the same 38 shared tasks and three receipt rows per arm and task as A and B. The package preserves the derived timing fields with the task, arm and repeat in each receipt. Rows tagged as warm-ups are outside the receipts. Claude tool intervals join timestamped `tool_use` and `tool_result` events on tool-use ID and merge overlaps within each attempt. These are client-observed intervals that include any dispatch and receipt overhead between the events. The completion event supplies `duration_ms`, `duration_api_ms`, `time_to_request_ms` and `num_turns`. The process-launch timestamp, absolute first model-request timestamp, and MCP initialization and listing timestamps are **NOT FOUND**. ISO timestamps identify first and last assistant events, but neither can be aligned to process launch from the available data. The CLI-relative proxy subtracts the recorded request-offset field from CLI duration, subtracts the union of all tool intervals, then adds back the MCP interval union. The separate value that retains client tools is also tabulated. Pure model time is **NOT FOUND**. The residual can include other client overhead, and API duration is presented as a separate CLI-reported field. For Codex v7 and W2 host, start, item, turn and completion events lack wall timestamps. Process-to-first-request, MCP time and residual model time are **NOT FOUND** for both arms. The receipt's request-accounting list and outer turn lifecycle supply counts only.

| Client | Arm | Metric | Tasks | Median of task medians |
| --- | --- | --- | --- | --- |
| Claude | Gateway | Harness wall (s) | 38 | 11.25 |
| Claude | Gateway | MCP calls | 38 | 3 |
| Claude | Gateway | Client tool calls | 38 | 1 |
| Claude | Gateway | CLI duration (s) | 38 | 10.0825 |
| Claude | Gateway | Harness wall minus CLI duration (s) | 38 | 1.153 |
| Claude | Gateway | CLI time_to_request_ms (s) | 38 | 0.2365 |
| Claude | Gateway | MCP tool interval union (s) | 38 | 0.295 |
| Claude | Gateway | Client tool interval union (s) | 38 | 0.01 |
| Claude | Gateway | CLI-reported API duration (s) | 38 | 9.552 |
| Claude | Gateway | CLI post-request residual outside tool intervals (s) | 38 | 9.5315 |
| Claude | Gateway | CLI post-request residual plus MCP intervals (s) | 38 | 9.853 |
| Claude | Gateway | CLI duration minus time_to_request_ms (s) | 38 | 9.863 |
| Claude | Gateway | First-to-last assistant event span (s) | 38 | 8.265 |
| Claude | Gateway | Assistant turns (CLI num_turns) | 38 | 5 |
| Claude | Gateway | ToolSearch calls | 38 | 1 |
| Claude | Direct MCP | Harness wall (s) | 38 | 35.15 |
| Claude | Direct MCP | MCP calls | 38 | 3 |
| Claude | Direct MCP | Client tool calls | 38 | 1 |
| Claude | Direct MCP | CLI duration (s) | 38 | 8.7575 |
| Claude | Direct MCP | Harness wall minus CLI duration (s) | 38 | 26.4785 |
| Claude | Direct MCP | CLI time_to_request_ms (s) | 38 | 0.0445 |
| Claude | Direct MCP | MCP tool interval union (s) | 38 | 0.2605 |
| Claude | Direct MCP | Client tool interval union (s) | 38 | 0.011 |
| Claude | Direct MCP | CLI-reported API duration (s) | 38 | 8.3705 |
| Claude | Direct MCP | CLI post-request residual outside tool intervals (s) | 38 | 8.3555 |
| Claude | Direct MCP | CLI post-request residual plus MCP intervals (s) | 38 | 8.5875 |
| Claude | Direct MCP | CLI duration minus time_to_request_ms (s) | 38 | 8.5995 |
| Claude | Direct MCP | First-to-last assistant event span (s) | 38 | 6.8755 |
| Claude | Direct MCP | Assistant turns (CLI num_turns) | 38 | 5 |
| Claude | Direct MCP | ToolSearch calls | 38 | 1 |
| Codex | v7 | Harness wall (s) | 38 | 13.6 |
| Codex | v7 | MCP calls | 38 | 3 |
| Codex | v7 | Client tool calls | 38 | 0 |
| Codex | v7 | Outer turns (turn.completed) | 38 | 1 |
| Codex | v7 | Model requests (accounting rows) | 38 | 4 |
| Codex | W2 host | Harness wall (s) | 38 | 18.8 |
| Codex | W2 host | MCP calls | 38 | 3.5 |
| Codex | W2 host | Client tool calls | 38 | 0 |
| Codex | W2 host | Outer turns (turn.completed) | 38 | 1 |
| Codex | W2 host | Model requests (accounting rows) | 38 | 5 |

For the Claude CLI-relative proxy, medians were 9.8530 s gateway and 8.5875 s direct. The paired gateway/direct ratio was **1.104** (95% task-bootstrap CI 0.999–1.205, n=38, W=225, exact two-sided p=0.0344, median paired difference +1.021 s). The exact process-start-excluded ratio is **NOT FOUND**. [All paired tests](wall-paired.md) · [Per-task medians](wall-task-medians.md)

**Interpretation.** Claude gateway wall time was 11.25 s versus 35.15 s direct, but the harness wall minus recorded CLI duration was 1.153 s versus 26.479 s. The larger direct interval is outside the CLI duration counter and has no measured breakdown by startup, MCP connection/listing or shutdown. Both arms had task medians of three MCP calls, five assistant turns and one ToolSearch, and MCP call intervals occupied less than 0.3 s at the median in each arm. For direct art-budget the harness median was 32.0 s, while the CLI duration median was 5.459 s. The evidence supports an end-to-end wall-time difference for these runs. Its size should not be attributed to faster model execution, faster MCP calls, or the number of connected servers. The historical Codex comparison retained an end-to-end v7/host ratio of 0.704 (95% CI 0.653–0.758) and lacks a timing decomposition.

To reproduce the complete package in a clean output directory, run `uv run analysis/analyze.py --out DIR` and then `uv run analysis/wall_time.py --out DIR` with the analysis dependencies cached.


## I. Correctness uncertainty

The [correctness tables](correctness.md) give pass counts, exact run intervals, the share of tasks with all three runs passing and its exact interval, and paired task discordance. The run intervals ignore within-task clustering. The paired test uses each task once and compares the direction of the difference in its pass counts.

At 5,000 rows per application, all 15 Direct MCP failures are the three repeats of each of `heavy-nudge-1` through `heavy-nudge-5`. Gateway code mode failed once on `heavy-moneybag-2`. **Grader self-tests.** In the source evaluation checkout, `evals/test_tasks.py` directly exercises the standard `mb-bulk-payees` grader with six outputs: one accepted and five known-incorrect outputs expected to be rejected (missing, null, extra, wrong JSON shape, and prose). `evals/heavy.py` `self_check()` compares ten heavy expected-answer values (five per application) and two aggregation outputs with fixture expectations. It also checks digest order invariance and fixture/prompt shape. `evals/test_heavy.py` invokes that same self-check for the large profile. These heavy assertions exercise expected-answer construction. The heavy self-check contains zero deliberately incorrect submissions passed to the heavy grader. Runner, classifier, and cost-gate tests exercise other mechanisms. These are source-inspection counts.

Reproduce with `uv run --offline --python 3.12 correctness.py` from the analysis script directory, with dependencies cached.
