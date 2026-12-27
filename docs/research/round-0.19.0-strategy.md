# Round 0.19.0 strategy note: the native research agent on the 0.6.0 baseline with new families

Generated 2026-12-27T12:42:43+00:00. Paper research only.

- Baseline: 868 trades, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%.
- Attribution: 868 closed trades, 0 skipped signals.
- Memory: 135 ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, 0.9.0, 0.10.0, 0.11.0, 0.12.0, 0.13.0, 0.14.0, 0.15.0, 0.16.0 and 0.17.0, 222 prior trials counted in the deflated Sharpe.
- Gate baseline (the 0.6.0 strategy plus the 0.15.0, 0.16.0 and 0.17.0 promotions measured the same way as the proposals): 706 trades, net 269,082.91, 7-year CAGR 42.21%, closed drawdown 14.86%, marked drawdown 18.95%, fresh net 84,404.17.

## Proposals

### Only trade when the Vertical Horizontal Filter is above 0.3

- Rule: Skip entries when the VHF sits below 0.3.
- Why: Trades when the vhf bucket was low lost money: 90 trades, 22% wins, -0.16 R each, PF 0.51, net -37,347.20.
- Result: FAILED — marked drawdown 19.12% deeper than 18.95%
- base_28: CAGR 42.66%, trades 669, net 275576.14, closed DD 12.76%, marked DD 19.12%, without best 214761.58

### Only trade when the return entropy is below 0.9

- Rule: Skip entries when the 50-bar return entropy sits above 0.9 (noisy tape).
- Why: Trades when the return entropy was high lost money: 6 trades, 17% wins, -0.47 R each, PF 0.16, net -3,256.43.
- Result: FAILED — 7-year CAGR 41.92% not above 42.21%
- base_28: CAGR 41.92%, trades 676, net 264880.77, closed DD 13.22%, marked DD 18.65%, without best 205837.39

### Twiggs Money Flow confirms the trade

- Rule: Longs need Twiggs Money Flow (21 bars) above 50; shorts need it below 50.
- Why: Twiggs Money Flow weights volume by where the close sits in the true range and smooths it with an EMA; above 50 the buyers hold the bar, below 50 the sellers.
- Result: FAILED — 7-year CAGR 41.76% not above 42.21%
- base_28: CAGR 41.76%, trades 680, net 262570.09, closed DD 15.49%, marked DD 19.86%, without best 203754.91

### Only trade when the Bollinger bandwidth is below 10%

- Rule: Skip entries when the 20-bar Bollinger bandwidth sits above 10% of the middle band.
- Why: The Bollinger bandwidth measures the width of the bands: narrow means a squeeze, wide a stretched tape.
- Result: FAILED — 7-year CAGR 26.46% not above 42.21%
- base_28: CAGR 26.46%, trades 423, net 104298.5, closed DD 16.53%, marked DD 16.9%, without best 73761.6

### Only trade when the Donchian width is above 4%

- Rule: Skip entries when the 20-bar Donchian channel width sits below 4% of the close.
- Why: The Donchian width is the highest high minus the lowest low; a narrow channel is a quiet tape.
- Result: FAILED — 7-year CAGR 33.84% not above 42.21%
- base_28: CAGR 33.84%, trades 702, net 167350.51, closed DD 13.39%, marked DD 18.86%, without best 141389.74

### Only trade when the Chaikin volatility is below 50%

- Rule: Skip entries when the 10-bar Chaikin volatility sits above 50%.
- Why: Chaikin volatility is the rate of change of the EMA of the high-low range: it reads how fast the range is growing.
- Result: FAILED — 7-year CAGR 21.73% not above 42.21%
- base_28: CAGR 21.73%, trades 558, net 73998.78, closed DD 15.19%, marked DD 15.85%, without best 54143.84

### Only trade when the Market Facilitation Index is above 0

- Rule: Skip entries when the bar moved no price per unit of volume.
- Why: Bill Williams' Market Facilitation Index is (high - low) / volume: it reads how much price each unit of volume moved.
- Result: FAILED — 7-year CAGR 42.21% not above 42.21%
- base_28: CAGR 42.21%, trades 706, net 269082.91, closed DD 14.86%, marked DD 18.95%, without best 209119.74

### Only trade when the Vertical Horizontal Filter is above 0.3

- Rule: Skip entries when the 28-bar Vertical Horizontal Filter sits below 0.3.
- Why: The Vertical Horizontal Filter divides the span by the noise: a high value is a trend, a low value a congested tape.
- Result: FAILED — marked drawdown 19.12% deeper than 18.95%
- base_28: CAGR 42.66%, trades 669, net 275576.14, closed DD 12.76%, marked DD 19.12%, without best 214761.58

### Only trade when MSTR is above its SMA(50)

- Rule: Skip entries when MicroStrategy, the levered bitcoin proxy, is below its SMA(50).
- Why: MSTR is the most levered listed proxy for bitcoin; its trend reads the equity side of crypto risk appetite.
- Result: FAILED — 7-year CAGR 19.11% not above 42.21%
- base_28: CAGR 19.11%, trades 317, net 60026.54, closed DD 11.94%, marked DD 12.92%, without best 40140.77

### Only trade when COIN is above its SMA(50)

- Rule: Skip entries when Coinbase is below its SMA(50).
- Why: Coinbase is the listed crypto exchange; its trend reads crypto equity appetite.
- Result: FAILED — 7-year CAGR 11.16% not above 42.21%
- base_28: CAGR 11.16%, trades 283, net 27415.29, closed DD 12.79%, marked DD 21.47%, without best 16432.55

### Only trade when IWM is above its SMA(50)

- Rule: Skip entries when the small caps ETF is below its SMA(50).
- Why: Small caps are the risk appetite sleeve of the US equity market.
- Result: FAILED — 7-year CAGR 26.63% not above 42.21%
- base_28: CAGR 26.63%, trades 355, net 105524.28, closed DD 14.1%, marked DD 19.42%, without best 79027.69

### Only trade when VGK is above its SMA(50)

- Rule: Skip entries when the Europe ETF is below its SMA(50).
- Why: VGK reads European equity risk appetite, a second read on global risk next to the US.
- Result: FAILED — 7-year CAGR 26.62% not above 42.21%
- base_28: CAGR 26.62%, trades 358, net 105459.34, closed DD 11.92%, marked DD 17.57%, without best 80073.81

### Only trade when UNG is above its SMA(50)

- Rule: Skip entries when the natural gas ETF is below its SMA(50).
- Why: Natural gas is the other energy leg next to oil; its trend reads the commodity risk bid.
- Result: FAILED — 7-year CAGR 5.44% not above 42.21%
- base_28: CAGR 5.44%, trades 271, net 11224.85, closed DD 11.05%, marked DD 20.4%, without best 9423.6

### Only trade when USDCAD is below its SMA(50)

- Rule: Skip entries when the dollar against the Canadian dollar is above its SMA(50).
- Why: The Canadian dollar is a petro-currency: a falling USDCAD usually goes with a firmer commodity and risk bid.
- Result: FAILED — 7-year CAGR 17.48% not above 42.21%
- base_28: CAGR 17.48%, trades 260, net 52222.48, closed DD 11.87%, marked DD 19.28%, without best 36268.58

## Decision

- Ship: False — no proposal passed every bar; the strategy stays as in round 0.6.0

