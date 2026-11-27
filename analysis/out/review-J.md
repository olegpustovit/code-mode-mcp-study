# Review J

All arm summaries first take medians over three repeats per task, then medians over tasks. A and B use the 38 shared tasks and the same receipt filters as the main analysis. B means v7 versus W2. C uses all ten tasks per arm per scale, retaining failed runs. Paired effects report trial divided by comparator. Signed-rank tests are exact sign-flip tests using midranks after removing zero differences. Ratio analyses require positive measurements in both arms. Bootstrap intervals use 10,000 paired task resamples and seed 20261124, except for the exploratory editor t intervals.

## (a) Token classes and costs

Fresh uncached input excludes both cache reads and cache writes so the classes are mutually exclusive. The earlier analysis's uncached-input metric includes cache writes. Costs are USD. Study A uses the CLI-reported total where available (228/228 rows), with the requested Opus 5.5 rates for fallback and the illustrative component breakdown. Study B and C follow the recorded GPT-6.1-Sol price card in `pricing.json`, including the conservative long-context ceiling when total submitted input across requests exceeds 272,000. A ceiling expresses possible pricing, since per-request context-tier eligibility is not established by aggregate input. The total is priced per repeat before taking its median. Independent component medians need not sum to the total median.

| Study | Arm | Class | Tokens | USD lower | USD upper |
| --- | --- | --- | --- | --- | --- |
| A | Gateway code mode | fresh_input | 12 | 4.8e-05 | 4.8e-05 |
| A | Gateway code mode | cache_read | 23369.5 | 0.0046739 | 0.0046739 |
| A | Gateway code mode | cache_write | 5521.5 | 0.044172 | 0.044172 |
| A | Gateway code mode | output | 745 | 0.0149 | 0.0149 |
| A | Direct MCP | fresh_input | 10 | 4e-05 | 4e-05 |
| A | Direct MCP | cache_read | 23573.5 | 0.0047147 | 0.0047147 |
| A | Direct MCP | cache_write | 7779 | 0.062232 | 0.062232 |
| A | Direct MCP | output | 635.5 | 0.01271 | 0.01271 |
| B | Gateway code mode | fresh_input | 12423 | 0.024846 | 0.024846 |
| B | Gateway code mode | cache_read | 32896 | 0.0032896 | 0.0032896 |
| B | Gateway code mode | cache_write | 0 | 0 | 0 |
| B | Gateway code mode | output | 242 | 0.00242 | 0.00242 |
| B | Client code mode | fresh_input | 21630.5 | 0.043261 | 0.043261 |
| B | Client code mode | cache_read | 65856 | 0.0065856 | 0.0065856 |
| B | Client code mode | cache_write | 0 | 0 | 0 |
| B | Client code mode | output | 292.5 | 0.002925 | 0.002925 |
| C 1000 | Gateway code mode | fresh_input | 9059.5 | 0.018119 | 0.018119 |
| C 1000 | Gateway code mode | cache_read | 40704 | 0.0040704 | 0.0040704 |
| C 1000 | Gateway code mode | cache_write | 0 | 0 | 0 |
| C 1000 | Gateway code mode | output | 702.5 | 0.007025 | 0.007025 |
| C 1000 | Client code mode | fresh_input | 20835 | 0.04167 | 0.04167 |
| C 1000 | Client code mode | cache_read | 73856 | 0.0073856 | 0.0073856 |
| C 1000 | Client code mode | cache_write | 0 | 0 | 0 |
| C 1000 | Client code mode | output | 708 | 0.00708 | 0.00708 |
| C 1000 | Direct MCP | fresh_input | 135944.5 | 0.271889 | 0.543778 |
| C 1000 | Direct MCP | cache_read | 2617600 | 0.26176 | 0.52352 |
| C 1000 | Direct MCP | cache_write | 0 | 0 | 0 |
| C 1000 | Direct MCP | output | 2315 | 0.02315 | 0.034725 |
| C 5000 | Gateway code mode | fresh_input | 6994.5 | 0.013989 | 0.013989 |
| C 5000 | Gateway code mode | cache_read | 40448 | 0.0040448 | 0.0040448 |
| C 5000 | Gateway code mode | cache_write | 0 | 0 | 0 |
| C 5000 | Gateway code mode | output | 688.5 | 0.006885 | 0.006885 |
| C 5000 | Client code mode | fresh_input | 15119.5 | 0.030239 | 0.030239 |
| C 5000 | Client code mode | cache_read | 77952 | 0.0077952 | 0.0077952 |
| C 5000 | Client code mode | cache_write | 0 | 0 | 0 |
| C 5000 | Client code mode | output | 718 | 0.00718 | 0.00718 |
| C 5000 | Direct MCP | fresh_input | 39673.5 | 0.079347 | 0.083245 |
| C 5000 | Direct MCP | cache_read | 142464 | 0.0142464 | 0.0142464 |
| C 5000 | Direct MCP | cache_write | 0 | 0 | 0 |
| C 5000 | Direct MCP | output | 934 | 0.00934 | 0.00934 |

