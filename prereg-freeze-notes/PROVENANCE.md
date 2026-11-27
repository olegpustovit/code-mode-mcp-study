# Stage 2 freeze provenance

The times below are UTC git committer dates from the study repository. The first pilot launch in the original ledger was 2026-11-25 22:42:29.775761 UTC. The first launch in the restarted measured ledger was 2026-11-26 11:01:55.893096 UTC.

| Freeze | Source commit and time | Relationship to measured runs |
| --- | --- | --- |
| Original engineering freeze | `1292b6325e7ced946b214a2d1f25591aebf2560c`, 2026-11-25 22:37:17 UTC | The local harness pin named by the original freeze predates the first pilot launch. The original freeze directory is absent from the source Git history, so the harness commit alone cannot date its checksum index. The original 14 completed assignments became pilot evidence. |
| v2, hint isolation and restart | `78197f091ac36c5b9c96907c0b08ec76c402ae89`, 2026-11-26 10:45:30 UTC. Final indexed binding in `7d1cb4500564a32de5a88256d058d4eb0da9ee6b`, 2026-11-26 10:55:34 UTC. | Both commits follow the pilot and precede slot 1 of the restarted measured set. |
| v3, prospective upstream-build amendment | `ca086ba5f48844ac13628d5be61e53fb6f74f274`, 2026-11-26 15:12:04 UTC | Follows the first restarted launch and applies from slot 58. The v2 ledger prefix and assignment schedule were preserved. |

The original v3 `SHA256SUMS` has SHA-256 `cd870af5165cf926894f63839d0128d946322f603b0b002036cbfdb6555645ca`. The source selection tool validated the reviewed bundle and its amendment inputs before the receipt export. All three original checksum indexes are included as provenance. The shipped freeze directories are privacy exports. [EXPORT-CHANGES.tsv](EXPORT-CHANGES.tsv) records which original files are redacted or omitted, so an index check against a shipped freeze will report those paths.
