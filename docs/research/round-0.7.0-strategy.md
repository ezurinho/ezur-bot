# Round 0.7.0 strategy note: the native research agent on the 0.6.0 baseline

Generated 2026-12-25T13:51:57+00:00. Paper research only.

- Baseline: 868 trades, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%.
- Attribution: 868 closed trades, 0 skipped signals.
- Memory: 19 ideas from rounds 0.3.9 and 0.6.0, 104 prior trials counted in the deflated Sharpe.
- Gate baseline (the 0.6.0 strategy measured the same way as the proposals): 736 trades, net 244,581.44, 7-year CAGR 40.45%, closed drawdown 15.93%, marked drawdown 20.00%, fresh net 73,631.16.

## Proposals

### Trailing stop 3 ATR

- Rule: Trail the stop 3 ATR behind the best price instead of 4 ATR.
- Why: Exits left 0.82 R on the table on average: the book kept 32% of the best move.
- Result: FAILED — 7-year CAGR 22.45% not above 40.45%
- base_28: CAGR 22.45%, trades 838, net 78222.1, closed DD 19.57%, marked DD 20.07%, without best 54817.66

### RSI floor 60

- Rule: Only take breakouts when RSI(14) is at least 60: keep the strong momentum, skip the middle.
- Why: Middle RSI trades lost money: 83 trades, 20% wins, -0.27 R each, PF 0.36, net -43,682.03; high RSI trades did well: 383 trades, 31% wins, +0.76 R each, PF 3.33, net +465,872.40.
- Result: FAILED — 7-year CAGR 37.89% not above 40.45%
- base_28: CAGR 37.89%, trades 318, net 211996.69, closed DD 10.59%, marked DD 18.28%, without best 160652.42

## Decision

- Ship: False — no proposal passed every bar; the strategy stays as in round 0.6.0