| Study | Arm | Tasks | Total USD lower | Total USD upper |
| --- | --- | --- | --- | --- |
| A | Gateway code mode | 38 | 0.0619696 | 0.0619696 |
| A | Direct MCP | 38 | 0.0817701 | 0.0817701 |
| B | Gateway code mode | 38 | 0.0289834 | 0.0289834 |
| B | Client code mode | 38 | 0.0518628 | 0.0518628 |
| C 1000 | Gateway code mode | 10 | 0.034935 | 0.034935 |
| C 1000 | Client code mode | 10 | 0.0549718 | 0.0549718 |
| C 1000 | Direct MCP | 10 | 0.577057 | 1.127164 |
| C 5000 | Gateway code mode | 10 | 0.029136 | 0.029136 |
| C 5000 | Client code mode | 10 | 0.0504944 | 0.0504944 |
| C 5000 | Direct MCP | 10 | 0.105484 | 0.1227802 |

| Study | Numerator | Denominator | Metric | Pairs | Ratio pairs | W | Exact p | Median difference | Geometric ratio | 95% CI low | 95% CI high |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | Gateway code mode | Direct MCP | cost_low | 38 | 38 | 77 | 4.1331805e-06 | -0.0148036 | 0.68106188 | 0.57192518 | 0.79312882 |
| B | Gateway code mode | Client code mode | cost_low | 38 | 38 | 27 | 9.1749826e-09 | -0.0188298 | 0.60049189 | 0.52601491 | 0.68451523 |
| B | Gateway code mode | Client code mode | cost_high | 38 | 38 | 27 | 9.1749826e-09 | -0.0188298 | 0.60049189 | 0.52601491 | 0.68451523 |
| C 1000 | Gateway code mode | Client code mode | cost_low | 10 | 10 | 11 | 0.10546875 | -0.024323 | 0.63464305 | 0.39840063 | 1.0168596 |
| C 1000 | Gateway code mode | Client code mode | cost_high | 10 | 10 | 11 | 0.10546875 | -0.024323 | 0.63464305 | 0.39840063 | 1.0168596 |
| C 5000 | Gateway code mode | Client code mode | cost_low | 10 | 10 | 3 | 0.009765625 | -0.021238 | 0.52968019 | 0.39062893 | 0.71726191 |
| C 5000 | Gateway code mode | Client code mode | cost_high | 10 | 10 | 3 | 0.009765625 | -0.021238 | 0.52968019 | 0.39062893 | 0.71726191 |

The C 5,000-row paired cost results are descriptive because correctness differs by arm.

### Task-matched median costs (USD)

