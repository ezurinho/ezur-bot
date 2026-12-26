# Round 0.13.0 strategy note: the native research agent on the 0.6.0 baseline with new families

Generated 2026-12-26T08:50:22+00:00. Paper research only.

- Baseline: 868 trades, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%.
- Attribution: 868 closed trades, 0 skipped signals.
- Memory: 97 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0, 0.10.0, 0.11.0 and 0.12.0, 147 prior trials counted in the deflated Sharpe.
- Gate baseline (the 0.6.0 strategy measured the same way as the proposals): 736 trades, net 244,581.44, 7-year CAGR 40.45%, closed drawdown 15.93%, marked drawdown 20.00%, fresh net 73,631.16.

## Proposals

### CCI confirms the trade

- Rule: Longs need CCI above 0; shorts need CCI below 0.
- Why: Trades when CCI was mid lost money: 37 trades, 14% wins, -0.53 R each, PF 0.13, net -42,672.02.
- Result: FAILED — 7-year CAGR 40.45% not above 40.45%
- base_28: CAGR 40.45%, trades 736, net 244581.44, closed DD 15.93%, marked DD 20.0%, without best 188730.64

### Bollinger %B confirms the trade

- Rule: Longs need Bollinger %B at or above 0.5; shorts need it at or below 0.5.
- Why: Trades when Bollinger %B was mid lost money: 57 trades, 16% wins, -0.40 R each, PF 0.12, net -60,263.56.
- Result: FAILED — 7-year CAGR 40.45% not above 40.45%
- base_28: CAGR 40.45%, trades 736, net 244581.44, closed DD 15.93%, marked DD 20.0%, without best 188730.64

### Ichimoku confirms the trade

- Rule: Longs need the close above the Ichimoku cloud (9, 26, 52); shorts need it below.
- Why: Trades when the close was inside the cloud lost money: 46 trades, 24% wins, -0.07 R each, PF 0.89, net -3,198.49.
- Result: FAILED — 7-year CAGR 39.32% not above 40.45%
- base_28: CAGR 39.32%, trades 727, net 229651.07, closed DD 14.16%, marked DD 19.79%, without best 190776.39

### MACD confirms the trade

- Rule: Longs need the MACD histogram (12, 26, 9) above 0; shorts need it below 0.
- Why: The MACD histogram shows whether the fast EMA is pulling away from the slow EMA on the trade side; a breakout with the histogram against it is often a fake. The journal had no MACD bucket, so the round tests the idea directly.
- Result: FAILED — closed drawdown 15.99% deeper than 15.93%
- base_28: CAGR 43.11%, trades 738, net 282397.05, closed DD 15.99%, marked DD 20.08%, without best 220264.61

### Stochastic confirms the trade

- Rule: Longs need stochastic %K above %D; shorts need %K below %D.
- Why: The stochastic oscillator reads where the close sits in the recent range; the round tests entries only when %K is on the trade side of %D.
- Result: FAILED — 7-year CAGR 38.31% not above 40.45%
- base_28: CAGR 38.31%, trades 657, net 217094.85, closed DD 13.18%, marked DD 19.91%, without best 182621.59

### Bollinger %B cap 1

- Rule: Skip entries when the close is above the upper Bollinger band (20 bars, 2 sigma).
- Why: A close above the upper Bollinger band is stretched; breakouts taken there give back more. The round caps Bollinger %B at 1.
- Result: FAILED — 7-year CAGR 12.58% not above 40.45%
- base_28: CAGR 12.58%, trades 525, net 32304.45, closed DD 13.46%, marked DD 17.65%, without best 21902.61

### MFI cap 80

- Rule: Skip entries when the Money Flow Index (14) is above 80.
- Why: The Money Flow Index weights the RSI by volume; above 80 the move is crowded. The round caps MFI at 80.
- Result: FAILED — 7-year CAGR 22.89% not above 40.45%
- base_28: CAGR 22.89%, trades 671, net 80819.17, closed DD 19.15%, marked DD 19.33%, without best 59881.97

### CCI cap 100

- Rule: Skip entries when the Commodity Channel Index (20) is above 100.
- Why: A CCI above 100 means the close is far from its average; the round skips entries when the move is already stretched.
- Result: FAILED — 7-year CAGR 7.32% not above 40.45%
- base_28: CAGR 7.32%, trades 344, net 16000.26, closed DD 12.81%, marked DD 19.04%, without best 11683.34

### Supertrend confirms the trade

- Rule: Longs need the Supertrend (10, 3) up; shorts need it down.
- Why: Supertrend trails an ATR band and flips when the close crosses it; the round tests entries only with the Supertrend on the trade side.
- Result: FAILED — marked drawdown 20.12% deeper than 20.00%
- base_28: CAGR 40.66%, trades 733, net 247309.68, closed DD 14.43%, marked DD 20.12%, without best 190877.74

### Ichimoku confirms the trade

- Rule: Longs need the close above the Ichimoku cloud (9, 26, 52); shorts need it below.
- Why: The Ichimoku cloud is a classic trend filter; the round tests entries only when the close sits outside the cloud on the trade side.
- Result: FAILED — 7-year CAGR 39.32% not above 40.45%
- base_28: CAGR 39.32%, trades 727, net 229651.07, closed DD 14.16%, marked DD 19.79%, without best 190776.39

### Only trade when WTI oil is above its SMA(50)

- Rule: Skip entries when WTI crude oil is below its SMA(50).
- Why: Crude oil is a growth and inflation gauge; the round tests entries only while WTI sits above its 50-day average.
- Result: FAILED — 7-year CAGR 21.25% not above 40.45%
- base_28: CAGR 21.25%, trades 341, net 71322.06, closed DD 14.2%, marked DD 16.85%, without best 49156.4

### Only trade when AUD/JPY is above its SMA(50)

- Rule: Skip entries when the AUD/JPY carry pair is below its SMA(50).
- Why: AUD/JPY is the classic carry-trade risk gauge; the round tests entries only while the pair sits above its 50-day average.
- Result: FAILED — 7-year CAGR 21.13% not above 40.45%
- base_28: CAGR 21.13%, trades 472, net 70665.67, closed DD 17.18%, marked DD 25.89%, without best 49127.79

### Only trade when the VIX/VIX3M ratio is below 1

- Rule: Skip entries when the VIX is above the 3-month VIX (inverted term structure).
- Why: An inverted VIX term structure (VIX above VIX3M) marks stress; the round skips entries while the curve is backwardated.
- Result: FAILED — 2024-2026 fresh net 73385.40 not above 73631.16
- base_28: CAGR 41.15%, trades 714, net 254019.54, closed DD 13.45%, marked DD 18.2%, without best 198485.72

### Only trade 180 days after a halving

- Rule: Skip entries in the first 180 days after a Bitcoin halving.
- Why: The months right after a halving are often choppy while the supply cut is absorbed; the round tests entries only 180 days after a halving.
- Result: FAILED — 7-year CAGR 38.73% not above 40.45%
- base_28: CAGR 38.73%, trades 677, net 222204.68, closed DD 16.91%, marked DD 20.0%, without best 168849.61

## Decision

- Ship: False — no proposal passed every bar; the strategy stays as in round 0.6.0

