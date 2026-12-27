# Round 0.18.0 strategy note: the native research agent on the 0.6.0 baseline with new families

Generated 2026-12-27T09:38:30+00:00. Paper research only.

- Baseline: 868 trades, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%.
- Attribution: 868 closed trades, 0 skipped signals.
- Memory: 136 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0, 0.10.0, 0.11.0, 0.12.0, 0.13.0, 0.14.0, 0.15.0, 0.16.0 and 0.17.0, 210 prior trials counted in the deflated Sharpe.
- Gate baseline (the 0.6.0 strategy plus the 0.15.0, 0.16.0 and 0.17.0 promotions measured the same way as the proposals): 706 trades, net 269,082.91, 7-year CAGR 42.21%, closed drawdown 14.86%, marked drawdown 18.95%, fresh net 84,404.17.

## Proposals

### Elder Ray confirms the trade

- Rule: Longs need Bull Power above 0 and Bear Power above 0; shorts need both below 0.
- Why: Elder Ray reads the high and the low against a 13-bar EMA: when both powers are positive the bulls hold the bar, and when both are negative the bears hold it.
- Result: FAILED — 7-year CAGR 39.15% not above 42.21%
- base_28: CAGR 39.15%, trades 660, net 227492.79, closed DD 12.96%, marked DD 21.67%, without best 179161.5

### True Strength Index confirms the trade

- Rule: Longs need the TSI (25, 13) above its signal line; shorts need it below.
- Why: The True Strength Index double smooths the bar-to-bar momentum; the round tests entries only when the smoother line is on the trade side of its signal.
- Result: FAILED — closed drawdown 14.87% deeper than 14.86%
- base_28: CAGR 42.27%, trades 706, net 269883.57, closed DD 14.87%, marked DD 18.96%, without best 209823.04

### Schaff Trend Cycle confirms the trade

- Rule: Longs need the STC above 25; shorts need it below 75.
- Why: The Schaff Trend Cycle applies a stochastic step to a MACD, so the trend reads as a 0..100 cycle; classic rules trade only above 25 and below 75.
- Result: FAILED — 7-year CAGR 41.39% not above 42.21%
- base_28: CAGR 41.39%, trades 696, net 257387.46, closed DD 14.87%, marked DD 19.32%, without best 199513.19

### Connors RSI stays below 70

- Rule: Skip entries when Connors RSI sits above 70.
- Why: Connors RSI blends a fast RSI, an RSI of the streak length and the return rank; high readings mark a stretched entry.
- Result: FAILED — 7-year CAGR 7.00% not above 42.21%
- base_28: CAGR 7.0%, trades 359, net 15139.58, closed DD 8.26%, marked DD 16.35%, without best 13055.88

### Ultimate Oscillator confirms the trade

- Rule: Longs need the Ultimate Oscillator above 50; shorts need it below 50.
- Why: Larry Williams' Ultimate Oscillator weighs three timeframes (7, 14, 28); the round tests entries only when it is on the trade side of the middle line.
- Result: FAILED — 7-year CAGR 42.21% not above 42.21%
- base_28: CAGR 42.21%, trades 706, net 269082.91, closed DD 14.86%, marked DD 18.95%, without best 209119.74

### Only trade when KAMA is rising

- Rule: Skip entries when the KAMA slope over the last bar is not positive.
- Why: The Kaufman adaptive moving average follows the price faster when the tape is smooth; its slope reads whether a trend is actually there.
- Result: FAILED — 7-year CAGR 35.87% not above 42.21%
- base_28: CAGR 35.87%, trades 295, net 188648.39, closed DD 9.85%, marked DD 18.87%, without best 142649.53

### Only trade when DBC is above its SMA(50)

- Rule: Skip entries when the broad commodity ETF is below its SMA(50).
- Why: DBC is the Invesco DB Commodity Index Tracking Fund; commodities usually move with growth expectations and risk appetite.
- Result: FAILED — 7-year CAGR 23.28% not above 42.21%
- base_28: CAGR 23.28%, trades 393, net 83200.91, closed DD 13.42%, marked DD 17.57%, without best 59949.93

### Only trade when XLE is above its SMA(50)

- Rule: Skip entries when the energy ETF is below its SMA(50).
- Why: XLE is the Energy Select Sector SPDR; energy is a high-beta growth sleeve that usually rises with recovery hopes.
- Result: FAILED — 7-year CAGR 27.64% not above 42.21%
- base_28: CAGR 27.64%, trades 402, net 112996.25, closed DD 15.8%, marked DD 17.88%, without best 80725.21

### Only trade when FXI is above its SMA(50)

- Rule: Skip entries when the China large-cap ETF is below its SMA(50).
- Why: FXI tracks large-cap Chinese stocks; its trend reads global liquidity and risk appetite.
- Result: FAILED — 7-year CAGR 28.93% not above 42.21%
- base_28: CAGR 28.93%, trades 249, net 123023.55, closed DD 13.09%, marked DD 16.24%, without best 94424.7

### Only trade when AUDJPY is above its SMA(50)

- Rule: Skip entries when the Australian dollar against the yen is below its SMA(50).
- Why: The AUD/JPY pair is a classic risk-on gauge: the Aussie is a carry currency and the yen is the funding currency of the carry trade.
- Result: FAILED — 7-year CAGR 19.63% not above 42.21%
- base_28: CAGR 19.63%, trades 442, net 62643.32, closed DD 17.36%, marked DD 25.24%, without best 42915.88

### Only trade when JNK is above its SMA(50)

- Rule: Skip entries when the high yield bond ETF is below its SMA(50).
- Why: JNK holds US high yield bonds; its trend reads credit risk appetite, which usually leads risk assets.
- Result: FAILED — 7-year CAGR 29.70% not above 42.21%
- base_28: CAGR 29.7%, trades 312, net 129318.7, closed DD 11.89%, marked DD 19.07%, without best 96236.82

### Only trade when XLU is below its SMA(50)

- Rule: Skip entries when the utilities ETF is above its SMA(50).
- Why: Utilities are the defensive sleeve of the market: a strong XLU usually goes with risk-off conditions.
- Result: FAILED — 7-year CAGR 23.52% not above 42.21%
- base_28: CAGR 23.52%, trades 263, net 84702.28, closed DD 11.27%, marked DD 20.26%, without best 60974.06

## Decision

- Ship: False — no proposal passed every bar; the strategy stays as in round 0.6.0