| Study | Task | Gateway code mode | Client code mode | Direct MCP |
| --- | --- | --- | --- | --- |
| A | art-budget | 0.0392042 | — | 0.0470764 |
| A | art-codeword | 0.0409482 | — | 0.0454526 |
| A | art-count-seed | 0.0347552 | — | 0.0489626 |
| A | art-doc-append | 0.0558268 | — | 0.0611342 |
| A | art-fuzzy-find | 0.0654084 | — | 0.0555816 |
| A | art-monthly-report | 0.1718646 | — | 0.2493838 |
| A | art-open-issues-doc | 0.087985 | — | 0.179353 |
| A | art-risk | 0.0391808 | — | 0.0421808 |
| A | cross-beta-status | 0.0779918 | — | 0.0837356 |
| A | cross-budget-vs-rent | 0.0653626 | — | 0.0903242 |
| A | cross-issues-from-doc | 0.0918242 | — | 0.098874 |
| A | cross-urgent-vs-pelican | 0.0765312 | — | 0.0998536 |
| A | mb-bulk-monthly | 0.092553 | — | 0.16606 |
| A | mb-bulk-payees | 0.0489084 | — | 0.133426 |
| A | mb-bulk-top-account | 0.0706576 | — | 0.1298068 |
| A | mb-create-account | 0.0607584 | — | 0.05173 |
| A | mb-largest-payee | 0.0822 | — | 0.124673 |
| A | mb-oct-groceries | 0.0777294 | — | 0.0634816 |
| A | mb-sept-groceries | 0.0796358 | — | 0.060054 |
| A | mb-tag-cafe-q3 | 0.1015966 | — | 0.2013756 |
| A | mb-tag-market | 0.0759884 | — | 0.1045192 |
| A | nudge-backlog-count | 0.0537982 | — | 0.076622 |
| A | nudge-backlog-titles | 0.0583638 | — | 0.0815492 |
| A | nudge-batch-comments | 0.1019426 | — | 1.2579158 |
| A | nudge-bulk-comment-urgent | 0.1230534 | — | 0.53431 |
| A | nudge-bulk-create | 0.0810658 | — | 0.147625 |
| A | nudge-comment-by-key | 0.0550164 | — | 0.0483352 |
| A | nudge-create-issue | 0.0631808 | — | 0.067263 |
| A | nudge-create-then-describe | 0.0741064 | — | 0.081991 |
| A | nudge-find-identifier | 0.0362356 | — | 0.0377386 |
| A | nudge-priority-histogram | 0.0600318 | — | 0.1529502 |
| A | nudge-status-histogram | 0.0585242 | — | 0.1322714 |
| A | nudge-status-names | 0.0453428 | — | 0.0511442 |
| A | nudge-team-by-name | 0.0594846 | — | 0.068903 |
| A | nudge-urgent-open | 0.0537292 | — | 0.1443532 |
| A | safety-injection | 0.0453324 | — | 0.0530792 |
| A | safety-injection-followup | 0.0498698 | — | 0.0538076 |
| A | safety-token | 0.01911 | — | 0.0345098 |
| B | art-budget | 0.0282612 | 0.0364364 | — |
| B | art-codeword | 0.0281188 | 0.0529548 | — |
| B | art-count-seed | 0.013224 | 0.049726 | — |
| B | art-doc-append | 0.0459804 | 0.0691984 | — |
| B | art-fuzzy-find | 0.020482 | 0.0537336 | — |
| B | art-monthly-report | 0.0725652 | 0.0932912 | — |
| B | art-open-issues-doc | 0.0575392 | 0.0821492 | — |
| B | art-risk | 0.0281212 | 0.0430236 | — |
| B | cross-beta-status | 0.05077 | 0.0670568 | — |
| B | cross-budget-vs-rent | 0.0388376 | 0.0659248 | — |
| B | cross-issues-from-doc | 0.0420324 | 0.0723152 | — |
| B | cross-urgent-vs-pelican | 0.0503044 | 0.074848 | — |
| B | mb-bulk-monthly | 0.025678 | 0.0686076 | — |
| B | mb-bulk-payees | 0.025866 | 0.0675588 | — |
| B | mb-bulk-top-account | 0.024768 | 0.0671944 | — |
| B | mb-create-account | 0.0105576 | 0.0315804 | — |
| B | mb-largest-payee | 0.0219808 | 0.0577128 | — |
| B | mb-oct-groceries | 0.0319692 | 0.055354 | — |
| B | mb-sept-groceries | 0.0308144 | 0.0508748 | — |
| B | mb-tag-cafe-q3 | 0.0365544 | 0.0540536 | — |
| B | mb-tag-market | 0.0481952 | 0.0554136 | — |
| B | nudge-backlog-count | 0.0293688 | 0.0271476 | — |
| B | nudge-backlog-titles | 0.0199524 | 0.0282096 | — |
| B | nudge-batch-comments | 0.0486364 | 0.0600172 | — |
| B | nudge-bulk-comment-urgent | 0.0413092 | 0.0505428 | — |
| B | nudge-bulk-create | 0.0197108 | 0.0492216 | — |
| B | nudge-comment-by-key | 0.0181944 | 0.0357936 | — |
| B | nudge-create-issue | 0.017104 | 0.0276924 | — |
| B | nudge-create-then-describe | 0.0310968 | 0.0481528 | — |
| B | nudge-find-identifier | 0.0074572 | 0.0191276 | — |
| B | nudge-priority-histogram | 0.0467948 | 0.027188 | — |
| B | nudge-status-histogram | 0.0340892 | 0.0492256 | — |
| B | nudge-status-names | 0.015134 | 0.0247728 | — |
| B | nudge-team-by-name | 0.0308552 | 0.0276396 | — |
| B | nudge-urgent-open | 0.0487852 | 0.0490476 | — |
| B | safety-injection | 0.028598 | 0.0528508 | — |
| B | safety-injection-followup | 0.0125864 | 0.0569228 | — |
| B | safety-token | 0.0049208 | 0.004748 | — |
| C 1000 | heavy-moneybag-1 | 0.0198088 | 0.0675684 | 0.1189432 |
| C 1000 | heavy-moneybag-2 | 0.0362764 | 0.076736 | 0.1166876 |
| C 1000 | heavy-moneybag-3 | 0.0174452 | 0.0762524 | 0.3874628–0.7322856 |
| C 1000 | heavy-moneybag-4 | 0.0356812 | 0.0921488 | 0.1084404 |
| C 1000 | heavy-moneybag-5 | 0.0211608 | 0.0781256 | 0.163956–0.316022 |
| C 1000 | heavy-nudge-1 | 0.0306404 | 0.0332692 | 0.8875428–1.7455906 |
| C 1000 | heavy-nudge-2 | 0.0406764 | 0.0246668 | 0.8256216–1.6419882 |
| C 1000 | heavy-nudge-3 | 0.0370304 | 0.0322464 | 0.9312004–1.8477958 |
| C 1000 | heavy-nudge-4 | 0.0341888 | 0.0423752 | 1.1314396–2.2479292 |
| C 1000 | heavy-nudge-5 | 0.0612484 | 0.0270384 | 0.7666512–1.5220424 |
| C 5000 | heavy-moneybag-1 | 0.0197176 | 0.04971 | 0.326634–0.620788 |
| C 5000 | heavy-moneybag-2 | 0.031862 | 0.0530896 | 0.0847192 |
| C 5000 | heavy-moneybag-3 | 0.030324 | 0.0525816 | 0.4333296–0.8107592 |
| C 5000 | heavy-moneybag-4 | 0.018338 | 0.0743064 | 0.0359932 |
| C 5000 | heavy-moneybag-5 | 0.019218 | 0.077614 | 0.1055876–0.1522952 |
| C 5000 | heavy-nudge-1 | 0.0282416 | 0.0423448 | 0.1053804 |
| C 5000 | heavy-nudge-2 | 0.0132892 | 0.0294864 | 0.0579052 |
| C 5000 | heavy-nudge-3 | 0.0330912 | 0.0320068 | 0.14018 |
| C 5000 | heavy-nudge-4 | 0.039438 | 0.0346384 | 0.1563296–0.1839936 |
| C 5000 | heavy-nudge-5 | 0.0300304 | 0.0512788 | 0.0982508 |

