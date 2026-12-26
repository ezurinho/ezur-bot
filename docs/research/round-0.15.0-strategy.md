# Round 0.15.0 strategy note: the native research agent on the 0.6.0 baseline with new families

Generated 2026-12-26T22:07:35+00:00. Paper research only.

- Baseline: 868 trades, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%.
- Attribution: 868 closed trades, 0 skipped signals.
- Memory: 123 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0, 0.10.0, 0.11.0, 0.12.0, 0.13.0 and 0.14.0, 174 prior trials counted in the deflated Sharpe.
- Gate baseline (the 0.6.0 strategy measured the same way as the proposals): 736 trades, net 244,581.44, 7-year CAGR 40.45%, closed drawdown 15.93%, marked drawdown 20.00%, fresh net 73,631.16.

## Proposals

### Vortex confirms the trade

- Rule: Longs need the Vortex oscillator (14) above 0; shorts need it below 0.
- Why: The Vortex indicator compares the current high-low range against the prior bar's range; the round tests entries only when the oscillator is on the trade side.
- Result: FAILED — 7-year CAGR 40.29% not above 40.45%
- base_28: CAGR 40.29%, trades 736, net 242436.58, closed DD 15.92%, marked DD 20.02%, without best 186355.83

### TRIX confirms the trade

- Rule: Longs need TRIX (15) above 0%; shorts need it below 0%.
- Why: TRIX is the percent change of a triple-smoothed EMA of the close; the round tests entries only when the smoothed trend is on the trade side.
- Result: FAILED — 7-year CAGR 37.47% not above 40.45%
- base_28: CAGR 37.47%, trades 682, net 206971.34, closed DD 12.87%, marked DD 19.45%, without best 170819.37

### Klinger oscillator confirms the trade

- Rule: Longs need the Klinger volume oscillator (34, 55, 13) above its signal line; shorts need it below.
- Why: The Klinger volume oscillator weighs volume by the bar range and the trend; the round tests entries only when the oscillator is on the trade side of its signal.
- Result: FAILED — 7-year CAGR 40.21% not above 40.45%
- base_28: CAGR 40.21%, trades 717, net 241369.14, closed DD 17.12%, marked DD 18.64%, without best 184795.68

### Elder Force Index confirms the trade

- Rule: Longs need the Elder Force Index (13) above 0; shorts need it below 0.
- Why: The Elder Force Index is an EMA of the close change times volume; the round tests entries only when the force is on the trade side.
- Result: FAILED — closed drawdown 16.95% deeper than 15.93%
- base_28: CAGR 40.47%, trades 744, net 244776.0, closed DD 16.95%, marked DD 20.0%, without best 188862.78

### Ease of Movement confirms the trade

- Rule: Longs need Ease of Movement (14) above 0; shorts need it below 0.
- Why: Ease of Movement divides the bar's price move by its relative volume; the round tests entries only when the move is on the trade side.
- Result: FAILED — 2024-2026 fresh marked drawdown 23.90% deeper than 23.11%
- base_28: CAGR 41.27%, trades 727, net 255787.96, closed DD 13.89%, marked DD 18.47%, without best 199227.87

### Chandelier exit confirms the trade

- Rule: Longs need the Chandelier exit (22 bars, 3 ATR) up; shorts need it down.
- Why: The Chandelier exit trails the high minus 3 ATR (or the low plus 3 ATR); the round tests entries only when the exit points on the trade side.
- Result: PASSED — passed every bar
- base_28: CAGR 40.75%, trades 742, net 248601.21, closed DD 15.9%, marked DD 19.94%, without best 191811.24
- pool_40: CAGR 40.75%, trades 742, net 248601.21, closed DD 15.9%, marked DD 19.94%, without best 191811.24
- Monte Carlo: ruin 0.0, losing year 0.069, median return 36.32%, p95 drawdown 13.03%
- Walk-forward: 5 of 5 folds positive, out-of-sample PF 2.04
- Multiple testing: deflated Sharpe 1.0, Bonferroni p 7e-06, trials 187

### Only trade when the efficiency ratio is above 0.3

- Rule: Skip entries when the Kaufman efficiency ratio (20 bars) sits below 0.3.
- Why: The Kaufman efficiency ratio is the net move divided by the path it took; below 0.3 the market is chopping. The round tests a 0.3 floor.
- Result: FAILED — 7-year CAGR 39.95% not above 40.45%
- base_28: CAGR 39.95%, trades 621, net 237903.21, closed DD 12.44%, marked DD 19.2%, without best 184438.04

### Ulcer index cap 5

- Rule: Skip entries when the 14-bar Ulcer index is above 5.
- Why: The Ulcer index is the root mean square of the drawdown from the rolling high; the round tests a cap at 5 to skip deep, painful pullbacks.
- Result: FAILED — 7-year CAGR 39.60% not above 40.45%
- base_28: CAGR 39.6%, trades 702, net 233281.26, closed DD 17.63%, marked DD 20.83%, without best 177627.56

### Only trade when EEM is above its SMA(50)

- Rule: Skip entries when the emerging markets ETF is below its SMA(50).
- Why: EEM is a proxy for global risk appetite outside the US; the round tests entries only while it sits above its 50-day average.
- Result: FAILED — 7-year CAGR 24.80% not above 40.45%
- base_28: CAGR 24.8%, trades 353, net 92884.9, closed DD 11.94%, marked DD 14.93%, without best 66370.3

### Only trade when WGMI is above its SMA(50)

- Rule: Skip entries when the crypto miners ETF is below its SMA(50).
- Why: WGMI tracks crypto miners, a high-beta read on the crypto cycle; the round tests entries only while it sits above its 50-day average.
- Result: FAILED — 7-year CAGR 24.34% not above 40.45%
- base_28: CAGR 24.34%, trades 413, net 89893.21, closed DD 13.56%, marked DD 17.16%, without best 71031.35

### Only trade when the VIX9D/VIX ratio is below 1

- Rule: Skip entries when the 9-day VIX sits above the 30-day VIX.
- Why: The VIX9D/VIX ratio reads the very short-term fear against the monthly VIX; above 1 the near-term stress is spiking. The round tests entries only below 1.
- Result: FAILED — 7-year CAGR 27.87% not above 40.45%
- base_28: CAGR 27.87%, trades 601, net 114748.11, closed DD 14.11%, marked DD 17.67%, without best 87092.05

### Only trade when VVIX is below its SMA(50)

- Rule: Skip entries when the VVIX volatility-of-volatility index is above its SMA(50).
- Why: VVIX measures how expensive VIX options are, a read on volatility-of-volatility; the round tests entries only while it sits below its 50-day average.
- Result: FAILED — 7-year CAGR 29.73% not above 40.45%
- base_28: CAGR 29.73%, trades 431, net 129606.59, closed DD 17.23%, marked DD 18.2%, without best 98751.36

## Decision

- Ship: True — Chandelier exit confirms the trade passed every bar with the highest 7-year CAGR

