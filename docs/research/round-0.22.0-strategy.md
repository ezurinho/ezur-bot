# Round 0.22.0 strategy note: the native research agent on the 0.6.0 baseline with new families

Generated 2026-12-28T06:30:29+00:00. Paper research only.

- Baseline: 868 trades, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%.
- Attribution: 868 closed trades, 0 skipped signals.
- Memory: 206 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0, 0.10.0, 0.11.0, 0.12.0, 0.13.0, 0.14.0, 0.15.0, 0.16.0, 0.17.0, 0.18.0, 0.19.0, 0.20.0 and 0.21.0, 258 prior trials counted in the deflated Sharpe.
- Gate baseline (the 0.6.0 strategy plus the 0.15.0 and 0.19.0 promotions measured the same way as the proposals): 706 trades, net 269,082.91, 7-year CAGR 42.21%, closed drawdown 14.86%, marked drawdown 18.95%, fresh net 84,404.17.

## Proposals

### Only trade when the volume oscillator is above 0

- Rule: Skip entries when the 5/20 volume oscillator is below 0%.
- Why: Trades when the vol_osc bucket was below lost money: 114 trades, 26% wins, -0.08 R each, PF 0.84, net -9,367.94.
- Result: FAILED — 7-year CAGR 40.69% not above 42.21%
- base_28: CAGR 40.69%, trades 624, net 247814.13, closed DD 14.42%, marked DD 18.88%, without best 194058.65

### Only trade with the Heikin-Ashi candle colour

- Rule: Longs need a green Heikin-Ashi candle and shorts need a red one.
- Why: Heikin-Ashi candles average the open, high, low and close of the last bars; a green candle reads a calm up tape and a red one a calm down tape.
- Result: FAILED — 7-year CAGR 42.21% not above 42.21%
- base_28: CAGR 42.21%, trades 706, net 269082.91, closed DD 14.86%, marked DD 18.95%, without best 209119.74

### Only trade with the Chande Kroll stop

- Rule: Longs need a close above the long stop and shorts need a close below the short stop.
- Why: The Chande Kroll stop trails the price by a volatility band; a close on the right side of the stop reads a trend that still holds.
- Result: FAILED — 7-year CAGR 37.30% not above 42.21%
- base_28: CAGR 37.3%, trades 634, net 204994.03, closed DD 15.03%, marked DD 19.19%, without best 157975.22

### Only trade when the ZLEMA slope is above 0

- Rule: Skip entries when the zero-lag EMA(20) slope is negative.
- Why: The zero-lag EMA removes the lag of a normal EMA by doubling the newest price; its slope reads direction sooner.
- Result: FAILED — 7-year CAGR 35.87% not above 42.21%
- base_28: CAGR 35.87%, trades 295, net 188648.39, closed DD 9.85%, marked DD 18.87%, without best 142649.53

### Only trade when the Laguerre RSI is above 0.5

- Rule: Skip entries when the Laguerre RSI with gamma 0.5 is below 0.5.
- Why: Ehlers Laguerre RSI filters the price with four cascaded all-pass stages; above 0.5 the buyers hold the tape.
- Result: FAILED — 7-year CAGR 35.86% not above 42.21%
- base_28: CAGR 35.86%, trades 296, net 188604.45, closed DD 9.85%, marked DD 18.87%, without best 142607.47

### Only trade when the volume oscillator is above 0

- Rule: Skip entries when the 5/20 volume oscillator is below 0%.
- Why: The volume oscillator compares a fast and a slow EMA of volume; above zero the crowd is joining the move.
- Result: FAILED — 7-year CAGR 40.69% not above 42.21%
- base_28: CAGR 40.69%, trades 624, net 247814.13, closed DD 14.42%, marked DD 18.88%, without best 194058.65

### Only trade when the A/D line slope is above 0

- Rule: Skip entries when the 20-bar accumulation/distribution line slope is negative.
- Why: The accumulation/distribution line weighs volume by where the close sits in the bar range; a rising line reads real buying.
- Result: FAILED — 7-year CAGR 33.81% not above 42.21%
- base_28: CAGR 33.81%, trades 346, net 166989.67, closed DD 16.53%, marked DD 17.38%, without best 126366.94

### Only trade when value beats growth (VTV/VUG above its SMA(50))

- Rule: Skip entries when the VTV/VUG ratio is below its SMA(50).
- Why: Value against growth reads the rotation between cheap cash-flow stocks and long-duration growth.
- Result: FAILED — 7-year CAGR 21.27% not above 42.21%
- base_28: CAGR 21.27%, trades 262, net 71438.0, closed DD 12.45%, marked DD 16.91%, without best 50716.85

### Only trade when tech leads (QQQ/SPX above its SMA(50))

- Rule: Skip entries when the QQQ/SPX ratio is below its SMA(50).
- Why: Tech against the broad S&P 500 reads the risk appetite of the equity market.
- Result: FAILED — 7-year CAGR 15.44% not above 42.21%
- base_28: CAGR 15.44%, trades 372, net 43283.92, closed DD 15.98%, marked DD 20.06%, without best 30655.5

### Only trade when credit risk is calm (HYG/LQD above its SMA(50))

- Rule: Skip entries when the HYG/LQD ratio is below its SMA(50).
- Why: High-yield credit against investment-grade bonds reads the credit risk appetite.
- Result: FAILED — 7-year CAGR 19.49% not above 42.21%
- base_28: CAGR 19.49%, trades 426, net 61952.59, closed DD 14.35%, marked DD 21.29%, without best 42932.06

### Only trade when XBI is above its SMA(50)

- Rule: Skip entries when the biotech ETF is below its SMA(50).
- Why: Biotech is the long-duration risk sector of the equity market.
- Result: FAILED — 7-year CAGR 34.45% not above 42.21%
- base_28: CAGR 34.45%, trades 336, net 173575.22, closed DD 15.05%, marked DD 16.09%, without best 133250.71

### Only trade when KRE is above its SMA(50)

- Rule: Skip entries when the regional banks ETF is below its SMA(50).
- Why: Regional banks read the credit and rate stress of the real economy.
- Result: FAILED — 7-year CAGR 19.22% not above 42.21%
- base_28: CAGR 19.22%, trades 360, net 60564.84, closed DD 13.06%, marked DD 20.06%, without best 43027.84

### Skip year 1 of the presidential term

- Rule: Skip entries in year 1 of the four-year US presidential term.
- Why: The presidential cycle is the old seasonal test: year 1 after the election is the weakest and year 3 the strongest.
- Result: FAILED — 7-year CAGR 32.42% not above 42.21%
- base_28: CAGR 32.42%, trades 469, net 153444.94, closed DD 13.27%, marked DD 20.15%, without best 117708.11

## Decision

- Ship: False — no proposal passed every bar; the strategy stays as in round 0.6.0

