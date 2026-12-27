# Round 0.16.0 strategy note: the native research agent on the 0.6.0 baseline with new families

Generated 2026-12-27T01:27:13+00:00. Paper research only.

- Baseline: 868 trades, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%.
- Attribution: 868 closed trades, 0 skipped signals.
- Memory: 134 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0, 0.10.0, 0.11.0, 0.12.0, 0.13.0, 0.14.0 and 0.15.0, 186 prior trials counted in the deflated Sharpe.
- Gate baseline (the 0.6.0 strategy plus the 0.15.0 promotion measured the same way as the proposals): 742 trades, net 248,601.21, 7-year CAGR 40.75%, closed drawdown 15.90%, marked drawdown 19.94%, fresh net 75,428.63.

## Proposals

### Only trade when the TTM squeeze is off

- Rule: Skip entries while the TTM squeeze (20 bars, 2.0 Bollinger, 1.5 Keltner) is on.
- Why: The TTM squeeze marks a volatility contraction inside the Bollinger bands and the Keltner channel; the round tests entries only after the squeeze releases.
- Result: FAILED — 2024-2026 fresh marked drawdown 24.91% deeper than 23.08%
- base_28: CAGR 43.37%, trades 712, net 286338.66, closed DD 14.93%, marked DD 19.66%, without best 224107.95

### Chaikin oscillator confirms the trade

- Rule: Longs need the Chaikin oscillator (3, 10) above 0; shorts need it below 0.
- Why: The Chaikin oscillator is the 3-bar EMA minus the 10-bar EMA of the accumulation-distribution line; the round tests entries only when the money flow is on the trade side.
- Result: FAILED — closed drawdown 18.12% deeper than 15.90%
- base_28: CAGR 41.41%, trades 722, net 257748.3, closed DD 18.12%, marked DD 20.25%, without best 200379.56

### Detrended price oscillator confirms the trade

- Rule: Longs need the Detrended price oscillator (20 bars) above 0; shorts need it below 0.
- Why: The Detrended price oscillator subtracts a displaced moving average from the close, so it reads the cycle position without the trend; the round tests entries only when it is on the trade side.
- Result: FAILED — 7-year CAGR 28.14% not above 40.75%
- base_28: CAGR 28.14%, trades 594, net 116782.58, closed DD 17.78%, marked DD 17.43%, without best 86411.02

### Know Sure Thing confirms the trade

- Rule: Longs need the Know Sure Thing above its 9-bar signal; shorts need it below.
- Why: The Know Sure Thing sums four smoothed rate-of-change lines; the round tests entries only when the KST is on the trade side of its signal.
- Result: PASSED — passed every bar
- base_28: CAGR 42.21%, trades 706, net 269082.91, closed DD 14.86%, marked DD 18.95%, without best 209119.74
- pool_40: CAGR 42.21%, trades 706, net 269082.91, closed DD 14.86%, marked DD 18.95%, without best 209119.74
- Monte Carlo: ruin 0.0, losing year 0.059, median return 37.89%, p95 drawdown 12.14%
- Walk-forward: 5 of 5 folds positive, out-of-sample PF 2.161
- Multiple testing: deflated Sharpe 1.0, Bonferroni p 1e-06, trials 199

### Mass index cap 27

- Rule: Skip entries when the Mass index (25 bars) is above 27.
- Why: The Mass index sums the 9-bar EMA of the high-low range over the 9-bar EMA of that EMA; above 27 it warns of a reversal. The round tests a cap at 27.
- Result: FAILED — 7-year CAGR 34.19% not above 40.75%
- base_28: CAGR 34.19%, trades 723, net 170856.81, closed DD 17.5%, marked DD 20.09%, without best 125506.81

### Balance of Power confirms the trade

- Rule: Longs need the Balance of Power (14 bars) above 0; shorts need it below 0.
- Why: The Balance of Power is the EMA of (close - open) / (high - low); the round tests entries only when buyers or sellers hold the bar.
- Result: FAILED — 7-year CAGR 39.71% not above 40.75%
- base_28: CAGR 39.71%, trades 732, net 234727.52, closed DD 15.8%, marked DD 19.89%, without best 181147.06

### Fisher transform confirms the trade

- Rule: Longs need the Fisher transform (10 bars) above 0; shorts need it below 0.
- Why: The Fisher transform turns the price position in its range into a Gaussian-like oscillator; the round tests entries only when it is on the trade side.
- Result: FAILED — 7-year CAGR 39.46% not above 40.75%
- base_28: CAGR 39.46%, trades 732, net 231475.49, closed DD 15.77%, marked DD 19.03%, without best 180107.31

### Price Volume Trend confirms the trade

- Rule: Longs need the Price Volume Trend (20 bars) above 0; shorts need it below 0.
- Why: The Price Volume Trend adds volume weighted by the bar return to a running total; the round tests entries only when the trend is on the trade side.
- Result: FAILED — 7-year CAGR 40.28% not above 40.75%
- base_28: CAGR 40.28%, trades 742, net 242281.47, closed DD 16.94%, marked DD 19.94%, without best 186810.34

### Only trade when the realized skew is above 0

- Rule: Skip entries when the 20-bar realized skewness of returns sits below 0.
- Why: Realized skewness measures the lopsidedness of recent returns; crypto returns often turn negative-skewed before drops. The round tests entries only while the skew is positive.
- Result: FAILED — 7-year CAGR 31.26% not above 40.75%
- base_28: CAGR 31.26%, trades 381, net 142854.13, closed DD 14.59%, marked DD 15.67%, without best 106726.47

### Only trade when the variance risk premium is above 0

- Rule: Skip entries when the DVOL index sits below its 30-day realized volatility.
- Why: The variance risk premium is the DVOL index minus the 30-day realized volatility; a positive premium means options price more vol than has shown up. The round tests entries only while it is positive.
- Result: FAILED — 7-year CAGR 27.66% not above 40.75%
- base_28: CAGR 27.66%, trades 268, net 113159.74, closed DD 9.28%, marked DD 15.27%, without best 83062.53

### Only trade when TLT is above its SMA(50)

- Rule: Skip entries when the long bond ETF is below its SMA(50).
- Why: TLT is the 20-year Treasury bond ETF; it reads the long end of the rate market. The round tests entries only while it sits above its 50-day average.
- Result: FAILED — 7-year CAGR 13.35% not above 40.75%
- base_28: CAGR 13.35%, trades 269, net 35118.58, closed DD 8.94%, marked DD 13.17%, without best 18198.14

### Only trade when the return autocorrelation is above 0

- Rule: Skip entries when the 20-bar return autocorrelation sits below 0.
- Why: Return autocorrelation measures whether recent moves persist or fade; the round tests entries only while the 20-bar autocorrelation is positive.
- Result: FAILED — 7-year CAGR 19.51% not above 40.75%
- base_28: CAGR 19.51%, trades 442, net 62075.66, closed DD 10.16%, marked DD 18.7%, without best 54907.08

## Decision

- Ship: True — Know Sure Thing confirms the trade passed every bar with the highest 7-year CAGR

