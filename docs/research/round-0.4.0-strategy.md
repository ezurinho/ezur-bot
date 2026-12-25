# Round 0.4.0 strategy note: the native research agent's first round

Generated 2026-12-25T07:13:10+00:00. Paper research only.

- Baseline: 922 trades, net 483,584.25, 7-year CAGR 53.79%, closed drawdown 14.97%, marked drawdown 15.74%.
- Attribution: 922 closed trades, 0 skipped signals.
- Memory: 12 ideas from round 0.3.9, 28 prior trials counted in the deflated Sharpe.

## Proposals

### Trailing stop 3 ATR

- Rule: Trail the stop 3 ATR behind the best price instead of 4 ATR.
- Why: Exits left 1.23 R on the table on average: the book kept -6% of the best move.
- Result: FAILED — 7-year CAGR 28.68% not above 53.79%
- active_8: CAGR 28.68%, trades 1071, net 121025.74, closed DD 19.49%, marked DD 20.29%, without best 88826.47

### RSI floor 60

- Rule: Only take breakouts when RSI(14) is at least 60: keep the strong momentum, skip the middle.
- Why: Middle RSI trades lost money: 87 trades, 20% wins, -0.41 R each, PF 0.38, net -36,642.56; high RSI trades did well: 411 trades, 29% wins, +0.04 R each, PF 3.00, net +356,918.12.
- Result: FAILED — 7-year CAGR 44.18% not above 53.79%
- active_8: CAGR 44.18%, trades 405, net 298772.11, closed DD 19.45%, marked DD 19.75%, without best 230771.59

### Skip Saturday entries

- Rule: No new entries that fill on Saturday UTC (excluded_entry_weekdays adds 5).
- Why: Entries opened on Saturday lost money: 101 trades, 31% wins, -0.12 R each, PF 0.94, net -2,331.85.
- Result: FAILED — 7-year CAGR 42.34% not above 53.79%
- active_8: CAGR 42.34%, trades 860, net 270954.92, closed DD 14.43%, marked DD 14.82%, without best 215589.58

## Decision

- Ship: False — no proposal passed every bar; the strategy stays as in round 0.3.9

