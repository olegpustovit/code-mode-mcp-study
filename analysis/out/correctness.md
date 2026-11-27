# Correctness uncertainty

Run intervals are two-sided 95% Clopper–Pearson intervals on recorded run success. They are descriptive because the binomial interval treats repeated attempts as independent. Task intervals use one binary outcome per task, success on all three attempts, and the same exact interval. They describe the share under a task-level binomial model and do not establish generalization beyond these task packs. The paired test conditions on discordance, counts which arm had more passes out of three, and uses an exact two-sided binomial sign test. If there are no discordant tasks, the table gives p=1 by convention. Neither the intervals nor the tests establish equivalence.

Study A matches gateway rows on the direct task IDs. Study B matches gateway rows on the W2 task IDs and reports the full gateway separately. Study C takes all scored rows at each scale or matches the task-ID app prefix. Study D selects both arms at 33e1f28. Study E selects both agent labels at aaefcb0e6 and counts all six voiceover failures. No correctness result was excluded based on cause.

## Arm counts and intervals

| study | scope | arm | source | run_pass | runs | run_ci_low | run_ci_high | task_all_pass | tasks | task_ci_low | task_ci_high |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | Shared 38 tasks | Gateway code mode | agent-efficiency-claude-final.json | 114 | 114 | 0.968159 | 1 | 38 | 38 | 0.907487 | 1 |
| A | Shared 38 tasks | Direct MCP | agent-efficiency-claude-final.json | 114 | 114 | 0.968159 | 1 | 38 | 38 | 0.907487 | 1 |
| A | Full gateway | Gateway code mode | agent-efficiency-claude-final.json | 120 | 120 | 0.969727 | 1 | 40 | 40 | 0.911903 | 1 |
| A | Gateway-only tasks | Gateway code mode | agent-efficiency-claude-final.json | 6 | 6 | 0.540742 | 1 | 2 | 2 | 0.158114 | 1 |
| B | Shared 38 tasks | Gateway code mode | v7-standard.json | 113 | 114 | 0.952095 | 0.999778 | 37 | 38 | 0.861901 | 0.999334 |
| B | Shared 38 tasks | Client code mode | next-w2-codex-standard.json | 114 | 114 | 0.968159 | 1 | 38 | 38 | 0.907487 | 1 |
| B | Full gateway | Gateway code mode | v7-standard.json | 119 | 120 | 0.954444 | 0.999789 | 39 | 40 | 0.868414 | 0.999367 |
| B | Pinned E5 shared 38 tasks | Gateway code mode | v7-e5-pinned-standard.json | 114 | 114 | 0.968159 | 1 | 38 | 38 | 0.907487 | 1 |
| B | Pinned E5 shared 38 tasks | Client code mode | next-w2-codex-standard.json | 114 | 114 | 0.968159 | 1 | 38 | 38 | 0.907487 | 1 |
| B | Pinned E5 full gateway | Gateway code mode | v7-e5-pinned-standard.json | 120 | 120 | 0.969727 | 1 | 40 | 40 | 0.911903 | 1 |
| C | 1,000 all apps | Gateway code mode | next-e8-codex-heavy.json | 30 | 30 | 0.884297 | 1 | 10 | 10 | 0.691503 | 1 |
| C | 1,000 all apps | Client code mode | next-e8-codex-heavy.json | 30 | 30 | 0.884297 | 1 | 10 | 10 | 0.691503 | 1 |
| C | 1,000 all apps | Direct MCP | next-e8-codex-raw-heavy.json | 30 | 30 | 0.884297 | 1 | 10 | 10 | 0.691503 | 1 |
| C | 1,000 Moneybag | Gateway code mode | next-e8-codex-heavy.json | 15 | 15 | 0.781981 | 1 | 5 | 5 | 0.478176 | 1 |
| C | 1,000 Moneybag | Client code mode | next-e8-codex-heavy.json | 15 | 15 | 0.781981 | 1 | 5 | 5 | 0.478176 | 1 |
| C | 1,000 Moneybag | Direct MCP | next-e8-codex-raw-heavy.json | 15 | 15 | 0.781981 | 1 | 5 | 5 | 0.478176 | 1 |
| C | 1,000 Nudge | Gateway code mode | next-e8-codex-heavy.json | 15 | 15 | 0.781981 | 1 | 5 | 5 | 0.478176 | 1 |
| C | 1,000 Nudge | Client code mode | next-e8-codex-heavy.json | 15 | 15 | 0.781981 | 1 | 5 | 5 | 0.478176 | 1 |
| C | 1,000 Nudge | Direct MCP | next-e8-codex-raw-heavy.json | 15 | 15 | 0.781981 | 1 | 5 | 5 | 0.478176 | 1 |
| C | 5,000 all apps | Gateway code mode | next-e8-codex-heavy-large.json | 29 | 30 | 0.827831 | 0.999156 | 9 | 10 | 0.554984 | 0.997471 |
| C | 5,000 all apps | Client code mode | next-e8-codex-heavy-large.json | 30 | 30 | 0.884297 | 1 | 10 | 10 | 0.691503 | 1 |
| C | 5,000 all apps | Direct MCP | next-e8-codex-raw-heavy-large.json | 15 | 30 | 0.31297 | 0.68703 | 5 | 10 | 0.187086 | 0.812914 |
| C | 5,000 Moneybag | Gateway code mode | next-e8-codex-heavy-large.json | 14 | 15 | 0.680515 | 0.998314 | 4 | 5 | 0.283582 | 0.994949 |
| C | 5,000 Moneybag | Client code mode | next-e8-codex-heavy-large.json | 15 | 15 | 0.781981 | 1 | 5 | 5 | 0.478176 | 1 |
| C | 5,000 Moneybag | Direct MCP | next-e8-codex-raw-heavy-large.json | 15 | 15 | 0.781981 | 1 | 5 | 5 | 0.478176 | 1 |
| C | 5,000 Nudge | Gateway code mode | next-e8-codex-heavy-large.json | 15 | 15 | 0.781981 | 1 | 5 | 5 | 0.478176 | 1 |
| C | 5,000 Nudge | Client code mode | next-e8-codex-heavy-large.json | 15 | 15 | 0.781981 | 1 | 5 | 5 | 0.478176 | 1 |
| C | 5,000 Nudge | Direct MCP | next-e8-codex-raw-heavy-large.json | 0 | 15 | 0 | 0.218019 | 0 | 5 | 0 | 0.521824 |
| D | Final 33e1f28 | Code mode | receipt-rows.csv | 15 | 15 | 0.781981 | 1 | 5 | 5 | 0.478176 | 1 |
| D | Final 33e1f28 | Direct MCP | receipt-rows.csv | 15 | 15 | 0.781981 | 1 | 5 | 5 | 0.478176 | 1 |
| E | Final aaefcb0e6 | Code mode | results.tsv | 63 | 66 | 0.872857 | 0.990526 | 21 | 22 | 0.771556 | 0.99885 |
| E | Final aaefcb0e6 | Direct MCP | results.tsv | 63 | 66 | 0.872857 | 0.990526 | 21 | 22 | 0.771556 | 0.99885 |

