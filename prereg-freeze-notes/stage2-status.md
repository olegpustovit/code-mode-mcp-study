# Stage 2 binding status · 2026-11-25

Local commit `405251e` on `prereg-hardening` in `~/projects/codemode-evals`. No push, agent run, or model call. The three restored Foundry documents matched their recorded SHA-256 digests. The revised protocol is `/tmp/cm/prereg/prereg.md`.

## Bound and seeded

- GitHub has five read and five write tasks. The private `eval-read` fixture contains 18 synthetic issues (11 open, 7 closed), 27 comments, three study labels, and three milestones. The private `eval-write` baseline contains zero issues and zero milestones. The PAT could see exactly those two private repositories. Both MCP surfaces returned the same GitHub identity.
- Stripe has seven read and three write tasks. Twelve tagged test customers were seeded. There are zero tagged products, prices, payment intents or charges. The complete seed specifies six products, 12 prices and 240 deterministic payment intents and charges. Stripe MCP redacts metadata and names even for the synthetic customers, so the Stripe prompts use fixture object IDs for scope. The REST graders use the unredacted synthetic fixture metadata.
- The partial fixture fingerprint is `bf6c7169d4623e2339c2e0c6129562c094625a6711f0c19e5cae32a720e97cdd`. The write baseline fingerprint is `ce07152588465cf1724286699d4f09b7f34bae7d31d724847c67a2b5180e0229`. The permission-limited reseed produced the same counts and fingerprint. Object bindings and availability are in `thirdparty-fixtures.json`.
- The runner supports isolated Claude gateway/direct and Codex gateway/raw/host mounts, exact answer formats, paginated REST oracles, drift checks, durable per-attempt grades and run-local cleanup. It serializes attempts locally to protect both tenants during grading and reset. Ordinary GitHub cleanup closes scratch issues while retaining records. Stripe cleanup removes the one study metadata key and verifies the seed fingerprint. Unexpected state changes stop the runner for inspection.
- The seeded third-party schedule has 180 blocks and 420 planned attempts over three waves, including 120 exploratory Sonnet attempts. The generated schedule interleaves strata. The runner executes each selected client/model cell and wave in its assigned order, with consecutive arms for a task. Cross-cell wave barriers still need to be enforced by the study launch procedure. The manifest SHA-256 is `9ca64f99ca132a10ab0e9752c872e12affe44ba309a513416bd504904fff8b22`.

## Verification

- `uv run --with pytest -m pytest -q evals` passed 44 tests and 104 subtests. All 20 task graders exercised one positive and three negatives each using mocked REST state. The suite includes the pre-existing untracked grader-validation file, which this commit does not include.
- `thirdparty-configs.json` contains all five rendered MCP configurations with environment references only. Live `tools/list` returned 2 gateway, 46 direct GitHub and 9 direct Stripe tools. The paginated gateway catalogue exposed the required GitHub and Stripe operations. Both Stripe MCP surfaces retrieved the same synthetic customer ID with `livemode=false`.
- The third-party setup check passed 13/18 checks. Its five failures were the extra Jira source, three denied Stripe REST read endpoints, and the incomplete Stripe fixture counts. The runner checks setup before spawning a client.

## Remaining before freeze

- Remove `jira_study` from the study workspace source membership and verify the resulting paginated catalogue. The supplied gateway token is the study execution credential.
- Enable these Stripe restricted-key permissions in test mode, then rerun the seeder and setup check.

  | Stripe resource | Read | Write |
  | --- | --- | --- |
  | Products | `product_read` | `product_write` |
  | Prices | `plan_read` | `plan_write` |
  | Payment Intents | `payment_intent_read` | `payment_intent_write` |

  Charges Read already worked. The payment-intent permission failure prevented charge creation. Price Write was confirmed with a non-mutating validation probe. Accounts Read (`connected_account_read`) was denied by the separate account-info probe. Setup parity uses the synthetic customer and does not require Accounts Read.
- Exercise the write operations and resets through each applicable MCP surface on scratch fixtures. Qualify Stripe field visibility for products, prices, payment intents and charges. Finish the separate receipt, pacing, rate-limit, pinned-build, inventory, analysis and independent-review checks in the Stage 2 checklist. Readonly qualification commands below cover model-visible discovery and answer capture, while scratch write/parity and forced-timeout receipts remain separate.

## Reproduction commands

From the study host, without model calls:

```sh
cd ~/projects/codemode-evals
set -a
. ~/projects/researcher/.envrc
set +a
umask 077
uv run evals/seed_thirdparty.py
uv run evals/setup_check.py --pack thirdparty
uv run evals/run.py --pack thirdparty --dry-config > /tmp/cm/prereg/thirdparty-configs.json
uv run evals/thirdparty_waves.py --out /tmp/cm/prereg/thirdparty-waves.recheck.json
cmp /tmp/cm/prereg/thirdparty-waves.json /tmp/cm/prereg/thirdparty-waves.recheck.json
uv run --with pytest -m pytest -q evals
```

After the setup passes and the exact model slugs are pinned, the following commands make model calls. Supply the three pinned IDs and the single-model Codex direct catalogue via the named environment variables. Each command uses distinct readonly qualification prompts.

```sh
uv run evals/run.py --pack thirdparty --qualification --client claude --study-cell claude-opus-5.5 --model "${STUDY_OPUS_MODEL:?}" --jobs 1 --out /tmp/cm/prereg/qualify-opus.json
uv run evals/run.py --pack thirdparty --qualification --client claude --study-cell claude-sonnet-5.5 --model "${STUDY_SONNET_MODEL:?}" --jobs 1 --out /tmp/cm/prereg/qualify-sonnet.json
uv run evals/run.py --pack thirdparty --qualification --client codex --study-cell codex-gpt-6.1-sol --model "${STUDY_CODEX_MODEL:?}" --raw-model-catalog "${STUDY_CODEX_DIRECT_CATALOG:?}" --jobs 1 --out /tmp/cm/prereg/qualify-codex.json
```
