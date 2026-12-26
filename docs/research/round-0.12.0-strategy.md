# Round 0.12.0 strategy note: the native research agent on the 0.6.0 baseline with new families

Generated 2026-12-26T04:19:33+00:00. Paper research only.

- Baseline: 868 trades, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%.
- Attribution: 868 closed trades, 0 skipped signals.
- Memory: 87 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0, 0.10.0 and 0.11.0, 137 prior trials counted in the deflated Sharpe.
- Gate baseline (the 0.6.0 strategy measured the same way as the proposals): 736 trades, net 244,581.44, 7-year CAGR 40.45%, closed drawdown 15.93%, marked drawdown 20.00%, fresh net 73,631.16.

## Proposals

### Taker buy/sell ratio confirms the trade

- Rule: Longs need a taker buy/sell ratio of at least 1; shorts need at most 1.
- Why: Aggressive order flow shows who is crossing the spread: a breakout with more taker buying than selling has real demand behind it. The journal had no taker bucket, so the round tests the idea directly.
- Result: FAILED — 7-year CAGR 25.93% not above 40.45%
- base_28: CAGR 25.93%, trades 445, net 100574.07, closed DD 10.85%, marked DD 14.74%, without best 81448.29

### Top trader long/short ratio cap 2

- Rule: Skip longs when the top trader long/short ratio is above 2.
- Why: When top traders are heavily net long the long side is crowded and the next breakout has little fresh demand left. The round caps the top trader long/short ratio at 2 for longs.
- Result: FAILED — 7-year CAGR 39.70% not above 40.45%
- base_28: CAGR 39.7%, trades 716, net 234614.4, closed DD 15.97%, marked DD 20.0%, without best 179201.74

### DVOL cap 70

- Rule: Skip entries when the BTC implied volatility (DVOL) close is above 70.
- Why: High implied volatility means expensive options and a stressed tape; breakouts taken in a high-vol regime whipsaw more. The round caps the Deribit DVOL close at 70.
- Result: FAILED — 7-year CAGR 28.86% not above 40.45%
- base_28: CAGR 28.86%, trades 597, net 122485.71, closed DD 14.75%, marked DD 14.51%, without best 92094.44

### Only trade when the 10-year minus 3-month yield is above 0

- Rule: Skip entries when the 10-year minus 3-month yield is below 0.
- Why: An inverted yield curve has preceded risk-asset drawdowns; the round tests entries only while the 10-year minus 3-month yield is positive.
- Result: FAILED — 7-year CAGR 14.21% not above 40.45%
- base_28: CAGR 14.21%, trades 437, net 38349.51, closed DD 15.59%, marked DD 20.02%, without best 26603.59

### Only trade when HYG/LQD is above its SMA(50)

- Rule: Skip entries when the HYG/LQD credit ratio is below its SMA(50).
- Why: The high-yield over investment-grade ETF ratio is a credit risk appetite gauge; the round tests entries only while credit is strong.
- Result: FAILED — 7-year CAGR 19.41% not above 40.45%
- base_28: CAGR 19.41%, trades 478, net 61555.75, closed DD 17.77%, marked DD 22.41%, without best 42547.46

### Only trade when copper/gold is above its SMA(50)

- Rule: Skip entries when the copper/gold ratio is below its SMA(50).
- Why: Copper over gold is the classic growth impulse gauge; the round tests entries only while the ratio sits above its 50-day average.
- Result: FAILED — 7-year CAGR 10.67% not above 40.45%
- base_28: CAGR 10.67%, trades 323, net 25831.55, closed DD 13.96%, marked DD 17.1%, without best 13739.8

### Only trade when the S&P 500 is above its SMA(200)

- Rule: Skip entries when the S&P 500 is below its SMA(200).
- Why: Equity risk appetite spills into crypto; the round tests entries only while the S&P 500 sits above its 200-day average.
- Result: FAILED — 7-year CAGR 28.28% not above 40.45%
- base_28: CAGR 28.28%, trades 577, net 117868.76, closed DD 17.16%, marked DD 18.88%, without best 86656.98

### Only trade when alts beat BTC over 50 days

- Rule: Skip entries when the equal-weight alt basket underperformed BTC over the last 50 days.
- Why: Alt seasons are when the alt basket outperforms BTC; the round tests entries only while the equal-weight alt basket beat BTC over the last 50 days.
- Result: FAILED — 7-year CAGR 12.33% not above 40.45%
- base_28: CAGR 12.33%, trades 272, net 31413.87, closed DD 10.27%, marked DD 20.48%, without best 20713.14

### Only trade when the 30-day dispersion is above 15%

- Rule: Skip entries when the 30-day cross-sectional dispersion is below 15%.
- Why: Trend following needs coins to move apart; when the 28 coins move together there is no cross-sectional trend to catch. The round tests entries only above a 15% dispersion.
- Result: FAILED — 7-year CAGR 22.66% not above 40.45%
- base_28: CAGR 22.66%, trades 254, net 79464.97, closed DD 8.18%, marked DD 17.29%, without best 55381.27

### Close within 10% of the 20-day VWAP

- Rule: Skip longs when the close is more than 10% above the 120-bar VWAP and shorts when more than 10% below.
- Why: A close far from the volume-weighted average price is stretched; the round caps the distance from the 20-day VWAP at 10% on each side.
- Result: FAILED — 7-year CAGR 32.61% not above 40.45%
- base_28: CAGR 32.61%, trades 538, net 155327.78, closed DD 14.93%, marked DD 15.05%, without best 119672.56

## Decision

- Ship: False — no proposal passed every bar; the strategy stays as in round 0.6.0

