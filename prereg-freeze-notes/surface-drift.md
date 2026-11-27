# Third-party gateway surface drift

The drift is a learned return-shape hint for `github_study.list_issues`. It appears in the gateway's `execute.description` and in full catalogue search. The diagnostic removed only the following literal suffix from the current `list_issues` signature in `execute.description`, in memory:

```text
 -> {"issues":[{"number":int,"state":str,"title":str}],"pageInfo":{"hasNextPage":bool,"hasPreviousPage":bool,"startCursor":str,"endCursor":str},"totalCount":int}
```

Rehashing the complete current gateway tools/list descriptor map with the frozen fingerprint function then reproduced the exact pin `1681c5f0e35dc3baae74f013fff19f31144809a0212863979a5ac811a5941643`. The unmodified live map hashed to `596c208c8fbc33400a33d7a9264a013219ef331ed6f58fbf24613d8c943f6646`. This isolates the pinned surface difference to that one description suffix. The remaining `execute` fields, including its input schema, and the entire `search` descriptor match. No declared output schema changed in the pinned surface.

The current search catalogue has 46 GitHub and nine Stripe entries. The frozen evidence gives the gateway tools/list digest and older descriptor sizes. It does not retain a complete freeze-time search catalogue for a historical field-by-field diff of all 55 entries. Current full search shows the learned hint on `github_study.list_issues`; other observed shape hints also exist, but removing this one hint alone restores the full frozen tools/list digest. There is no Stripe entry change in that pinned descriptor comparison.

## Upstream comparison

The current direct GitHub and Stripe MCP descriptor maps exactly match their frozen digests, respectively `20a9988639600dfba5032dfb131595aaab84496d0791a1b9f4c2231ed3248cf2` and `a3acd12f710e43ccbf035007b83bb653ee76619ed520aa91bc161a870291bcc5`. Direct GitHub `list_issues` has no declared output schema. The changed hint is gateway-generated. The gateway implementation learns a shape from an upstream reply when the declared output schema is absent or generic, stores it by source revision, and adds it to discovery text. This mechanism does not require a source sync. The eval credential received HTTP 404 from the admin initializer, and the read-only search response supplied no source sync or catalogue update timestamp.

## Timing

- Slot 2, Stripe gateway, ran from 22:46:25.127 to 22:47:29.870 UTC on 2026-11-25. Slot 6 later passed the same pinned preflight, so the evidence places this drift after slot 2.
- Slot 6, GitHub gateway, ran from 22:56:23.749 to 22:57:39.123 UTC after a passing preflight. Its trace shows a gateway execution invoking `list_issues` at 22:56:52.279 and another at 22:56:59.502, with a successful gateway tool response at 22:57:02.672. That interval is the likely point of learning. The first outer error does not establish whether an upstream reply had already been observed. The trace does not expose the database write timestamp or prove which subsequent model requests received the changed description.
- The next preflight at slot 7 detected the drift before an arm started. Slots 2 and 6 were the only finished third-party gateway assignments. Slot 6 likely triggered the change during its run. No later third-party gateway assignment was dispatched.

Evidence used: frozen `pins.json`, frozen `receipts/codex-inventory-fallback.json`, read-only current paginated tools/list and gateway full search, the launch ledger and slot 6 tool-call timestamps, and gateway source for the shape-learning path. The runner remained stopped.
