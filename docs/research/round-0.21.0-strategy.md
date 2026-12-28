# Round 0.21.0 strategy note: the native research agent on the 0.6.0 baseline with new families

Generated 2026-12-28T03:10:57+00:00. Paper research only.

- Baseline: 868 trades, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%.
- Attribution: 868 closed trades, 0 skipped signals.
- Memory: 194 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0, 0.10.0, 0.11.0, 0.12.0, 0.13.0, 0.14.0, 0.15.0, 0.16.0, 0.17.0, 0.18.0, 0.19.0 and 0.20.0, 246 prior trials counted in the deflated Sharpe.
- Gate baseline (the 0.6.0 strategy plus the 0.15.0 and 0.19.0 promotions measured the same way as the proposals): 706 trades, net 269,082.91, 7-year CAGR 42.21%, closed drawdown 14.86%, marked drawdown 18.95%, fresh net 84,404.17.

## Proposals

### Only trade when the HMA slope is above 0

- Rule: Skip entries when the Hull moving average slope is negative.
- Why: The Hull moving average is a weighted average of a weighted average; its slope reads direction with little lag.
- Result: FAILED — 7-year CAGR 35.87% not above 42.21%
- base_28: CAGR 35.87%, trades 299, net 188705.09, closed DD 9.78%, marked DD 19.23%, without best 142741.37

### Only trade when the ALMA slope is above 0

- Rule: Skip entries when the Arnaud Legoux moving average slope is negative.
- Why: ALMA smooths with a Gaussian window and a right offset, so it reacts fast with little noise.
- Result: FAILED — 7-year CAGR 35.87% not above 42.21%
- base_28: CAGR 35.87%, trades 295, net 188648.39, closed DD 9.85%, marked DD 18.87%, without best 142649.53

### Only trade when the Chande momentum is above 0

- Rule: Skip entries when the 14-bar Chande momentum oscillator is below 0.
- Why: The Chande momentum oscillator weighs up bars against down bars; above zero the buyers hold the tape.
- Result: FAILED — 7-year CAGR 35.87% not above 42.21%
- base_28: CAGR 35.87%, trades 295, net 188648.39, closed DD 9.85%, marked DD 18.87%, without best 142649.53

### Only trade when the Yang-Zhang volatility ratio is below 1

- Rule: Skip entries when the 10-bar Yang-Zhang volatility is above the 50-bar Yang-Zhang volatility.
- Why: The Yang-Zhang estimator reads volatility from open, high, low and close; a short/long ratio below 1 means the tape is calming.
- Result: FAILED — 7-year CAGR 17.78% not above 42.21%
- base_28: CAGR 17.78%, trades 332, net 53602.33, closed DD 14.02%, marked DD 22.84%, without best 39476.82

### Only trade when the variance ratio is above 1

- Rule: Skip entries when the 100-bar variance ratio (5-bar returns against 1-bar returns) sits below 1.
- Why: Lo and MacKinlay's variance ratio above 1 means returns trend; below 1 they mean-revert.
- Result: FAILED — 7-year CAGR 9.20% not above 42.21%
- base_28: CAGR 9.2%, trades 231, net 21293.36, closed DD 6.41%, marked DD 18.6%, without best 18547.24

### Only trade when the McGinley slope is above 0

- Rule: Skip entries when the McGinley dynamic slope is negative.
- Why: The McGinley dynamic speeds up in fast markets and slows down in slow ones; its slope reads direction.
- Result: FAILED — 7-year CAGR 35.87% not above 42.21%
- base_28: CAGR 35.87%, trades 295, net 188648.39, closed DD 9.85%, marked DD 18.87%, without best 142649.53

### Only trade when XLY and XLP are above their SMA(50)

- Rule: Skip entries when the cyclicals/staples ratio (XLY/XLP) is below its SMA(50).
- Why: Cyclicals against staples reads the consumer risk appetite.
- Result: FAILED — 7-year CAGR 16.51% not above 42.21%
- base_28: CAGR 16.51%, trades 356, net 47857.31, closed DD 15.81%, marked DD 17.36%, without best 31632.97

### Only trade when XLE and XLV are above their SMA(50)

- Rule: Skip entries when the energy/health ratio (XLE/XLV) is below its SMA(50).
- Why: Energy against health care reads the value and defensive rotation of the equity market.
- Result: FAILED — 7-year CAGR 23.86% not above 42.21%
- base_28: CAGR 23.86%, trades 338, net 86815.14, closed DD 13.93%, marked DD 16.57%, without best 61500.29

### Only trade when TIP and TLT are above their SMA(50)

- Rule: Skip entries when the breakeven ratio (TIP/TLT) is below its SMA(50).
- Why: TIP against TLT reads the inflation breakeven and the bond tape.
- Result: FAILED — 7-year CAGR 21.56% not above 42.21%
- base_28: CAGR 21.56%, trades 429, net 73066.3, closed DD 14.28%, marked DD 23.24%, without best 49788.59

### Only trade when GDX is above its SMA(50)

- Rule: Skip entries when the gold miners ETF is below its SMA(50).
- Why: Gold miners read the real-rate and liquidity cycle next to gold.
- Result: FAILED — 7-year CAGR 25.94% not above 42.21%
- base_28: CAGR 25.94%, trades 351, net 100661.85, closed DD 11.99%, marked DD 23.42%, without best 74721.79

### Only trade when EWG is above its SMA(50)

- Rule: Skip entries when the Germany ETF is below its SMA(50).
- Why: Germany is the export engine of Europe; a firm EWG reads a calm global growth tape.
- Result: FAILED — 7-year CAGR 28.49% not above 42.21%
- base_28: CAGR 28.49%, trades 327, net 119538.84, closed DD 12.01%, marked DD 17.62%, without best 91481.38

### Only trade in the turn of the month

- Rule: Skip entries outside the last 3 and the first 3 days of the month.
- Why: The turn-of-month effect is the old seasonal bid around the month change; a 3-day window on each side is the standard test.
- Result: FAILED — 7-year CAGR 2.77% not above 42.21%
- base_28: CAGR 2.77%, trades 84, net 5262.51, closed DD 7.61%, marked DD 15.48%, without best 3604.5

## Decision

- Ship: False — no proposal passed every bar; the strategy stays as in round 0.6.0

