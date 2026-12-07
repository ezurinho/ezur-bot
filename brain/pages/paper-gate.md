---
id: paper-gate
title: "Paper door: sample, cost and exhibition"
category: decision
status: active
tags: [paper, okx, gate, evidencia]
created: "2026-11-28T21:19:04"
updated: "2026-11-28T21:19:04"
---

<!-- compiled_truth -->
- The paper gate is different from the G5 promotion: it measures whether the paper sample already allows judging; it does not change the risk or authorize LIVE.
- Thresholds: 100 closed trades or 12 weeks, profit factor > 1.10, expectation > 0.05 R, maximum drawdown <= 2.5% of initial capital and worst day >= -1%.
- If at 12 weeks there are less than 100 operations, the status is `muestra_insuficiente`; It is not approved because you have waited.
- `python -m server.paper --profile profiles/okx --gate` evaluates the door and exits with code 1 as long as it is not `pasa`; `--json` publishes `paper_gate`, `costs` and `open_position`.
- The cost is measured in R with `fees / abs(pnl_net / r_multiple)` and compared with `risk.max_cost_r`; the report flags `SUPERADO` if the maximum exceeds the limit.
- `contract_size` is derived from `tick_value / tick_size` when the profile leaves it at `null`, the same as `ExecutionEngine`; in `okx` they are 0.001 BTC per unit.
- Evidence from 2026-11-29: 0 closed operations, door `pendiente`, BTC long 256 u, notional 15,200.34 USD (0.61x capital), cost limit 0.25 R and exit 1 of `--gate`.


## Timeline

- time: 2026-11-28T21:19:04
  kind: decision
  summary: "Created this page: Puerta paper: sample, cost and exhibition"
  source: "session 2026-11-29"
  affects: [paper-gate]

- time: 2026-11-28T21:19:04
  kind: decision
  summary: "The paper gate separates the sufficient sample from the promotion; adds cost in R and live position to the report."
  source: "session 2026-11-29"
  affects: [paper-gate]

- time: 2026-11-28T21:19:04
  kind: decision
  summary: "Add the paper gate, the cost in R and the exposure of the live position; the okx profile is still pending and without LIVE."
  source: "session 2026-11-29"
  affects: [paper-gate]
