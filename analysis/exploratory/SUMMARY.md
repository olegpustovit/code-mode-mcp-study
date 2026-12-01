# Stage 2 exploratory results

The frozen selector retained **297 of 300 original-model scale runs** and **all 240 Sonnet runs**. Sonnet contributed 120 scale and 120 hosted-task runs. Codex slot 9 in Nudge at 5,000 rows had no terminal raw-direct receipt, so the selector omitted the entire three-arm block. All results are descriptive. No grades changed.

| Model | App | Gateway passes at 1k → 5k | Direct passes at 1k → 5k | Built-in passes at 1k → 5k | Gateway/direct median input ratio at 1k → 5k |
| --- | --- | --- | --- | --- | --- |
| Claude Opus 5.5 | Moneybag | 15/15 → 15/15 | 14/15 → 15/15 | — | 0.151 → 0.262 |
| Claude Opus 5.5 | Nudge | 15/15 → 15/15 | 11/15 → 3/15 | — | 0.023 → 0.528 |
| Claude Sonnet 5.5 | Moneybag | 15/15 → 15/15 | 14/15 → 15/15 | — | 0.296 → 0.327 |
| Claude Sonnet 5.5 | Nudge | 15/15 → 15/15 | 15/15 → 7/15 | — | 0.021 → 0.453 |
| Codex GPT-6.1-Sol | Moneybag | 15/15 → 15/15 | 14/15 → 11/15 | 15/15 → 15/15 | 0.114 → 0.185 |
| Codex GPT-6.1-Sol | Nudge | 15/15 → 14/14 | 8/15 → 0/14 | 15/15 → 14/14 | 0.025 → 0.113 |

The table shows all selected runs at each scale. The [matched-scale results](scale-pairs.csv) pair the same template, model, interface and wave. For Codex direct Nudge the paired pass counts were 7/14 at 1,000 and 0/14 at 5,000.

| Sonnet hosted tasks | Gateway passes | Direct passes | Median input, gateway / direct | Input ratio | Median USD, gateway / direct | Total USD, gateway / direct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GitHub | 28/30 | 29/30 | 6,021.5 / 6,078.5 | 0.991 | $0.0356 / $0.0317 | $1.15 / $1.05 |
| Stripe | 23/30 | 24/30 | 10,205 / 9,368 | 1.089 | $0.0617 / $0.0541 | $1.85 / $7.42 |

Input is fresh plus cache write. Input and cost medians use complete-usage runs, including completed failures. Total observed cost also includes recorded partial usage and is a lower bound where usage is incomplete. Ratios divide arm medians and describe the assigned workload, including failed attempts. [All cell statistics](cells.csv) · [Gateway/comparator input and cost ratios](ratios.csv)

## Failures

| Model | App and scale | Interface | Request limit | Turn limit | Wrong or missing result |
| --- | --- | --- | ---: | ---: | ---: |
| Claude Opus 5.5 | Moneybag 1k | Direct | 0 | 0 | 1 |
| Claude Opus 5.5 | Nudge 1k | Direct | 0 | 4 | 0 |
| Claude Opus 5.5 | Nudge 5k | Direct | 0 | 0 | 12 |
| Claude Sonnet 5.5 | Moneybag 1k | Direct | 0 | 0 | 1 |
| Claude Sonnet 5.5 | Nudge 5k | Direct | 0 | 0 | 8 |
| Claude Sonnet 5.5 | GitHub | Gateway | 0 | 0 | 2 |
| Claude Sonnet 5.5 | GitHub | Direct | 0 | 0 | 1 |
| Claude Sonnet 5.5 | Stripe | Gateway | 0 | 0 | 7 |
| Claude Sonnet 5.5 | Stripe | Direct | 0 | 0 | 6 |
| Codex GPT-6.1-Sol | Moneybag 1k | Direct | 1 | 0 | 0 |
| Codex GPT-6.1-Sol | Moneybag 5k | Direct | 4 | 0 | 0 |
| Codex GPT-6.1-Sol | Nudge 1k | Direct | 7 | 0 | 0 |
| Codex GPT-6.1-Sol | Nudge 5k | Direct | 3 | 0 | 11 |
| **Total** | | | **15** | **4** | **49** |

The scale cells account for **52 failures** (33 wrong or missing results, 15 request caps, four turn caps). Sonnet hosted tasks account for **16 failures** (16 wrong or missing results), for 68 total. “Wrong or missing result” covers failures without the cap signature, including failures of the frozen answer or state checks. Cap labels use the exported usage journal: a failed Codex run with incomplete usage and 30 completed request-accounting entries, or a failed Claude run with complete usage and 30 distinct assistant usage entries. These signatures agree with the archived classifications for this dataset. The export does not contain terminal reason, answer text, grader detail, tool errors, or truncation text. It cannot independently classify timeouts or context overflow. [Failure ledger](failures.csv)

## Direct MCP at 5,000 rows

| Model | Moneybag median usage events | Moneybag cap stops | Nudge median usage events | Nudge cap stops |
| --- | ---: | ---: | ---: | ---: |
| Claude Opus 5.5 | 13 | 0/15 | 5 | 0/15 |
| Claude Sonnet 5.5 | 9 | 0/15 | 6 | 0/15 |
| Codex GPT-6.1-Sol | 8 | 4/15 | 9 | 3/14 |

The public journals count distinct completed request-accounting entries for Codex and distinct assistant usage entries for Claude. These proxy counts do not measure MCP calls or Claude's terminal turn count. Cursor activity, the final tool name, and truncation mentions require the private traces and are omitted. [Mechanism summary](mechanism.csv) · [Per-run usage evidence](mechanism-runs.csv)

From the repository root, reproduce all six CSVs with `uv run --offline analysis/exploratory/analyze.py`. The script reads only `results/stage2-measured-hints/design.json` and `receipts.jsonl`. It checks each receipt against its assignment, respects the released selection flags and uses the exported normalized input and cost fields.