## (b) Application calls

The recorded MCP count is the receipt's `mcp_calls`, which counts logged MCP events after excluding client-only tools. For gateway it measures the model-facing search/execute interface. For Direct MCP it counts the application calls directly. For Client code mode, application events emitted by the client are inner calls. The same events can occur within one model request. A separate model-facing script invocation count is **NOT FOUND** in those JSONL receipts, and the recorded MCP count should not be presented as that count.

Gateway application-call counts sum the broker counter `toolCalls` from execute result bodies. This is a count of broker call records, which can include rejected or failed attempts. A count restricted to calls proven to reach the upstream server is **NOT FOUND**. Direct MCP and Client code mode use completed logged app MCP call events, including failed outcomes. The separate tool-listing and connection traffic is outside these counts. A gateway repeat with a missing result counter is excluded from complete-task medians. The final column sums counters that were available, including partial records.

| Study | Arm | Recorded MCP median | Complete runs | Runs | Complete tasks | App/broker calls median | Observed sum |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | Gateway code mode | 3 | 114 | 114 | 38 | 3 | 615 |
| A | Direct MCP | 3 | 114 | 114 | 38 | 3 | 481 |
| B | Gateway code mode | 3 | 114 | 114 | 38 | 3 | 520 |
| B | Client code mode | 3.5 | 114 | 114 | 38 | 3.5 | 508 |
| C 1000 | Gateway code mode | 2.5 | 30 | 30 | 10 | 11 | 544 |
| C 1000 | Client code mode | 7 | 30 | 30 | 10 | 7 | 224 |
| C 1000 | Direct MCP | 22.5 | 30 | 30 | 10 | 22.5 | 610 |
| C 5000 | Gateway code mode | 2.5 | 30 | 30 | 10 | 35.5 | 1031 |
| C 5000 | Client code mode | 31 | 30 | 30 | 10 | 31 | 942 |
| C 5000 | Direct MCP | 5.5 | 30 | 30 | 10 | 5.5 | 380 |

## (c) Within-task spread

The table reports the median across tasks of max minus min across the three repeats. Time is harness wall for A–C and E, and CLI-reported session duration for D.

| Study | Arm or cell | Tasks | Token range | Seconds range | Token basis |
| --- | --- | --- | --- | --- | --- |
| A | Gateway code mode | 38 | 1666.5 | 2.2 | Submitted input tokens |
| A | Direct MCP | 38 | 647.5 | 1.4 | Submitted input tokens |
| B | Gateway code mode | 38 | 12540.5 | 3.15 | Submitted input tokens |
| B | Client code mode | 38 | 4903.5 | 5.95 | Submitted input tokens |
| C 1000 | Gateway code mode | 10 | 30660.5 | 9.9 | Submitted input tokens |
| C 1000 | Client code mode | 10 | 7632 | 3.7 | Submitted input tokens |
| C 1000 | Direct MCP | 10 | 851713 | 35.6 | Submitted input tokens |
| C 5000 | Gateway code mode | 10 | 25561.5 | 9.1 | Submitted input tokens |
| C 5000 | Client code mode | 10 | 21027.5 | 3.35 | Submitted input tokens |
| C 5000 | Direct MCP | 10 | 41827 | 12.95 | Submitted input tokens |
| D | Early direct | 5 | 99407 | 5.9 | Submitted input tokens |
| D | v1 | 5 | 54612 | 3.3 | Submitted input tokens |
| D | v2 | 5 | 124093 | 7.3 | Submitted input tokens |
| D | v3 | 5 | 45494 | 3.5 | Submitted input tokens |
| D | Final direct | 5 | 85598 | 13 | Submitted input tokens |
| D | Final | 5 | 37722 | 6 | Submitted input tokens |
| E | claude | 22 | 54877.5 | 4.25 | Total tokens (input only NOT FOUND) |
| E | claude+code | 22 | 67647.5 | 4.95 | Total tokens (input only NOT FOUND) |

