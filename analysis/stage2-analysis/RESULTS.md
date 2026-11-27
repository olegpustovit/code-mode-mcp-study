# Stage 2 results

## Confirmatory correctness

**Only Codex with GPT-6.1-Sol against raw direct MCP passed H1.** The gate used all 30 tasks per contrast, 10 each from held-out own apps, GitHub and Stripe, with 90 assigned runs per arm. Differences and bounds below are gateway minus comparator in percentage points. The gate requires a one-sided 95% lower bound strictly above −10 pp.

| Client and comparator | Passes, gateway vs comparator | Wins / losses / ties / unscorable | Mean difference (95% CI), pp | Lower bound, pp | H1 |
| --- | --- | --- | --- | --- | --- |
| Claude Code Opus 5.5 vs direct MCP | 86/90 vs 87/90 | 0 / 1 / 29 / 0 | −1.11 [−3.33, 0.00] | −14.86 | Inconclusive |
| Codex GPT-6.1-Sol vs raw direct MCP | 86/90 vs 84/90 | 1 / 0 / 29 / 0 | +2.22 [0.00, 6.67] | −9.50 | Pass |
| Codex GPT-6.1-Sol vs native code mode | 86/90 vs 87/90 | 0 / 1 / 29 / 0 | −1.11 [−3.33, 0.00] | −14.86 | Inconclusive |

| Confirmatory pack | Claude vs direct | Codex vs raw | Codex vs native |
| --- | --- | --- | --- |
| Held-out own apps | 30/30 vs 30/30 | 30/30 vs 30/30 | 30/30 vs 30/30 |
| GitHub | 27/30 vs 27/30 | 27/30 vs 27/30 | 27/30 vs 27/30 |
| Stripe | 29/30 vs 30/30 | 29/30 vs 27/30 | 29/30 vs 30/30 |

H1 is contrast-wide. The pack rows report observed coverage and passes. [Full correctness estimates](primary-correctness.csv)

## Confirmatory efficiency

**The Codex gateway beat raw direct MCP on both endpoints under the frozen decision rule. H2 and H3 were inconclusive across environments, and H4 was inconclusive against native code mode.** Ratios are geometric means of paired task median ratios, gateway divided by comparator. Tokens count fresh input plus cache writes. Cost uses frozen list prices. Each test used 30 non-tied task pairs, each with three assigned wave pairs. Holm covers the six directional tests.

| Client and comparator | Endpoint | Ratio (95% CI) | Exact p | Holm p | Efficiency win |
| --- | --- | --- | --- | --- | --- |
| Claude vs direct | Tokens | 0.699 [0.549, 0.860] | 0.0035557281225919724 | 0.007111456245183945 | No |
| Claude vs direct | Cost | 0.794 [0.629, 0.965] | 0.09903789963573217 | 0.09903789963573217 | No |
| Codex vs raw | Tokens | 0.406 [0.326, 0.505] | 5.122274160385132e-08 | 2.561137080192566e-07 | Yes |
| Codex vs raw | Cost | 0.462 [0.382, 0.555] | 9.313225746154785e-09 | 5.587935447692871e-08 | Yes |
| Codex vs native | Tokens | 0.561 [0.460, 0.689] | 1.7265789210796356e-05 | 5.179736763238907e-05 | No |
| Codex vs native | Cost | 0.624 [0.537, 0.731] | 1.0399147868156433e-05 | 4.159659147262573e-05 | No |

Claude cost's bootstrap interval fell below 1 while its directional signed-rank p was 0.099. The frozen decision uses the Holm-adjusted test and the correctness gate. Three Codex-versus-raw runs had incomplete usage and were imputed for each endpoint. Both decisions are conditional on the specified incomplete-usage scenarios. [Full efficiency estimates](primary-efficiency.csv) · [Pack-level estimates](per-pack.csv)

## Preregistered sensitivities

