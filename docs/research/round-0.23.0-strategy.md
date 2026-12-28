# Round 0.23.0 strategy note: the native research agent on the 0.6.0 baseline with new families

Generated 2026-12-28T09:53:37+00:00. Paper research only.

- Baseline: 868 trades, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%.
- Attribution: 868 closed trades, 0 skipped signals.
- Memory: 218 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0, 0.10.0, 0.11.0, 0.12.0, 0.13.0, 0.14.0, 0.15.0, 0.16.0, 0.17.0, 0.18.0, 0.19.0, 0.20.0, 0.21.0 and 0.22.0, 270 prior trials counted in the deflated Sharpe.
- Gate baseline (the 0.6.0 strategy plus the 0.15.0 and 0.19.0 promotions measured the same way as the proposals): 706 trades, net 269,082.91, 7-year CAGR 42.21%, closed drawdown 14.86%, marked drawdown 18.95%, fresh net 84,404.17.

## Proposals

### Only trade when the close is above the daily pivot

- Rule: Skip entries when the close is below the classic pivot point of the previous day.
- Why: Classic floor pivots mark the day's fair price from the previous day's high, low and close; above the pivot the buyers hold the session.
- Result: FAILED — 7-year CAGR 35.87% not above 42.21%
- base_28: CAGR 35.87%, trades 295, net 188648.39, closed DD 9.85%, marked DD 18.87%, without best 142649.53

### Only trade when the close is above the opening range high

- Rule: Skip entries when the close is inside the first 4h bar range of the UTC day.
- Why: The first 4h bar of the UTC day sets the opening range; a close above it reads an early breakout.
- Result: FAILED — 7-year CAGR 35.11% not above 42.21%
- base_28: CAGR 35.11%, trades 267, net 180427.19, closed DD 9.85%, marked DD 13.65%, without best 135879.65

### Only trade when the NVI slope is above 0

- Rule: Skip entries when the 20-bar Negative Volume Index slope is negative.
- Why: The Negative Volume Index moves only on quiet bars; Fosback read a rising NVI as smart money buying.
- Result: FAILED — 7-year CAGR 27.65% not above 42.21%
- base_28: CAGR 27.65%, trades 389, net 113047.71, closed DD 9.66%, marked DD 24.1%, without best 86337.11

### Only trade when the PVI slope is above 0

- Rule: Skip entries when the 20-bar Positive Volume Index slope is negative.
- Why: The Positive Volume Index moves only on busy bars; a rising PVI reads the crowd buying.
- Result: FAILED — 7-year CAGR 36.90% not above 42.21%
- base_28: CAGR 36.9%, trades 300, net 200301.78, closed DD 9.35%, marked DD 19.16%, without best 152468.51

### Only trade when the close is above the monthly anchored VWAP

- Rule: Skip entries when the close is below the VWAP anchored at the start of the month.
- Why: The anchored VWAP is the average price paid since the month started; above it the month's buyers are in profit.
- Result: FAILED — 7-year CAGR 36.44% not above 42.21%
- base_28: CAGR 36.44%, trades 300, net 195104.17, closed DD 9.25%, marked DD 18.76%, without best 148291.15

### Only trade when the close is above the Darvas box high

- Rule: Skip entries when the close is inside the 20-bar Darvas box.
- Why: The Darvas box is the high and low of the last 20 bars; a close above the box high is the classic breakout.
- Result: FAILED — 7-year CAGR 35.87% not above 42.21%
- base_28: CAGR 35.87%, trades 295, net 188648.39, closed DD 9.85%, marked DD 18.87%, without best 142649.53

### Skip the new moon window

- Rule: Skip entries within 2 days of the new moon.
- Why: The lunar cycle is the old seasonal test: returns around the new moon are said to be stronger, so the window is tested both ways.
- Result: FAILED — 7-year CAGR 37.34% not above 42.21%
- base_28: CAGR 37.34%, trades 587, net 205471.5, closed DD 13.77%, marked DD 18.54%, without best 158137.3

### Only trade when XLC/SPX is above its SMA(50)

- Rule: Skip entries when the communication services ratio is below its SMA(50).
- Why: Communication services against the S&P 500 reads the growth and media leadership of the equity market.
- Result: FAILED — 7-year CAGR 23.60% not above 42.21%
- base_28: CAGR 23.6%, trades 293, net 85179.45, closed DD 10.55%, marked DD 11.16%, without best 60301.05

### Only trade when XLI/SPX is above its SMA(50)

- Rule: Skip entries when the industrials ratio is below its SMA(50).
- Why: Industrials against the S&P 500 reads the economic cycle.
- Result: FAILED — 7-year CAGR 24.26% not above 42.21%
- base_28: CAGR 24.26%, trades 314, net 89336.43, closed DD 11.82%, marked DD 19.23%, without best 63615.53

### Only trade when XLB/SPX is above its SMA(50)

- Rule: Skip entries when the materials ratio is below its SMA(50).
- Why: Materials against the S&P 500 reads the commodity cycle.
- Result: FAILED — 7-year CAGR 14.79% not above 42.21%
- base_28: CAGR 14.79%, trades 247, net 40639.41, closed DD 10.28%, marked DD 19.25%, without best 20675.19

### Only trade when IBIT is above its SMA(50)

- Rule: Skip entries when the spot Bitcoin ETF is below its SMA(50).
- Why: IBIT is the spot Bitcoin ETF; its trend reads the flow of the new spot buyers.
- Result: FAILED — 7-year CAGR 37.11% not above 42.21%
- base_28: CAGR 37.11%, trades 540, net 202753.77, closed DD 13.28%, marked DD 18.95%, without best 166523.32

### Only trade when VNQ/SPX is above its SMA(50)

- Rule: Skip entries when the real estate ratio is below its SMA(50).
- Why: Real estate against the S&P 500 reads the rate-sensitive part of the market.
- Result: FAILED — 7-year CAGR 12.32% not above 42.21%
- base_28: CAGR 12.32%, trades 187, net 31379.44, closed DD 11.29%, marked DD 19.93%, without best 13340.31

## Decision

- Ship: False — no proposal passed every bar; the strategy stays as in round 0.6.0

