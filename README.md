# Code mode and direct MCP tool calls

## Paper and tested sources

This package supports the journal manuscript "Code Mode versus Direct Tool Calls for MCP Agents: Token Use, Cost and Task Success in Two Agent Clients" (manuscript for Future Internet). The paper's tables of correctness, resource ratios, results per application group and sensitivities come from `results/stage2-analysis/`.

Appendix A of the paper shows display IDs. In this package, the ten tasks from the author's applications carry the prefix `heldout-`, and the ten data-size reads use IDs `heavy-moneybag-1..5` and `heavy-nudge-1..5`. The task definitions are in the frozen `prereg-freeze-v3/evals/` directory and in `evals/`.

The tested sources are released separately at the exact versions used in the measured runs:

| Component | Release |
| --- | --- |
| Gateway (code mode) | [codemode `study-f28d3b2`](https://github.com/olegpustovit/codemode/releases/tag/study-f28d3b2) |
| Expense ledger (Moneybag) | [moneybag `study-7cfac31`](https://github.com/olegpustovit/moneybag/releases/tag/study-7cfac31) |
| Document store (Artifacts) | [artifacts-study-snapshot releases](https://github.com/olegpustovit/artifacts-study-snapshot/releases) (three deployed versions with identical MCP code) |
| Issue tracker (Nudge) | [nudge-study-snapshot releases](https://github.com/olegpustovit/nudge-study-snapshot/releases) |

The Artifacts and Nudge snapshots remove deployment scripts and replace personal or infrastructure values with reserved example values; each snapshot's `SNAPSHOT.md` lists every changed file with its original SHA-256.

## Main runs

The main runs compare a gateway exposing code mode with direct MCP in Claude Code and with direct MCP and built-in code mode in Codex. The comparison covers 30 tasks, with 10 each from the author's applications, GitHub, and Stripe test mode. Each task has three repetitions per interface. The package also includes exploratory data-size runs and Sonnet runs.

From the package root, use an installed Python runtime available to uv:

```sh
uv run --offline analysis/recompute_stage2.py
```

Pass an output directory as the sole argument to generate an independent copy. The command normalizes the exported usage counters using frozen list prices, applies the frozen analysis to the 987 selected receipts, and regenerates `estimates.json` and the 20 CSV and Markdown tables. The release includes `coverage.json` and `RESULTS.md` as reference summaries.

| Path | Contents |
| --- | --- |
| `results/stage2-measured-hints/` | 989 sanitized terminal receipts, selection flags, the incomplete block reason, the scheduled assignments, and upstream build metadata. Slot 9 had no raw terminal receipt. Its two existing receipts are marked out of analysis with the same block-level reason. |
| `results/stage2-analysis/` | Estimates and tables for the main runs, preregistered sensitivity analyses, and exploratory upstream-build analyses. |
| `analysis/` | `recompute_stage2.py` reproduces the main results. [`exploratory/`](analysis/exploratory/SUMMARY.md) contains reproducible descriptive results for the data-size runs and Sonnet runs. |
| `evals/` | Study runner, candidate gateway launcher, sandbox setup and seed code, task definitions and graders, and the original estimate and pricing functions. |
| `prereg-freeze-v3/` | Privacy export of the final freeze with the original checksum index. Earlier privacy exports are in `prereg-freeze/` and `prereg-freeze-v2/`. |
| `prereg-freeze-notes/` | Deviation and recheck notes, provenance, and a file-level export log. |
| `PRIVACY.md` | Field handling, scan commands, and scan results. |

### How the freeze maps to the paper

The original plan defines the assignments, grading and the correctness and efficiency gates. The v2 deviation restarts measurement after learned hints were found and retains the 14 completed original assignments as pilot evidence outside the measured set. The v3 amendment preserves the v2 design and applies revised GitHub and Stripe build checks from slot 58. The paper reports correctness and efficiency for the main runs from the restarted set and treats build-era results as exploratory. See [freeze provenance](prereg-freeze-notes/PROVENANCE.md).

### Fresh sandboxes

The live code expects isolated own-app services, dedicated GitHub repositories named `eval-read` and `eval-write` under `STUDY_GITHUB_OWNER`, and a Stripe test sandbox. Set the own-app MCP endpoints via `EVAL_ARTIFACTS_ENDPOINT`, `EVAL_MONEYBAG_ENDPOINT` and `EVAL_NUDGE_ENDPOINT`. Supply the gateway endpoint via `CODEMODE_EVAL_ENDPOINT`, own-app access via an external `EVAL_TOKEN_DIR`, and GitHub and Stripe access via the process environment. Candidate binaries are external inputs, located via `STUDY_CANDIDATE_DIR`, with PostgreSQL selected by `POSTGRES_BINDIR`.

Use `evals/seed_thirdparty.py` with `STUDY_FIXTURE_MANIFEST` pointing outside the package. A live run requires a newly indexed and independently reviewed bundle with the fresh fixture receipt, sandbox-specific exclusion bindings, client and candidate pins, and the recorded surface checks. The source runner retains those checks. The historical checksum indexes cannot arm a fresh live run from these privacy exports. No live rerun was performed for this release.

## Earlier exploratory studies (not reported in the paper)

Recompute the historical results from the package root with uv and Python 3.12.

```sh
uv run --python 3.12 analysis/analyze.py
uv run --python 3.12 analysis/wall_time.py
uv run --python 3.12 analysis/figures.py
```

Each script accepts `--out DIR`. Pass the same fresh directory to all three for an independent comparison with `analysis/out`. uv may download pinned dependencies on the first run. The calculations require no credentials, model calls, service endpoints, or sibling repositories. On NixOS, make the C++ runtime available to uv's NumPy wheels.

Compared with the evaluation checkout, all 30 CSV tables and their 30 Markdown counterparts match byte for byte, as do all 20 figure files, the figure notes, and the generated output privacy report. Only the results narrative differs. It describes package-relative commands and the derived input fields.

### Archive contents

| Path | Contents |
| --- | --- |
| `tasks/` | Standard and heavy task definitions, graders, fixture generators, sanitized manifests, execute classifier, cost calculations, and pricing. |
| `receipts/` | Eight agent evaluation receipts, L1 and L2 check receipts, the aggregation-guard release receipt, and its three counted smoke receipts. Each applicable row also carries derived timing or execute classifications. |
| `editor/` | 95 Splice archive rows, of which 90 enter the analysis, plus the analysis fields from the archive comparison. The sweep TSV holds 531 rows from the four selected commits. The oracle file records whether each pinned task definition uses an agent-output check. |
| `analysis/out/` | Generated output from the three rerun scripts above, including the results narrative, tables, figures, and figure notes. |

The original run keys and service-generated fixture IDs were replaced or omitted. Fixture IDs in the shipped manifests are illustrative. To run the task code against isolated evaluation services, supply the relevant `EVAL_<APP>_ENDPOINT` variables and an external `EVAL_TOKEN_DIR` with `eval-token` and `eval-sources/<app>`. Heavy seeding additionally checks `EVAL_WORKSPACE_ID` and `EVAL_ACCOUNT_ID` against the service identity. The task code can write to those services. The analysis commands above perform an offline replay.

The package contains derived per-run timing and execute classifications. Raw transcripts can contain credentials, service identifiers, tool programs, and real-account data. Editor media, captured frames and audio, transcript payloads, and real-account records are excluded. The credential challenge prompts and embedded destructive instruction were omitted from the fixtures. Recorded grades for those tasks remain in the receipts.

## Release notes

This release is public at the commit cited in the paper.

Python source is covered by [MIT](LICENSE). Recorded and derived data, figures, manifests, and documentation are covered by [CC BY 4.0](LICENSE-DATA). Author and citation metadata are in [CITATION.cff](CITATION.cff).
