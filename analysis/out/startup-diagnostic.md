# Claude Code startup diagnostic

The direct arm spent about 26 seconds reaching the initialization event. The same prompt reached that event in about 1 second with either the gateway or an empty MCP configuration. All direct servers reported connected. The first stdout event arrived in under 0.8 seconds in every run, so almost all of the direct delay fell between the first event and `system.init`. The direct arm exited about 0.6 seconds after the result. The timing isolates the delay to the pre-init phase with direct MCP connections. It does not identify a specific server or operation.

| MCP configuration | Start → first event | Start → init | CLI duration | Result → exit | Process wall | Wall minus CLI |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Direct | 0.682 | 26.327 | 0.613 | 0.636 | 27.648 | 26.936 |
| Gateway | 0.606 | 1.198 | 0.968 | 0.772 | 2.672 | 1.781 |
| None | 0.593 | 0.982 | 1.056 | 0.764 | 2.423 | 1.421 |

All values are in seconds. Each column is the median of three runs. Wall minus CLI is calculated per run before taking the median. The diagnostic reproduced the direct-arm gap in scale (26.936 s versus 26.479 s in Study A). The gateway gap was 1.781 s here versus 1.153 s in Study A.

Nine sequential invocations were interleaved in direct, gateway, empty order. The prompt was “Reply with the single word ok.” All nine returned `ok` with zero tool calls. The probe reused the harness's headless invocation, isolated configuration and eval credentials, explicitly pinned `claude-opus-5-5`, and used an empty strict config for the control. It ran Claude Code 2.1.330 and the hosted eval gateway. Study A used Claude Code 2.1.326, a disposable loopback gateway candidate, and eight parallel jobs.

The CSV records the UTC launch time and monotonic offsets in milliseconds. Stdout milestones mark when the observer read each complete JSON line. In the original harness, `run.py` starts timing before creating the temporary directory and stops after the child exits and the directory is removed. Grading and `safe_teardown` both run after the wall timer stops. App cleanup was outside the timed interval and was omitted from the diagnostic.