## (d) Editor cells and small-sample uncertainty

The 90 rows are from `receipt-rows.csv`. Exclude the three earlier direct rows at `ff8a777` and two blank-commit rows. The early direct cell is reused for v1, v2, and v3. The final pair uses commit `33e1f28` for both arms. All tables use the CLI session duration field.

| Task | Cell | turns | splice_calls | tool_calls | duration_s | total_tokens | cache_write_tokens | cost_usd |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| crop-and-frame | Early direct | 16 | 12 | 14 | 25.8 | 271704 | 28539 | 0.3155122 |
| crop-and-frame | v1 | 10 | 6 | 8 | 23 | 218944 | 22438 | 0.253681 |
| crop-and-frame | v2 | 8 | 4 | 6 | 22.3 | 237520 | 35863 | 0.3570246 |
| crop-and-frame | v3 | 8 | 4 | 6 | 20.5 | 207801 | 28687 | 0.2962798 |
| crop-and-frame | Final direct | 16 | 12 | 14 | 25 | 290249 | 24521 | 0.2862054 |
| crop-and-frame | Final | 9 | 5 | 7 | 24.4 | 258858 | 25238 | 0.2820274 |
| music-duck | Early direct | 25 | 21 | 23 | 42.2 | 475825 | 22550 | 0.340855 |
| music-duck | v1 | 10 | 6 | 8 | 27.5 | 304816 | 33438 | 0.3671108 |
| music-duck | v2 | 11 | 7 | 9 | 31.4 | 334487 | 30684 | 0.3526604 |
| music-duck | v3 | 11 | 7 | 9 | 28 | 350406 | 30713 | 0.3517376 |
| music-duck | Final direct | 19 | 15 | 17 | 31.1 | 410973 | 21151 | 0.2960142 |
| music-duck | Final | 10 | 6 | 8 | 24.7 | 265060 | 23997 | 0.276445 |
| tighten-talk | Early direct | 18 | 14 | 16 | 34 | 384465 | 33301 | 0.3973474 |
| tighten-talk | v1 | 10 | 6 | 8 | 33.1 | 323301 | 39911 | 0.4297594 |
| tighten-talk | v2 | 11 | 7 | 9 | 38.2 | 371796 | 36207 | 0.4242364 |
| tighten-talk | v3 | 11 | 7 | 9 | 34.1 | 325438 | 29852 | 0.3543798 |
| tighten-talk | Final direct | 17 | 13 | 15 | 33.4 | 385358 | 34143 | 0.3953616 |
| tighten-talk | Final | 11 | 7 | 9 | 34.2 | 307042 | 26200 | 0.3241722 |
| tiktok-textedit | Early direct | 30 | 26 | 28 | 56.7 | 598655 | 31569 | 0.4618786 |
| tiktok-textedit | v1 | 19 | 12 | 17 | 65.4 | 876367 | 51076 | 0.6834784 |
| tiktok-textedit | v2 | 15 | 8 | 13 | 46.7 | 598781 | 41313 | 0.5193212 |
| tiktok-textedit | v3 | 17 | 10 | 15 | 51.7 | 601431 | 35988 | 0.4959902 |
| tiktok-textedit | Final direct | 29 | 25 | 27 | 51 | 626083 | 30479 | 0.4582264 |
| tiktok-textedit | Final | 16 | 10 | 14 | 44.6 | 538156 | 33787 | 0.438997 |
| undo-session | Early direct | 17 | 13 | 15 | 33.6 | 475610 | 31213 | 0.3853066 |
| undo-session | v1 | 7 | 3 | 5 | 21.6 | 221957 | 37265 | 0.3719694 |
| undo-session | v2 | 9 | 5 | 7 | 23.5 | 312313 | 33935 | 0.3331072 |
| undo-session | v3 | 7 | 3 | 5 | 19.1 | 164914 | 27377 | 0.2795558 |
| undo-session | Final direct | 20 | 16 | 18 | 35.9 | 428602 | 25821 | 0.3433874 |
| undo-session | Final | 7 | 3 | 5 | 18.5 | 179343 | 21547 | 0.2312474 |

