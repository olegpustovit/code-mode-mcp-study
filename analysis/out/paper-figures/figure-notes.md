# Figure notes

**Figure 2.** Each line pairs one of 38 tasks between the two arms in its panel. Points are medians over three attempts.

**Figure 3.** Small points show task medians and large markers summarize them across tasks. Vertical Direct MCP cost ranges show the lower and upper API-equivalent estimates under short- and possible long-context pricing. In panel b, gateway values count broker attempts, including failures or rejections. Client code mode and Direct MCP count logged application events. Hollow outlines show model-facing MCP medians where recorded. For Direct MCP, the two layers coincide. The model-facing count for Client code mode was not recorded. Counts below each group show correct attempts by arm. † Correctness differs at 5,000 rows per application.

**Figure 4.** Shapes identify the five tasks. Horizontal bars show geometric means of the code-mode to Direct MCP ratios. Each variant uses its corresponding direct comparator.

**Figure 5.** Failed executes are counted in Error.

| Cohort | Lookup only | Probe | Work | Error | Total |
| --- | --- | --- | --- | --- | --- |
| Claude Code | 97 | 3 | 214 | 7 | 321 |
| Codex | 33 | 46 | 207 | 13 | 299 |
| Codex, earlier interface | 139 | 106 | 154 | 9 | 408 |
