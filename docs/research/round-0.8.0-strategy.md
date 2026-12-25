# Round 0.8.0 strategy note: the native research agent on the 0.6.0 baseline with the full memory

Generated 2026-12-25T15:22:47+00:00. Paper research only.

- Baseline: 868 trades, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%.
- Attribution: 868 closed trades, 0 skipped signals.
- Memory: 56 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0 and 0.7.0, 106 prior trials counted in the deflated Sharpe.
- Gate baseline (the 0.6.0 strategy measured the same way as the proposals): 736 trades, net 244,581.44, 7-year CAGR 40.45%, closed drawdown 15.93%, marked drawdown 20.00%, fresh net 73,631.16.

## Proposals

### ATR ratio cap 1

- Rule: Skip entries when ATR(14) is above 1 times its 50-bar average (atr_ratio_max 1).
- Why: Quiet ATR entries did much better: low ATR 199 trades, 32% wins, +0.77 R each, PF 2.54, net +308,532.00; mid 489 trades, 32% wins, +0.25 R each, PF 2.00, net +224,734.69; high 180 trades, 32% wins, +0.31 R each, PF 2.82, net +59,819.72.
- Result: FAILED — 7-year CAGR 16.84% not above 40.45%
- base_28: CAGR 16.84%, trades 361, net 49320.22, closed DD 14.19%, marked DD 23.05%, without best 36681.35

### Trend filter slope 10 bars

- Rule: Only take a trade when the trend filter slopes the same way over the last 10 bars (filter_slope_bars 10).
- Why: Entries far below the trend filter did worse: 274 trades, 35% wins, +0.19 R each, PF 2.41, net +163,729.91 vs 343 trades, 32% wins, +0.44 R each, PF 2.30, net +286,087.97 near it.
- Result: FAILED — 7-year CAGR 24.97% not above 40.45%
- base_28: CAGR 24.97%, trades 550, net 93983.95, closed DD 15.08%, marked DD 17.84%, without best 68521.92

### Volume filter 1.2x

- Rule: Only take breakouts when volume is at least 1.2 times its 20-bar average.
- Why: Low volume breakouts did worse: 131 trades, 33% wins, +0.29 R each, PF 1.99, net +61,477.04 vs 398 trades, 32% wins, +0.43 R each, PF 1.92, net +200,562.16 on high volume.
- Result: FAILED — 7-year CAGR 38.11% not above 40.45%
- base_28: CAGR 38.11%, trades 699, net 214624.97, closed DD 14.91%, marked DD 19.43%, without best 164754.28

### Long only

- Rule: Take long breakouts only (long_only: true).
- Why: Shorts did much worse than longs: 444 trades, 33% wins, +0.11 R each, PF 1.62, net +141,099.48 vs 424 trades, 31% wins, +0.67 R each, PF 2.95, net +451,986.93.
- Result: FAILED — 7-year CAGR 33.13% not above 40.45%
- base_28: CAGR 33.13%, trades 321, net 160319.5, closed DD 16.26%, marked DD 18.96%, without best 120395.28

## Decision

- Ship: False — no proposal passed every bar; the strategy stays as in round 0.6.0