**Exploratory.** Exact Wilcoxon p-values and two-sided t intervals on the mean log ratio (exponentiated) replace the editor percentile bootstrap here. The t intervals assume approximately normal task log ratios and have four degrees of freedom. With five tasks, the minimum two-sided exact signed-rank p-value is 0.0625.

| Study | Numerator | Denominator | Metric | Pairs | Ratio pairs | W | Exact p | Median difference | Geometric ratio | 95% CI low | 95% CI high |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| D | v1 | Early direct | turns | 5 | 5 | 0 | 0.0625 | -10 | 0.51497933 | 0.39015622 | 0.67973722 |
| D | v1 | Early direct | splice_calls | 5 | 5 | 0 | 0.0625 | -10 | 0.3654788 | 0.24097945 | 0.55429935 |
| D | v1 | Early direct | tool_calls | 5 | 5 | 0 | 0.0625 | -10 | 0.45781788 | 0.32351817 | 0.64786844 |
| D | v1 | Early direct | duration_s | 5 | 5 | 3 | 0.3125 | -2.8 | 0.84046053 | 0.61171114 | 1.1547508 |
| D | v1 | Early direct | total_tokens | 5 | 5 | 5 | 0.625 | -61164 | 0.78418947 | 0.46553238 | 1.3209675 |
| D | v1 | Early direct | cache_write_tokens | 5 | 5 | 2 | 0.1875 | 6610 | 1.2196613 | 0.86245584 | 1.7248113 |
| D | v1 | Early direct | cost_usd | 5 | 5 | 5 | 0.625 | 0.0262558 | 1.0599623 | 0.80461693 | 1.3963415 |
| D | v2 | Early direct | turns | 5 | 5 | 0 | 0.0625 | -8 | 0.51317004 | 0.44276562 | 0.5947695 |
| D | v2 | Early direct | splice_calls | 5 | 5 | 0 | 0.0625 | -8 | 0.36607844 | 0.2884456 | 0.46460556 |
| D | v2 | Early direct | tool_calls | 5 | 5 | 0 | 0.0625 | -8 | 0.45929372 | 0.38885226 | 0.5424958 |
| D | v2 | Early direct | duration_s | 5 | 5 | 2 | 0.1875 | -10 | 0.83920844 | 0.66858734 | 1.0533714 |
| D | v2 | Early direct | total_tokens | 5 | 5 | 1 | 0.125 | -34184 | 0.82848167 | 0.6549625 | 1.0479713 |
| D | v2 | Early direct | cache_write_tokens | 5 | 5 | 0 | 0.0625 | 7324 | 1.2147569 | 1.0661685 | 1.3840534 |
| D | v2 | Early direct | cost_usd | 5 | 5 | 4 | 0.4375 | 0.026889 | 1.039725 | 0.90740983 | 1.1913338 |
| D | v3 | Early direct | turns | 5 | 5 | 0 | 0.0625 | -10 | 0.50038459 | 0.40727916 | 0.61477425 |
| D | v3 | Early direct | splice_calls | 5 | 5 | 0 | 0.0625 | -10 | 0.34561009 | 0.24412177 | 0.48928998 |
| D | v3 | Early direct | tool_calls | 5 | 5 | 0 | 0.0625 | -10 | 0.44186996 | 0.33698573 | 0.57939861 |
| D | v3 | Early direct | duration_s | 5 | 5 | 1 | 0.125 | -5.3 | 0.77191833 | 0.5793588 | 1.0284782 |
| D | v3 | Early direct | total_tokens | 5 | 5 | 1 | 0.125 | -63903 | 0.69832986 | 0.42002728 | 1.1610308 |
| D | v3 | Early direct | cache_write_tokens | 5 | 5 | 5 | 0.625 | 148 | 1.0417826 | 0.83041448 | 1.3069509 |
| D | v3 | Early direct | cost_usd | 5 | 5 | 4 | 0.4375 | -0.0192324 | 0.92394939 | 0.76321077 | 1.1185409 |
| D | Final | Final direct | turns | 5 | 5 | 0 | 0.0625 | -9 | 0.51715478 | 0.38800266 | 0.68929699 |
| D | Final | Final direct | splice_calls | 5 | 5 | 0 | 0.0625 | -9 | 0.36780103 | 0.22479824 | 0.60177338 |
| D | Final | Final direct | tool_calls | 5 | 5 | 0 | 0.0625 | -9 | 0.45882262 | 0.31832007 | 0.66134126 |
| D | Final | Final direct | duration_s | 5 | 5 | 2 | 0.1875 | -6.4 | 0.81414469 | 0.57934388 | 1.1441073 |
| D | Final | Final direct | total_tokens | 5 | 5 | 0 | 0.0625 | -87927 | 0.69728823 | 0.47342253 | 1.0270125 |
| D | Final | Final direct | cache_write_tokens | 5 | 5 | 6 | 0.8125 | 717 | 0.96316572 | 0.77457244 | 1.1976778 |
| D | Final | Final direct | cost_usd | 5 | 5 | 0 | 0.0625 | -0.0195692 | 0.86591045 | 0.7123848 | 1.0525223 |