## Paired task discordance

| study | scope | arm_a | arm_b | a_more | b_more | tied | exact_p |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | Shared 38 tasks | Gateway code mode | Direct MCP | 0 | 0 | 38 | 1 |
| B | Shared 38 tasks | Gateway code mode | Client code mode | 0 | 1 | 37 | 1 |
| B | Pinned E5 shared 38 tasks | Gateway code mode | Client code mode | 0 | 0 | 38 | 1 |
| C | 1,000 all apps | Gateway code mode | Client code mode | 0 | 0 | 10 | 1 |
| C | 1,000 all apps | Gateway code mode | Direct MCP | 0 | 0 | 10 | 1 |
| C | 1,000 all apps | Client code mode | Direct MCP | 0 | 0 | 10 | 1 |
| C | 1,000 Moneybag | Gateway code mode | Client code mode | 0 | 0 | 5 | 1 |
| C | 1,000 Moneybag | Gateway code mode | Direct MCP | 0 | 0 | 5 | 1 |
| C | 1,000 Moneybag | Client code mode | Direct MCP | 0 | 0 | 5 | 1 |
| C | 1,000 Nudge | Gateway code mode | Client code mode | 0 | 0 | 5 | 1 |
| C | 1,000 Nudge | Gateway code mode | Direct MCP | 0 | 0 | 5 | 1 |
| C | 1,000 Nudge | Client code mode | Direct MCP | 0 | 0 | 5 | 1 |
| C | 5,000 all apps | Gateway code mode | Client code mode | 0 | 1 | 9 | 1 |
| C | 5,000 all apps | Gateway code mode | Direct MCP | 5 | 1 | 4 | 0.21875 |
| C | 5,000 all apps | Client code mode | Direct MCP | 5 | 0 | 5 | 0.0625 |
| C | 5,000 Moneybag | Gateway code mode | Client code mode | 0 | 1 | 4 | 1 |
| C | 5,000 Moneybag | Gateway code mode | Direct MCP | 0 | 1 | 4 | 1 |
| C | 5,000 Moneybag | Client code mode | Direct MCP | 0 | 0 | 5 | 1 |
| C | 5,000 Nudge | Gateway code mode | Client code mode | 0 | 0 | 5 | 1 |
| C | 5,000 Nudge | Gateway code mode | Direct MCP | 5 | 0 | 0 | 0.0625 |
| C | 5,000 Nudge | Client code mode | Direct MCP | 5 | 0 | 0 | 0.0625 |
| D | Final 33e1f28 | Code mode | Direct MCP | 0 | 0 | 5 | 1 |
| E | Final aaefcb0e6 | Code mode | Direct MCP | 0 | 0 | 22 | 1 |

## Failed tasks at 5,000 rows per application

| arm | task | failed_runs |
| --- | --- | --- |
| Gateway code mode | heavy-moneybag-2 | 1 |
| Direct MCP | heavy-nudge-1 | 3 |
| Direct MCP | heavy-nudge-2 | 3 |
| Direct MCP | heavy-nudge-3 | 3 |
| Direct MCP | heavy-nudge-4 | 3 |
| Direct MCP | heavy-nudge-5 | 3 |

**Grader self-tests.** In the source evaluation checkout, `evals/test_tasks.py` directly exercises the standard `mb-bulk-payees` grader with six outputs: one accepted and five known-incorrect outputs expected to be rejected (missing, null, extra, wrong JSON shape, and prose). `evals/heavy.py` `self_check()` compares ten heavy expected-answer values (five per application) and two aggregation outputs with fixture expectations. It also checks digest order invariance and fixture/prompt shape. `evals/test_heavy.py` invokes that same self-check for the large profile. These heavy assertions exercise expected-answer construction. The heavy self-check contains zero deliberately incorrect submissions passed to the heavy grader. Runner, classifier, and cost-gate tests exercise other mechanisms. These are source-inspection counts.
