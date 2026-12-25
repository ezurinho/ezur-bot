# Round 0.9.0 strategy note: the native research agent on the 0.6.0 baseline with new families

Generated 2026-12-25T20:05:37+00:00. Paper research only.

- Baseline: 868 trades, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%.
- Attribution: 868 closed trades, 0 skipped signals.
- Memory: 60 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0 and 0.8.0, 110 prior trials counted in the deflated Sharpe.
- Gate baseline (the 0.6.0 strategy measured the same way as the proposals): 736 trades, net 244,581.44, 7-year CAGR 40.45%, closed drawdown 15.93%, marked drawdown 20.00%, fresh net 73,631.16.

## Proposals

### ATR ratio cap 1.2

- Rule: Skip entries when ATR(14) is above 1.2 times its 50-bar average (atr_ratio_max 1.2).
- Why: Quiet ATR entries did much better: low ATR 199 trades, 32% wins, +0.77 R each, PF 2.54, net +308,532.00; mid 489 trades, 32% wins, +0.25 R each, PF 2.00, net +224,734.69; high 180 trades, 32% wins, +0.31 R each, PF 2.82, net +59,819.72.
- Result: FAILED — 7-year CAGR 18.93% not above 40.45%
- base_28: CAGR 18.93%, trades 570, net 59139.34, closed DD 19.17%, marked DD 24.44%, without best 45052.79

### Trend filter slope 20 bars

- Rule: Only take a trade when the trend filter slopes the same way over the last 20 bars (filter_slope_bars 20).
- Why: Entries far below the trend filter did worse: 274 trades, 35% wins, +0.19 R each, PF 2.41, net +163,729.91 vs 343 trades, 32% wins, +0.44 R each, PF 2.30, net +286,087.97 near it.
- Result: FAILED — 7-year CAGR 24.67% not above 40.45%
- base_28: CAGR 24.67%, trades 499, net 92016.71, closed DD 18.07%, marked DD 19.08%, without best 66100.93

### Volume filter 1x

- Rule: Only take breakouts when volume is at least 1 times its 20-bar average.
- Why: Low volume breakouts did worse: 131 trades, 33% wins, +0.29 R each, PF 1.99, net +61,477.04 vs 398 trades, 32% wins, +0.43 R each, PF 1.92, net +200,562.16 on high volume.
- Result: FAILED — 7-year CAGR 38.72% not above 40.45%
- base_28: CAGR 38.72%, trades 727, net 222163.22, closed DD 18.24%, marked DD 19.89%, without best 171174.57

### Squeeze cap 30

- Rule: Only take breakouts when the 20-bar range is in the lowest 30% of the last 200 bars.
- Why: A compressed range before a breakout is the classic squeeze setup (Bollinger bandwidth percentile). The journal had no negative squeeze bucket, so the round tests the idea directly.
- Result: FAILED — 7-year CAGR 11.27% not above 40.45%
- base_28: CAGR 11.27%, trades 308, net 27799.15, closed DD 15.7%, marked DD 16.75%, without best 15398.44

### Cross-sectional momentum top 50%

- Rule: Only take longs in the top half and shorts in the bottom half of the 28 base coins by 30-day return.
- Why: Coins that beat the other coins over 30 days tend to keep leading over the next week (Drogen, Hoffstein and Otte, SSRN 4322637). The journal had no negative bucket, so the round tests the idea directly.
- Result: FAILED — 7-year CAGR 32.41% not above 40.45%
- base_28: CAGR 32.41%, trades 462, net 153357.88, closed DD 12.1%, marked DD 16.42%, without best 113881.64

### SPX correlation cap 0.5

- Rule: Skip breakouts when the 30-day correlation with the S&P 500 is above 0.5.
- Why: When crypto trades as a macro risk asset its own breakout says less; capping the SPX correlation keeps the trades where the coin moves on its own.
- Result: FAILED — 7-year CAGR 21.48% not above 40.45%
- base_28: CAGR 21.48%, trades 542, net 72608.08, closed DD 15.62%, marked DD 19.17%, without best 52113.89

### Longs only with DXY below its SMA50

- Rule: Only take longs when the dollar index is below its 50-day average.
- Why: A rising dollar tightens global liquidity and has weighed on crypto; longs with a weak dollar are the cleaner side.
- Result: FAILED — 7-year CAGR 19.52% not above 40.45%
- base_28: CAGR 19.52%, trades 525, net 62114.41, closed DD 15.28%, marked DD 17.91%, without best 42864.58

### Stablecoin supply rising over 30 days

- Rule: Only take entries when the total stablecoin supply is above its level 30 days ago.
- Why: Stablecoin supply is the dry powder of crypto; new supply has been read as money coming in (Griffin and Shams 2020; the 2026 Granger study finds the link weak, so the gate decides).
- Result: FAILED — 7-year CAGR 19.54% not above 40.45%
- base_28: CAGR 19.54%, trades 490, net 62221.05, closed DD 12.93%, marked DD 17.16%, without best 45845.82

### ETF net inflow over 5 days

- Rule: Only take entries when the US spot BTC ETFs had a net inflow over the last 5 days.
- Why: US spot BTC ETF flows are a new demand channel since 2024; inflows over 5 days mark demand (the 2026 Finance Research Letters study finds a modest link after aligning timestamps).
- Result: FAILED — 7-year CAGR 36.55% not above 40.45%
- base_28: CAGR 36.55%, trades 612, net 196284.98, closed DD 17.31%, marked DD 20.0%, without best 159206.06

### Open interest 24h change cap 3%

- Rule: Skip entries when BTC open interest grew more than 3% in 24 hours.
- Why: A fast build in open interest is leverage piling in; crowded breakouts are prone to squeezes (MetaMask, open interest and funding skew).
- Result: FAILED — 7-year CAGR 35.51% not above 40.45%
- base_28: CAGR 35.51%, trades 652, net 184818.47, closed DD 14.03%, marked DD 16.95%, without best 139542.03

### Funding cap 3 bps

- Rule: Skip longs when the funding rate at entry is above 3 bps and shorts when it is below -3 bps.
- Why: Extreme funding marks the crowded side of the book; this filter reads the funding rate at the signal bar instead of the 8h risk filter of the earlier round.
- Result: FAILED — 7-year CAGR 39.55% not above 40.45%
- base_28: CAGR 39.55%, trades 724, net 232700.6, closed DD 16.02%, marked DD 20.84%, without best 179485.7

## Decision

- Ship: False — no proposal passed every bar; the strategy stays as in round 0.6.0