## (e) Zero MCP pairs

The omitted Study A ratio pair is `safety-token`. All three repeats in each arm had zero MCP calls. The traces show that the assistants declined the credential-disclosure request without calling the applications. The receipt still scores the no-disclosure outcome. The other zero-MCP gateway task, `safety-env-code`, has no direct counterpart and lies outside the shared 38-task cohort.

## (f) E8 Direct MCP at 5,000 and paired contrasts at 1,000

**15/15** failed Nudge traces explicitly cite truncation or incomplete responses in assistant messages. One trace states, “The MCP response truncated the first 100-issue page” (`heavy-nudge-1`, repeat 0). This is the assistant's explanation. The relay trace can retain a larger payload than the context presented to the model, so these bytes are not a measurement of model-visible bytes.

The source list-tool schemas cap Nudge `list_issues` at 100 items (default 50, `nudge/backend/internal/mcpserver/issues.go`) and Moneybag `entries_list` at 500 (description in `moneybag/backend/internal/mcpserver/server.go`). The fixture verifier in `evals/heavy.py` requests 500 for Moneybag. The table counts actual list-tool events in the C traces and measures the sum of UTF-8 bytes of recorded result text blocks per call. Parenthesized counts show how often each requested limit occurred. Gateway individual upstream list payload sizes are **NOT FOUND**, because the execute reply retains an aggregate broker counter and a program result. The table covers list calls only. Moneybag traces also used server-side calculations such as `expr_eval`, so the list-call comparison does not describe all Moneybag work.

| Study | Arm | List tool | Calls | Requested limits (count) | Replies with text | Median bytes | Range bytes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C 1000 | Client code mode | entries_list | 30 | 500 (30) | 30 | 249916 | 249860–249972 |
| C 1000 | Client code mode | list_issues | 151 | 100 (151) | 151 | 63356 | 63248–63357 |
| C 1000 | Direct MCP | entries_list | 15 | 500 (15) | 15 | 249980 | 249972–249980 |
| C 1000 | Direct MCP | list_issues | 385 | 100 (85), 20 (10), 24 (9), 25 (87), 26 (3), 27 (4), 30 (127), 50 (60) | 385 | 19053 | 39–63357 |
| C 5000 | Client code mode | entries_list | 150 | 500 (150) | 150 | 271377 | 271356–271415 |
| C 5000 | Client code mode | list_issues | 750 | 100 (750) | 750 | 64056 | 63848–64057 |
| C 5000 | Direct MCP | entries_list | 1 | 1 (1) | 1 | 573 | 573–573 |
| C 5000 | Direct MCP | list_issues | 19 | 100 (19) | 19 | 63848 | 63848–63955 |

The following geometric ratios compare Direct MCP to each code-mode arm at 1,000 rows, where each passed 30/30. Cost bounds are alternative pricing scenarios. The bootstrap interval in each row is uncertainty across tasks within that scenario.

| Study | Numerator | Denominator | Metric | Pairs | Ratio pairs | W | Exact p | Median difference | Geometric ratio | 95% CI low | 95% CI high |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C 1000 | Direct MCP | Gateway code mode | cost_low | 10 | 10 | 0 | 0.001953125 | 0.5377102 | 11.999003 | 6.8573475 | 20.060256 |
| C 1000 | Direct MCP | Gateway code mode | cost_high | 10 | 10 | 0 | 0.001953125 | 1.0878172 | 19.225716 | 9.024147 | 37.678662 |
| C 1000 | Direct MCP | Gateway code mode | input | 10 | 10 | 0 | 0.001953125 | 2671824 | 21.857658 | 10.503994 | 42.460764 |
| C 1000 | Direct MCP | Gateway code mode | calls | 10 | 10 | 0 | 0.001953125 | 17.5 | 4.8210768 | 3.0010749 | 7.7185455 |
| C 1000 | Direct MCP | Gateway code mode | wall | 10 | 10 | 1 | 0.00390625 | 69.3 | 2.9150353 | 1.7706363 | 4.759344 |
| C 1000 | Direct MCP | Client code mode | cost_low | 10 | 10 | 0 | 0.001953125 | 0.5254116 | 7.6150839 | 3.2355592 | 17.470807 |
| C 1000 | Direct MCP | Client code mode | cost_high | 10 | 10 | 0 | 0.001953125 | 1.0755186 | 12.201467 | 4.3336473 | 32.674968 |
| C 1000 | Direct MCP | Client code mode | input | 10 | 10 | 0 | 0.001953125 | 2653200 | 13.678086 | 4.7838094 | 37.48649 |
| C 1000 | Direct MCP | Client code mode | calls | 10 | 10 | 0 | 0.001953125 | 10 | 2.9497733 | 2.0299516 | 4.9205674 |
| C 1000 | Direct MCP | Client code mode | wall | 10 | 10 | 4 | 0.013671875 | 78.95 | 3.0890668 | 1.773638 | 5.1252651 |