| Contrast | Both-pass tokens / cost | Failure-penalty tokens / cost | Adverse usage tokens / cost |
| --- | --- | --- | --- |
| Claude vs direct | 0.694 / 0.783 | 0.703 / 0.791 | 0.699 / 0.794 |
| Codex vs raw | 0.417 / 0.479 | 0.414 / 0.472 | 0.406 / 0.462 |
| Codex vs native | 0.540 / 0.612 | 0.557 / 0.625 | 0.561 / 0.624 |

Both-pass analyses retained 29, 28 and 29 task pairs, respectively. Failure-penalty and adverse usage retained 30 per contrast. Both Codex-versus-raw decisions survived removal of the previously exercised vendor task (29 tasks, 87 runs per arm, bound −9.81 pp, ratios 0.412 and 0.466). Dropping the two artifact writes (28 tasks, 84 runs per arm) left favorable estimated ratios of 0.416 and 0.475 and an inconclusive gate. Its bound of −10.147 pp is the best possible at that denominator. The across-environment H2 and H3 decisions and the H4 decision remained inconclusive in both drop analyses. [Sensitivity correctness](sensitivity-correctness.csv) · [Sensitivity efficiency](sensitivity-efficiency.csv)

## Exploratory build era and per-task detail

The three contrasts each had 60 scheduled GitHub/Stripe wave pairs. The inferred pre-amendment era contributed five matched pairs per contrast, the main observed era contributed 50 each, and the later observed era contributed five for Claude and four for each Codex contrast. There were zero omitted unknown-era pairs and one mixed-build omission per Codex contrast. Stripe had the same version across the three joint eras. Claude's inferred-era token and cost ratios were 1.150 and 1.337, with five assigned pairs. Its two observed eras had ratios below 1 for both endpoints. Codex ratios were below 1 for both endpoints in all three eras and both contrasts. Era estimates can reflect task mix and collection order. [Era denominators](era-coverage.csv) · [Era correctness](era-correctness.csv) · [Era efficiency](era-efficiency.csv) · [Reference means and offsets](era-terms.csv)

Per-task rows include pass counts, unknown outcomes, arm medians and untransformed differences. Task-level rows are descriptive details of their parent analysis and carry its status. [Per-task details](per-task.csv)

## Coverage and reproducibility

| Assignment group | Planned | Selected |
| --- | --- | --- |
| Confirmatory | 450 | 450 |
| Exploratory scale | 300 | 297 |
| Exploratory Sonnet | 240 | 240 |
| Total | 990 | 987 |

Run status logged 989 terminal receipts (329, 330 and 330 by wave). Slot 9 was the wave 1 Codex GPT-6.1-Sol `heavy-nudge-1` task in the exploratory `scale-nudge-5000` pack. The raw arm lacked a terminal receipt. Frozen reconciliation omits all three arms of that block, including the two available terminal receipts. It reported zero exclusions and selected 987 receipts. The 14 pre-amendment pilot assignments belong to a separate run directory and are outside these totals.

The source was commit `ca086ba5f48844ac13628d5be61e53fb6f74f274` on `prereg-amend-upstream`. The v3 checksum index and every indexed file were verified before reconciliation. The repository and bundle copies of the analysis script were byte-identical. The frozen script validated the sealed windows and local Foundry receipts. The run-status log records the fresh Foundry readback verification.

```sh
uv run --no-project --with requests --with cryptography \
  prereg-freeze-v3/evals/stage2_analysis.py prereg-freeze-v3 \
  results/stage2-measured-hints --reviewed-digest \
  cd870af5165cf926894f63839d0128d946322f603b0b002036cbfdb6555645ca \
  > results/stage2-analysis/estimates.json
```

The dependency flags supply the frozen imports and the output is captured from stdout. CSV and Markdown tables render the frozen JSON. The script produced JSON and no figures. [Machine-readable estimates](estimates.json) · [Machine-readable coverage](coverage.json)
