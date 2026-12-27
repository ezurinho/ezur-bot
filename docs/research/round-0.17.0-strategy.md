# Round 0.17.0 strategy note: the native research agent on the 0.6.0 baseline with new families

Generated 2026-12-27T05:35:00+00:00. Paper research only.

- Baseline: 868 trades, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%.
- Attribution: 868 closed trades, 0 skipped signals.
- Memory: 134 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0, 0.10.0, 0.11.0, 0.12.0, 0.13.0, 0.14.0, 0.15.0 and 0.16.0, 198 prior trials counted in the deflated Sharpe.
- Gate baseline (the 0.6.0 strategy plus the 0.15.0 and 0.16.0 promotions measured the same way as the proposals): 706 trades, net 269,082.91, 7-year CAGR 42.21%, closed drawdown 14.86%, marked drawdown 18.95%, fresh net 84,404.17.

## Proposals

### Only trade when the return entropy is below 0.9

- Rule: Skip entries when the 50-bar return entropy sits above 0.9 (noisy tape).
- Why: Trades when the return entropy was high lost money: 6 trades, 17% wins, -0.47 R each, PF 0.16, net -3,256.43.
- Result: FAILED — 7-year CAGR 41.92% not above 42.21%
- base_28: CAGR 41.92%, trades 676, net 264880.77, closed DD 13.22%, marked DD 18.65%, without best 205837.39

### Only trade when the Hurst exponent is above 0.5

- Rule: Skip entries when the 100-bar Hurst exponent of returns is below 0.5 (anti-persistent tape).
- Why: The Hurst exponent from rescaled range analysis reads whether moves persist (above 0.5) or fade (below 0.5); the round tests entries only on a persistent tape.
- Result: FAILED — 7-year CAGR 35.80% not above 42.21%
- base_28: CAGR 35.8%, trades 633, net 187938.02, closed DD 13.87%, marked DD 19.83%, without best 147560.42

### Only trade when the return entropy is below 0.9

- Rule: Skip entries when the 50-bar return entropy is above 0.9 (noisy tape).
- Why: Shannon entropy of the last 50 log returns measures how spread the moves are across bins; low entropy means an ordered tape, high entropy means noise.
- Result: FAILED — 7-year CAGR 41.92% not above 42.21%
- base_28: CAGR 41.92%, trades 676, net 264880.77, closed DD 13.22%, marked DD 18.65%, without best 205837.39

### Only trade when the Garman-Klass volatility is below 2%

- Rule: Skip entries when the 20-bar Garman-Klass volatility is above 2% per bar.
- Why: The Garman-Klass estimator uses open, high, low and close to read volatility more efficiently than close-to-close; the round tests entries only in calmer bars.
- Result: FAILED — 7-year CAGR 33.11% not above 42.21%
- base_28: CAGR 33.11%, trades 568, net 160061.02, closed DD 14.31%, marked DD 18.22%, without best 119257.78

### Relative Vigor Index confirms the trade

- Rule: Longs need the Relative Vigor Index (10 bars) above its signal line; shorts need it below.
- Why: The Relative Vigor Index compares the close-to-open move with the bar range; in an uptrend closes sit near the top of the range and the oscillator stays above its signal.
- Result: FAILED — 7-year CAGR 40.38% not above 42.21%
- base_28: CAGR 40.38%, trades 695, net 243631.59, closed DD 14.18%, marked DD 19.87%, without best 188345.89

### Center of Gravity confirms the trade

- Rule: Longs need the Center of Gravity (10 bars) above its signal line; shorts need it below.
- Why: Ehlers Center of Gravity oscillator weights recent prices; it turns before the price and the round tests entries only when it agrees with the trade side.
- Result: FAILED — 7-year CAGR 39.04% not above 42.21%
- base_28: CAGR 39.04%, trades 656, net 226087.1, closed DD 11.77%, marked DD 17.56%, without best 174818.8

### Stochastic RSI confirms the trade

- Rule: Longs need the Stochastic RSI %K above its %D; shorts need it below.
- Why: The Stochastic RSI applies the stochastic formula to RSI; the round tests entries only when %K is on the trade side of %D.
- Result: FAILED — 7-year CAGR 33.37% not above 42.21%
- base_28: CAGR 33.37%, trades 585, net 162694.12, closed DD 12.86%, marked DD 18.46%, without best 133803.71

### Z-score confirms the trade side

- Rule: Longs need the close above its 50-bar mean (z-score above 0); shorts need it below.
- Why: The z-score reads how far the close sits from its 50-bar mean in standard deviations; the round tests entries only when the price is on the trade side of its mean.
- Result: FAILED — 7-year CAGR 42.21% not above 42.21%
- base_28: CAGR 42.21%, trades 706, net 269082.91, closed DD 14.86%, marked DD 18.95%, without best 209119.74

### Only trade when HYG is above its SMA(50)

- Rule: Skip entries when the high yield credit ETF is below its SMA(50).
- Why: HYG is the high yield credit ETF; credit risk appetite usually leads or confirms risk assets like crypto.
- Result: FAILED — 7-year CAGR 29.67% not above 42.21%
- base_28: CAGR 29.67%, trades 329, net 129079.93, closed DD 12.42%, marked DD 19.05%, without best 96212.96

### Only trade when SLV is above its SMA(50)

- Rule: Skip entries when the silver ETF is below its SMA(50).
- Why: Silver is a hard-asset and reflation proxy; the round tests entries only while SLV trends above its SMA(50).
- Result: FAILED — 7-year CAGR 22.74% not above 42.21%
- base_28: CAGR 22.74%, trades 347, net 79887.46, closed DD 13.59%, marked DD 17.15%, without best 56978.23

### Only trade when SMH is above its SMA(50)

- Rule: Skip entries when the semiconductor ETF is below its SMA(50).
- Why: Semiconductors are the high-beta growth sleeve of the equity market; the round tests entries only while SMH trends above its SMA(50).
- Result: FAILED — 7-year CAGR 26.40% not above 42.21%
- base_28: CAGR 26.4%, trades 439, net 103891.1, closed DD 13.8%, marked DD 17.88%, without best 81254.55

### Only trade when USDJPY is above its SMA(50)

- Rule: Skip entries when the dollar-yen pair is below its SMA(50).
- Why: The dollar-yen pair is the carry-trade gauge; a rising dollar against the yen usually goes with risk-on.
- Result: FAILED — 7-year CAGR 17.64% not above 42.21%
- base_28: CAGR 17.64%, trades 492, net 52970.87, closed DD 25.57%, marked DD 25.41%, without best 34720.21

### Only trade when the VXN/VIX ratio is below 1

- Rule: Skip entries when the tech implied volatility ratio is above 1.
- Why: VXN is the Nasdaq implied volatility index; when it sits above VIX the options market expects more stress in tech than in the broad market.
- Result: FAILED — 7-year CAGR -0.14% not above 42.21%
- base_28: CAGR -0.14%, trades 4, net -248.68, closed DD 0.99%, marked DD 5.0%, without best -202.67

## Decision

- Ship: False — no proposal passed every bar; the strategy stays as in round 0.6.0