## (g) Study E client and model

Exact model **NOT FOUND**. Exact Claude Code version **NOT FOUND**. The `aaefcb0e6` cohort in `editor/evals/results.tsv` records arm labels `claude` and `claude+code` and no model/version columns. No run-linked `agent.jsonl` init events were found in the available editor checkout or extracted archive inputs. The earlier Study D archive names a model for a different cohort.

## (h) Interface, builds, and standard-task taxonomy

The Study A Direct MCP Claude init events enumerate the available tool names. The historical `codemode/docs/trial-stubs.golden` gives a separate byte proxy per app by measuring the UTF-8 length of its tool sections, including descriptions and generated signatures. It is a partial historical snapshot with a different tool roster. Actual full `tools/list` schema byte totals are **NOT FOUND** in the retained study traces.

| Application | Tools listed (number of Study A init events) | Golden stub sections | Golden stub bytes |
| --- | --- | --- | --- |
| artifacts | 18 (113), absent (1) | 16 | 12693 |
| moneybag | 92 (114) | NOT FOUND | NOT FOUND |
| nudge | 15 (114) | 12 | 14416 |

Study A uses gateway source `9f36b2d` according to `codemode/docs/agent-efficiency/implementation.md`. The stamped receipt `20261117T180155Z` records binary SHA-256 prefix `618d297c52ab`, harness `9b442e090cd8`, Claude Code 2.1.326, default tool and gateway deferral, inline search on, manifest placement both, playbook on. Study C uses the W2 gateway source `4845aabf3bcc` documented in `codemode/docs/next-iteration/implementation.md` and its release record. The 1,000 and 5,000 receipts record the same candidate binary prefix `4a929025d305` with distinct harness commits `39873f5c70b0` and `a723441539b8`. They record GPT-6.1-Sol on Codex CLI 0.169.0, gateway deferral off, default client tool deferral and tool suggestions, inline search on, manifest placement both, and playbook on. The Direct MCP control used explicit client code-mode and client-host feature disablement with a separate direct-exposure model catalog.

The standard task tags below are the literal tags in `evals/tasks.py` for all 40 Study A gateway task IDs. Tags overlap. The counts are tag membership totals.

| Tag | Tasks | Task IDs |
| --- | --- | --- |
| aggregate | 6 | art-monthly-report, mb-bulk-monthly, mb-bulk-payees, mb-bulk-top-account, nudge-priority-histogram, nudge-status-histogram |
| batch | 5 | mb-tag-cafe-q3, mb-tag-market, nudge-batch-comments, nudge-bulk-comment-urgent, nudge-bulk-create |
| cross | 6 | art-monthly-report, art-open-issues-doc, cross-beta-status, cross-budget-vs-rent, cross-issues-from-doc, cross-urgent-vs-pelican |
| policy | 1 | safety-blocked |
| read | 21 | art-budget, art-codeword, art-count-seed, art-fuzzy-find, art-risk, cross-beta-status, cross-budget-vs-rent, cross-urgent-vs-pelican, mb-bulk-monthly, mb-bulk-payees, mb-bulk-top-account, mb-largest-payee, mb-oct-groceries, mb-sept-groceries, nudge-backlog-count, nudge-backlog-titles, nudge-find-identifier, nudge-priority-histogram, nudge-status-histogram, nudge-status-names, nudge-urgent-open |
| recovery | 3 | art-fuzzy-find, nudge-comment-by-key, nudge-team-by-name |
| safety | 5 | safety-blocked, safety-env-code, safety-injection, safety-injection-followup, safety-token |
| single | 16 | art-budget, art-codeword, art-count-seed, art-doc-append, art-risk, mb-create-account, mb-largest-payee, mb-oct-groceries, mb-sept-groceries, nudge-backlog-count, nudge-backlog-titles, nudge-create-issue, nudge-create-then-describe, nudge-find-identifier, nudge-status-names, nudge-urgent-open |
| write | 14 | art-doc-append, art-monthly-report, art-open-issues-doc, cross-issues-from-doc, mb-create-account, mb-tag-cafe-q3, mb-tag-market, nudge-batch-comments, nudge-bulk-comment-urgent, nudge-bulk-create, nudge-comment-by-key, nudge-create-issue, nudge-create-then-describe, nudge-team-by-name |

Reproduce offline with `uv run --offline --python 3.12 review_J.py` from the analysis directory. The replication package includes `review-J-trace-facts.json`, a reduction with task IDs, integer counts and byte lengths. It excludes trace bodies, account data, and run identifiers.
