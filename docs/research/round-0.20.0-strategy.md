# Round 0.20.0 strategy note: the native research agent on the 0.6.0 baseline with new families

Generated 2026-12-27T19:48:54+00:00. Paper research only.

- Baseline: 868 trades, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%.
- Attribution: 868 closed trades, 0 skipped signals.
- Memory: 136 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0, 0.10.0, 0.11.0, 0.12.0, 0.13.0, 0.14.0, 0.15.0, 0.16.0 and 0.17.0, 234 prior trials counted in the deflated Sharpe.
- Gate baseline (the 0.6.0 strategy plus the 0.15.0, 0.16.0 and 0.17.0 promotions measured the same way as the proposals): 706 trades, net 269,082.91, 7-year CAGR 42.21%, closed drawdown 14.86%, marked drawdown 18.95%, fresh net 84,404.17.

## Proposals

### Coppock curve confirms the trade

- Rule: Longs need the Coppock curve above 0; shorts need it below 0.
- Why: The Coppock curve is the weighted average of two rate-of-change lines; above zero the monthly trend is up.
- Result: FAILED — 7-year CAGR 41.33% not above 42.21%
- base_28: CAGR 41.33%, trades 703, net 256525.45, closed DD 14.9%, marked DD 19.05%, without best 198400.89

### Elder Impulse confirms the trade

- Rule: Longs need the Elder Impulse up (EMA13 rising and MACD histogram rising); shorts need it down.
- Why: The Elder Impulse combines the EMA13 slope and the MACD histogram slope into one colour.
- Result: FAILED — marked drawdown 19.22% deeper than 18.95%
- base_28: CAGR 42.92%, trades 701, net 279498.15, closed DD 14.57%, marked DD 19.22%, without best 219198.64

### Only trade when the ADX rating is above 25

- Rule: Skip entries when the ADX rating (today and 14 bars ago) sits below 25.
- Why: The ADX rating smooths the ADX with its own value 14 bars ago; higher values mean a stronger trend.
- Result: FAILED — 7-year CAGR 40.12% not above 42.21%
- base_28: CAGR 40.12%, trades 686, net 240126.71, closed DD 12.76%, marked DD 17.62%, without best 184963.03

### Only trade when the T3 slope is above 0

- Rule: Skip entries when the T3 moving average slope is negative.
- Why: Tillson's T3 is a six-times smoothed EMA; its slope reads direction with little lag.
- Result: FAILED — 7-year CAGR 36.57% not above 42.21%
- base_28: CAGR 36.57%, trades 319, net 196559.5, closed DD 9.96%, marked DD 20.09%, without best 148067.09

### Only trade when the linear regression R2 is above 0.5

- Rule: Skip entries when the 20-bar R squared of the close sits below 0.5.
- Why: R squared from a linear fit reads how clean the trend is; low values mean noise.
- Result: FAILED — 7-year CAGR 41.46% not above 42.21%
- base_28: CAGR 41.46%, trades 549, net 258316.3, closed DD 15.41%, marked DD 17.18%, without best 200200.11

### Only trade when the bar range is below the average

- Rule: Skip entries when the last bar range is above 0.8 times the 7-bar average range.
- Why: A narrow bar (NR7-like) marks a contraction before a breakout.
- Result: FAILED — 7-year CAGR 1.99% not above 42.21%
- base_28: CAGR 1.99%, trades 54, net 3703.91, closed DD 4.14%, marked DD 6.05%, without best 2546.43

### Only trade when XLF is above its SMA(50)

- Rule: Skip entries when the financials ETF is below its SMA(50).
- Why: Financials read the credit and risk cycle of the equity market.
- Result: FAILED — 7-year CAGR 31.05% not above 42.21%
- base_28: CAGR 31.05%, trades 411, net 140953.35, closed DD 13.12%, marked DD 19.32%, without best 106187.66

### Only trade when XLK is above its SMA(50)

- Rule: Skip entries when the technology ETF is below its SMA(50).
- Why: Technology is the high-beta growth sleeve of the equity market.
- Result: FAILED — 7-year CAGR 25.54% not above 42.21%
- base_28: CAGR 25.54%, trades 419, net 97887.62, closed DD 13.72%, marked DD 20.98%, without best 69737.61

### Only trade when LQD is above its SMA(50)

- Rule: Skip entries when the investment grade credit ETF is below its SMA(50).
- Why: Investment grade credit reads the credit risk appetite next to the high yield ETF.
- Result: FAILED — 7-year CAGR 16.30% not above 42.21%
- base_28: CAGR 16.3%, trades 268, net 46957.83, closed DD 10.93%, marked DD 15.69%, without best 29352.26

### Only trade when GVZ is below its SMA(50)

- Rule: Skip entries when the gold volatility index is above its SMA(50).
- Why: GVZ is the Cboe gold ETF volatility index; a calm gold tape usually goes with a calmer risk tape.
- Result: FAILED — 7-year CAGR 30.71% not above 42.21%
- base_28: CAGR 30.71%, trades 397, net 137947.12, closed DD 13.23%, marked DD 19.35%, without best 102070.28

### Only trade when EWJ is above its SMA(50)

- Rule: Skip entries when the Japan ETF is below its SMA(50).
- Why: Japan is the funding side of the carry trade; a firm EWJ reads a calm carry tape.
- Result: FAILED — 7-year CAGR 22.86% not above 42.21%
- base_28: CAGR 22.86%, trades 359, net 80645.17, closed DD 13.61%, marked DD 15.19%, without best 58000.07

### Only trade when XLP is below its SMA(50)

- Rule: Skip entries when the staples ETF is above its SMA(50).
- Why: Staples are the defensive sleeve: a strong XLP usually goes with risk-off.
- Result: FAILED — 7-year CAGR 15.71% not above 42.21%
- base_28: CAGR 15.71%, trades 266, net 44440.9, closed DD 8.1%, marked DD 16.06%, without best 30971.55

## Decision

- Ship: False — no proposal passed every bar; the strategy stays as in round 0.6.0

