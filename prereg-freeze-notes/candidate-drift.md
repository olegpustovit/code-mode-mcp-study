# Candidate discovery drift at wave 1, slot 9

PostgreSQL collation changed the order of two GitHub tools on page 3 of the candidate's empty-query search. Using `LC_ALL=C.UTF-8` reproduced the reviewed third-party and own candidate surfaces without changing their pins.

## Field-by-field comparison

The failing equality in `stage2_candidate.fresh` uses `pins.json → candidate_gateway.surfaces["thirdparty-codemode"]`. The top-level `surfaces["thirdparty-codemode"]` describes the hosted gateway and has a different format. The scratch probe imported the reviewed startup and `hint_free_surface`, omitting only the nested surface equality for the diagnostic capture. It retained the binary checksum and health checks and created a new PostgreSQL cluster and gateway each time.

| Field | Frozen | Fresh with `LC_ALL=en_US.UTF-8` |
|---|---|---|
| `search.brief.sha256` | `e15b132513f8b07b8e20a098dbfbc85983139dc8a43c3b495ca72f21adf35f33` | `e65aeef3408e850504d3f81ac56350beb3c840dce9a851ab7bd7aed234c8e3c5` |
| `search.full.sha256` | `66e0144e4c9eff4f8ba1d6c55b53e2a70d667fb2bc30df9865e4ada2b1924652` | `5854e71a4fb8df3f49900ca9419bc0496876cd62c386263434422facb0476e98` |

Both counts were 55. The server info, gateway descriptor hash, and execute description hash matched exactly. The direct GitHub and Stripe descriptor signatures also matched their top-level pins.

## Cause and repeatability

Three fresh instances per locale gave identical results within each locale. All three `en_US.UTF-8` instances produced the drifted hashes. All three `C` instances and all three `C.UTF-8` instances reproduced both frozen hashes. The historical process locale is unrecorded in the receipts examined.

A separate normalized page capture found one adjacent swap in both brief and full results. The baseline order was `github_study.list_issue_fields`, `github_study.list_issue_types`, `github_study.list_issues`. Under `en_US.UTF-8`, `list_issues` preceded `list_issue_types`. All 55 tool records matched field by field, as did the other page fields after the verifier's cursor and script UUID normalization. This rules out upstream descriptor content and leftover candidate state as explanations for the reproduced mismatch. The pinned gateway orders empty-query hits by rank and then path in PostgreSQL. The empty query sets every rank to zero. The candidate calls `initdb` without a locale argument, so the shell locale determines database path collation. The verifier sorts JSON object keys but retains array order.

## Dispatch evidence

Slots 1–8 each show a passing startup preflight for both candidate routes in `run-v2.log`, followed by a sealed slot. The Code Mode starts also carry per-attempt gateway readiness in `launch-ledger.jsonl` and have dispatch and terminal receipts. The runner checks the frozen route before it records those starts. Slots 2 (Stripe) and 6 (GitHub) used the third-party candidate. The other six used the own candidate. The receipts record successful gating and readiness, without storing a fresh surface hash per attempt.

Slot 9 used the own candidate for the Code Mode arm. It passed the per-attempt check (3.937 s to ready), dispatched at 11:30:36.963098 UTC and finished. The raw arm reached its dispatch marker at 11:31:17.095223 UTC. Its usage journal is incomplete and no terminal run receipt exists. Recovery recorded it as interrupted, and the frozen retry rule does not retry that state. The host arm had no start or dispatch record. After restart, the first runner-wide setup checks both routes, which explains the third-party failure on an own-source slot.

## Minimal protocol-consistent fix

Record the locale intervention in the incident notes, set `LC_ALL=C.UTF-8` for the authorized resume environment, and keep the original bundle, pins, and ledger. This restores the frozen model-visible order while preserving the preflight equality and existing recovery rules. The scratch check exercised both candidate routes against the full frozen candidate pin. Resume still needs the runner's other frozen preflight checks. No measured slots or model calls were launched for this diagnosis.
