# Round 0.24.0 strategy note: the native research agent on the 0.6.0 baseline with new families

Generated 2026-12-28T23:32:47+00:00. Paper research only.

- Baseline: 868 trades, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%.
- Attribution: 868 closed trades, 0 skipped signals.
- Memory: 230 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0, 0.10.0, 0.11.0, 0.12.0, 0.13.0, 0.14.0, 0.15.0, 0.16.0, 0.17.0, 0.18.0, 0.19.0, 0.20.0, 0.21.0, 0.22.0 and 0.23.0, 282 prior trials counted in the deflated Sharpe.
- Gate baseline (the 0.6.0 strategy plus the 0.15.0 and 0.19.0 promotions measured the same way as the proposals): 706 trades, net 269,082.91, 7-year CAGR 42.21%, closed drawdown 14.86%, marked drawdown 18.95%, fresh net 84,404.17.

## Proposals

### Only trade when the FRAMA slope is above 0

- Rule: Skip entries when the 16-bar Fractal Adaptive Moving Average slope is negative.
- Why: The Fractal Adaptive Moving Average speeds up in trends and slows down in noise; a rising FRAMA reads an active trend.
- Result: FAILED — 7-year CAGR 33.83% not above 42.21%
- base_28: CAGR 33.83%, trades 344, net 167200.2, closed DD 10.42%, marked DD 20.0%, without best 123798.38

### Only trade when the PPO histogram is above 0

- Rule: Skip entries when the Percentage Price Oscillator histogram is negative.
- Why: The PPO is the MACD in percent, so it compares across coins; a positive histogram reads momentum turning up.
- Result: FAILED — 7-year CAGR 35.86% not above 42.21%
- base_28: CAGR 35.86%, trades 297, net 188633.67, closed DD 9.83%, marked DD 18.95%, without best 142713.64

### Only trade when the SMI is above 0

- Rule: Skip entries when the Stochastic Momentum Index is below 0.
- Why: The Stochastic Momentum Index measures where the close sits in the recent range; above 0 the buyers hold the range.
- Result: FAILED — 7-year CAGR 35.83% not above 42.21%
- base_28: CAGR 35.83%, trades 301, net 188293.66, closed DD 9.86%, marked DD 18.99%, without best 142359.66

### Only trade when the PFE is above 0

- Rule: Skip entries when the Polarized Fractal Efficiency is negative.
- Why: Polarized Fractal Efficiency measures how straight the path was; a positive value reads an efficient up move.
- Result: FAILED — 7-year CAGR 35.87% not above 42.21%
- base_28: CAGR 35.87%, trades 295, net 188648.39, closed DD 9.85%, marked DD 18.87%, without best 142649.53

### Only trade when the Renko brick is up

- Rule: Skip entries when the last Renko brick is down.
- Why: Renko bricks drop the time and keep only the move; an up brick reads a clean advance.
- Result: FAILED — 7-year CAGR 35.87% not above 42.21%
- base_28: CAGR 35.87%, trades 295, net 188648.39, closed DD 9.85%, marked DD 18.87%, without best 142649.53

### Only trade when the Chande forecast oscillator is above 0

- Rule: Skip entries when the 14-bar Chande Forecast Oscillator is negative.
- Why: The Chande Forecast Oscillator compares the linear regression forecast with the close; above 0 the tape is above its trend.
- Result: FAILED — 7-year CAGR 11.51% not above 42.21%
- base_28: CAGR 11.51%, trades 376, net 28580.99, closed DD 8.33%, marked DD 16.41%, without best 20711.02

### Skip the options expiration week

- Rule: Skip entries in the Monday to Friday week of the third Friday of the month.
- Why: Options expiration week is the old pinning and volatility test: the third Friday of the month is the monthly expiration.
- Result: FAILED — 7-year CAGR 23.57% not above 42.21%
- base_28: CAGR 23.57%, trades 572, net 85001.59, closed DD 14.19%, marked DD 19.15%, without best 64943.54

### Only trade when SOXX/SPX is above its SMA(50)

- Rule: Skip entries when the semiconductor ratio is below its SMA(50).
- Why: Semiconductors against the S&P 500 read the tech cycle that leads crypto risk appetite.
- Result: FAILED — 7-year CAGR 18.98% not above 42.21%
- base_28: CAGR 18.98%, trades 359, net 59394.64, closed DD 11.95%, marked DD 18.79%, without best 39212.1

### Only trade when ITB/SPX is above its SMA(50)

- Rule: Skip entries when the home construction ratio is below its SMA(50).
- Why: Home builders against the S&P 500 read the rates and housing cycle.
- Result: FAILED — 7-year CAGR 14.52% not above 42.21%
- base_28: CAGR 14.52%, trades 279, net 39581.22, closed DD 10.96%, marked DD 17.67%, without best 19275.21

### Only trade when XRT/SPX is above its SMA(50)

- Rule: Skip entries when the retail ratio is below its SMA(50).
- Why: Retail against the S&P 500 reads the consumer.
- Result: FAILED — 7-year CAGR 16.96% not above 42.21%
- base_28: CAGR 16.96%, trades 239, net 49855.51, closed DD 12.41%, marked DD 22.95%, without best 37790.68

### Only trade when EWZ/SPX is above its SMA(50)

- Rule: Skip entries when the Brazil ratio is below its SMA(50).
- Why: Brazil against the S&P 500 reads emerging markets and commodities.
- Result: FAILED — 7-year CAGR 2.96% not above 42.21%
- base_28: CAGR 2.96%, trades 261, net 5672.82, closed DD 14.01%, marked DD 20.03%, without best 3703.19

### Only trade when MARA is above its SMA(50)

- Rule: Skip entries when the crypto miner MARA is below its SMA(50).
- Why: The crypto miner MARA is a high beta read on the Bitcoin miners and the risk appetite.
- Result: FAILED — 7-year CAGR 15.22% not above 42.21%
- base_28: CAGR 15.22%, trades 305, net 42416.59, closed DD 11.83%, marked DD 19.56%, without best 29435.18

## Decision

- Ship: False — research only: no proposal passed every bar; the paper test strategy stays as it is

