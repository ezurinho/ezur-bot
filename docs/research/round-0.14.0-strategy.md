# Round 0.14.0 strategy note: the native research agent on the 0.6.0 baseline with new families

Generated 2026-12-26T11:58:24+00:00. Paper research only.

- Baseline: 868 trades, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%.
- Attribution: 868 closed trades, 0 skipped signals.
- Memory: 110 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0, 0.10.0, 0.11.0, 0.12.0 and 0.13.0, 161 prior trials counted in the deflated Sharpe.
- Gate baseline (the 0.6.0 strategy measured the same way as the proposals): 736 trades, net 244,581.44, 7-year CAGR 40.45%, closed drawdown 15.93%, marked drawdown 20.00%, fresh net 73,631.16.

## Proposals

### Only trade when the close is above the Ichimoku cloud

- Rule: Skip entries when the close is not above the Ichimoku cloud (9, 26, 52).
- Why: Trades when the close was inside the cloud lost money: 46 trades, 24% wins, -0.07 R each, PF 0.89, net -3,198.49.
- Result: FAILED — 7-year CAGR 30.01% not above 40.45%
- base_28: CAGR 30.01%, trades 303, net 131992.17, closed DD 15.95%, marked DD 18.82%, without best 102435.47

### Parabolic SAR confirms the trade

- Rule: Longs need the Parabolic SAR (0.02, 0.2) below the close; shorts need it above.
- Why: Parabolic SAR trails the price with an accelerating stop; a breakout against the SAR dots is often a fake. The journal had no Parabolic SAR bucket, so the round tests the idea directly.
- Result: FAILED — closed drawdown 15.94% deeper than 15.93%
- base_28: CAGR 40.93%, trades 741, net 251092.31, closed DD 15.94%, marked DD 20.73%, without best 193683.16

### Keltner channel confirms the trade

- Rule: Longs need the close at or above the Keltner midline; shorts need it at or below.
- Why: The Keltner channel wraps an EMA in ATR bands; the round tests entries only when the close sits on the trade side of the midline.
- Result: FAILED — 7-year CAGR 40.45% not above 40.45%
- base_28: CAGR 40.45%, trades 736, net 244581.44, closed DD 15.93%, marked DD 20.0%, without best 188730.64

### Williams %R confirms the trade

- Rule: Longs need Williams %R (14) at or above -50; shorts need it at or below -50.
- Why: Williams %R reads where the close sits in the 14-bar range; the round tests entries only when the oscillator is on the trade side of -50.
- Result: FAILED — 7-year CAGR 40.28% not above 40.45%
- base_28: CAGR 40.28%, trades 736, net 242192.17, closed DD 15.94%, marked DD 20.0%, without best 186853.45

### Rate of change confirms the trade

- Rule: Longs need the 20-bar rate of change above 0%; shorts need it below 0%.
- Why: The rate of change measures the 20-bar momentum in percent; the round tests entries only when the move is on the trade side.
- Result: FAILED — 7-year CAGR 40.45% not above 40.45%
- base_28: CAGR 40.45%, trades 736, net 244581.44, closed DD 15.93%, marked DD 20.0%, without best 188730.64

### Aroon confirms the trade

- Rule: Longs need the Aroon oscillator (25) above 0; shorts need it below 0.
- Why: The Aroon oscillator compares how recently the high and the low were set; the round tests entries only when the recent extreme is on the trade side.
- Result: FAILED — 7-year CAGR 40.45% not above 40.45%
- base_28: CAGR 40.45%, trades 736, net 244581.44, closed DD 15.93%, marked DD 20.0%, without best 188730.64

### Chaikin Money Flow confirms the trade

- Rule: Longs need Chaikin Money Flow (20) above 0; shorts need it below 0.
- Why: Chaikin Money Flow weights the close position in each bar by volume; the round tests entries only when the money flow is on the trade side.
- Result: FAILED — closed drawdown 17.39% deeper than 15.93%
- base_28: CAGR 41.08%, trades 706, net 253147.09, closed DD 17.39%, marked DD 20.45%, without best 195299.47

### Awesome Oscillator confirms the trade

- Rule: Longs need the Awesome Oscillator (5, 34) above 0; shorts need it below 0.
- Why: The Awesome Oscillator compares the 5-bar and 34-bar median price; the round tests entries only when the fast median is on the trade side.
- Result: FAILED — 7-year CAGR 38.15% not above 40.45%
- base_28: CAGR 38.15%, trades 755, net 215055.7, closed DD 17.17%, marked DD 18.35%, without best 164206.54

### Parkinson volatility cap 2%

- Rule: Skip entries when the 14-bar Parkinson range volatility is above 2% per bar.
- Why: Parkinson volatility reads the high-low range instead of closes; above 2% per 4h bar the move is already wild. The round caps it at 2%.
- Result: FAILED — 7-year CAGR 31.79% not above 40.45%
- base_28: CAGR 31.79%, trades 612, net 147622.95, closed DD 14.23%, marked DD 19.44%, without best 108747.69

### Only trade when the MOVE index is below its SMA(50)

- Rule: Skip entries when the MOVE bond volatility index is above its SMA(50).
- Why: The MOVE index is the bond market's fear gauge; the round tests entries only while it sits below its 50-day average.
- Result: FAILED — 7-year CAGR 27.99% not above 40.45%
- base_28: CAGR 27.99%, trades 404, net 115681.58, closed DD 15.86%, marked DD 18.01%, without best 86281.68

### Only trade when the SKEW index is below its SMA(50)

- Rule: Skip entries when the CBOE SKEW index is above its SMA(50).
- Why: The SKEW index prices tail risk in the S&P 500; the round tests entries only while it sits below its 50-day average.
- Result: FAILED — 7-year CAGR 30.96% not above 40.45%
- base_28: CAGR 30.96%, trades 335, net 140125.51, closed DD 12.98%, marked DD 20.43%, without best 105743.64

### Only trade when the Russell 2000 is above its SMA(200)

- Rule: Skip entries when the Russell 2000 small caps index is below its SMA(200).
- Why: Small caps lead risk appetite; the round tests entries only while the Russell 2000 sits above its 200-day average.
- Result: FAILED — 7-year CAGR 28.29% not above 40.45%
- base_28: CAGR 28.29%, trades 462, net 117986.76, closed DD 16.15%, marked DD 17.16%, without best 87098.36

### Only trade when ARKK is above its SMA(50)

- Rule: Skip entries when the ARK Innovation ETF is above its SMA(50).
- Why: ARKK is a proxy for high-beta growth appetite; the round tests entries only while it sits above its 50-day average.
- Result: FAILED — 7-year CAGR 17.76% not above 40.45%
- base_28: CAGR 17.76%, trades 340, net 53532.26, closed DD 14.58%, marked DD 15.62%, without best 36649.83

## Decision

- Ship: False — no proposal passed every bar; the strategy stays as in round 0.6.0

