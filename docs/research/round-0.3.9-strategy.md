# Round 0.3.9 strategy research: regime risk scaling on the new baseline, month-of-year filters, volatility regime, breakout distance, RSI and ADX caps

Paper research only. No account, no key, no order. Tests 8 regime risk scaling variants on the new 0.3.8 baseline (no Sunday fills), 6 month-of-year entry filters, 3 Bitcoin volatility regime filters, 6 breakout, RSI and ADX variants on the 8 active coins and 5 pre-registered combinations against the shipped 0.3.8 construction. The strategy, the profile and the 2027 coin list stay as they are unless a variant passes every bar below.

- Pre-registration: `docs/research/round-0.3.9-preregistration.md` (sha256 `b86ae485dd9cb61f6ebdbb012e6d17d7641d3605f484b53181e41a0aae654219`)
- Window: 2020-01-01 to 2026-12-01; the sealed holdout is not opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP.
- Hypotheses: 8 regime risk scaling variants, 6 month-of-year entry filters, 3 Bitcoin volatility regime filters, 6 breakout, RSI and ADX variants, 5 combinations.

## Baseline: the 0.3.8 shipped construction on 7 years

| Trades | Win rate | Profit factor | Net | Return | 7-year CAGR | Max DD (closed, peak) | Max DD (marked, peak) | Losing years |
|---|---|---|---|---|---|---|---|---|
| 922 | 30.1% | 2.23 | 483,584.25 | 1934.3% | 53.79% | 14.97% | 15.74% | none |

Per year: 2020 16,528.09, 2021 8,565.02, 2022 3,701.56, 2023 75,635.18, 2024 126,299.09, 2025 20,043.33, 2026 232,811.98

2024-2026 fresh start: 475 trades, net 73,235.50, closed DD 14.97%, marked DD 26.21%, losing years: none.

## Stage A: regime risk scaling (baseline 28-coin trades, research only)

| Variant | Rule | Scaled entries | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|---|
| regime_125_075 | BTC 200d SMA: x1.25 above, x0.75 below | 349 | 919 | 562,819.83 | 57.00% | 17.17% | 17.46% | none | no | closed drawdown 17.17% deeper than 14.97% |
| regime_150_050 | BTC 200d SMA: x1.5 above, x0.5 below | 349 | 918 | 614,282.31 | 58.89% | 20.28% | 20.52% | none | no | closed drawdown 20.28% deeper than 14.97% |
| regime_120_080 | BTC 200d SMA: x1.2 above, x0.8 below | 349 | 921 | 534,656.96 | 55.90% | 16.54% | 16.84% | none | no | closed drawdown 16.54% deeper than 14.97% |
| regime_130_070 | BTC 200d SMA: x1.3 above, x0.7 below | 349 | 918 | 588,270.80 | 57.95% | 17.80% | 18.08% | none | no | closed drawdown 17.80% deeper than 14.97% |
| regime_125_050 | BTC 200d SMA: x1.25 above, x0.5 below | 349 | 919 | 450,740.83 | 52.33% | 17.17% | 17.51% | none | no | 7-year CAGR 52.33% not above 53.79% |
| regime_150_075 | BTC 200d SMA: x1.5 above, x0.75 below | 349 | 918 | 767,224.09 | 63.84% | 20.28% | 20.49% | none | no | closed drawdown 20.28% deeper than 14.97% |
| regime_above_125 | BTC 200d SMA: x1.25 above, x1 below | 0 | 919 | 644,104.08 | 59.93% | 17.17% | 17.42% | none | no | closed drawdown 17.17% deeper than 14.97% |
| regime_below_075 | BTC 200d SMA: x1 above, x0.75 below | 349 | 922 | 396,037.65 | 49.69% | 13.97% | 15.17% | none | no | 7-year CAGR 49.69% not above 53.79% |

## Stage B: month-of-year entry filters (baseline 28-coin trades)

| Filter | Rule | Removed | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|---|
| skip_sep | no Sep entries | 440 | 869 | 504,722.41 | 54.68% | 15.78% | 15.94% | none | no | closed drawdown 15.78% deeper than 14.97% |
| skip_aug | no Aug entries | 413 | 823 | 229,014.30 | 39.27% | 17.98% | 17.88% | none | no | 7-year CAGR 39.27% not above 53.79% |
| skip_jun | no Jun entries | 415 | 820 | 404,867.85 | 50.14% | 18.65% | 18.84% | 2022 | no | 7-year CAGR 50.14% not above 53.79% |
| skip_q3 | no Jul, Aug, Sep entries | 1311 | 641 | 159,461.35 | 33.04% | 14.02% | 18.57% | 2025 | no | 7-year CAGR 33.04% not above 53.79% |
| skip_may_sep | no May, Jun, Jul, Aug, Sep entries | 2152 | 469 | 121,908.08 | 28.79% | 12.53% | 17.87% | none | no | 7-year CAGR 28.79% not above 53.79% |
| skip_dec | no Dec entries | 402 | 860 | 510,360.69 | 54.92% | 15.78% | 15.94% | none | no | closed drawdown 15.78% deeper than 14.97% |

## Stage B: Bitcoin volatility regime filters (baseline 28-coin trades, research only)

| Filter | Rule | Removed | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|---|
| btc_vol_gt_60 | no entries when BTC 30d vol is above 60% | 1371 | 599 | 347,160.43 | 47.08% | 14.71% | 15.10% | 2021 | no | 7-year CAGR 47.08% not above 53.79% |
| btc_vol_gt_80 | no entries when BTC 30d vol is above 80% | 472 | 782 | 502,080.34 | 54.57% | 15.78% | 16.14% | none | no | closed drawdown 15.78% deeper than 14.97% |
| btc_vol_gt_100 | no entries when BTC 30d vol is above 100% | 123 | 887 | 471,546.31 | 53.26% | 15.78% | 15.95% | none | no | 7-year CAGR 53.26% not above 53.79% |

## Stage B: breakout distance, RSI and ADX caps (single-symbol backtests, 8 active coins)

Baseline on the 8 active coins only: 922 trades, net 483,584.25, 7-year CAGR 53.79%, closed DD 14.97%, marked DD 15.74%.

| Variant | Change | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|
| max_breakout_15 | max_breakout_atr 1.5 | 932 | 207,706.56 | 37.53% | 16.37% | 20.13% | none | no | 7-year CAGR 37.53% not above 53.79% |
| max_breakout_20 | max_breakout_atr 2.0 | 940 | 345,866.22 | 47.00% | 15.66% | 16.34% | none | no | 7-year CAGR 47.00% not above 53.79% |
| rsi_40_70 | rsi_period 14, rsi_min 40.0, rsi_max 70.0 | 185 | 44,081.53 | 15.63% | 9.54% | 10.62% | 2026 | no | 7-year CAGR 15.63% not above 53.79% |
| rsi_50_80 | rsi_period 14, rsi_min 50.0, rsi_max 80.0 | 333 | 147,372.09 | 31.76% | 16.31% | 18.09% | 2022, 2026 | no | 7-year CAGR 31.76% not above 53.79% |
| adx_max_40 | adx_max 40.0 | 595 | 201,632.47 | 37.02% | 9.51% | 15.57% | 2025 | no | 7-year CAGR 37.02% not above 53.79% |
| adx_max_35 | adx_max 35.0 | 422 | 116,663.71 | 28.12% | 7.03% | 12.23% | none | no | 7-year CAGR 28.12% not above 53.79% |

## Stage C: combinations

| Combo | Base | Month filter | Vol filter | Regime | Scaled entries | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| regime_125_075_skip_sep | baseline | no Sep entries | none | BTC 200d SMA: x1.25 above, x0.75 below | 326 | 867 | 583,539.88 | 57.78% | 17.26% | 17.50% | none | no | closed drawdown 17.26% deeper than 14.97% |
| regime_125_075_btc_vol_gt_80 | baseline | none | no entries when BTC 30d vol is above 80% | BTC 200d SMA: x1.25 above, x0.75 below | 287 | 781 | 619,892.34 | 59.09% | 19.36% | 19.67% | none | no | closed drawdown 19.36% deeper than 14.97% |
| regime_125_075_max_breakout_20 | max_breakout_20 | none | none | BTC 200d SMA: x1.25 above, x0.75 below | 357 | 938 | 382,733.00 | 49.01% | 14.83% | 15.21% | none | no | 7-year CAGR 49.01% not above 53.79% |
| regime_125_075_rsi_40_70 | rsi_40_70 | none | none | BTC 200d SMA: x1.25 above, x0.75 below | 65 | 185 | 48,778.18 | 16.72% | 9.17% | 9.60% | 2026 | no | 7-year CAGR 16.72% not above 53.79% |
| regime_125_075_adx_max_40 | adx_max_40 | none | none | BTC 200d SMA: x1.25 above, x0.75 below | 227 | 595 | 251,762.44 | 40.98% | 11.08% | 13.58% | 2025 | no | 7-year CAGR 40.98% not above 53.79% |

## Chosen

- Decision: **False** — no variant passed the pre-registered bars; the strategy stays as in round 0.3.8
- Chosen: baseline (baseline)
- 7 years: 922 trades, profit factor 2.23, net 483,584.25, 7-year CAGR 53.79%, closed DD 14.97%, marked DD 15.74%, losing years: none
- Without the best trade: net 373,596.56, 7-year CAGR 48.52%, closed DD 14.97%, marked DD 15.74%, losing years: none
- 2024-2026 fresh start: 475 trades, net 73,235.50, closed DD 14.97%, marked DD 26.21%, losing years: none

## Real engine check

- 2026_only: replay 21,105.46/135 trades, engine 20,889.85/137 trades, net diff 1.02%, trades diff 1.48%, accepted: True
- 2024_2026: replay 74,182.58/419 trades, engine 66,308.63/430 trades, net diff 10.61%, trades diff 2.63%, accepted: True

## Monte Carlo (2,000 draws of one year)

- median return 52.29% (p5 2.43%, p95 196.74%), median max DD 7.27% (p95 13.23%), chance losing year 3.4%, chance ruin 0.0%

## Limits

- The 7-year window includes 2020-2023, which were used in earlier rounds to pick the base rules, so this is still in-sample research, not a live forward record.
- The core list is the four coins with a real funding file (data availability, not a performance pick). Only BTC, ETH, SOL and XRP charge real funding.
- Stage B strategy variants screen on the 8 coins that ever pass the rule; a passing variant is re-run on all 28 base coins and on the 40-coin pool before it can ship.
- The month filter removes trades by the fill time (`opened_ts`); the engine checks the UTC month of the fill bar (`excluded_entry_months`). The Bitcoin volatility regime filter is research only: the engine does not implement it.
- The regime risk scaling multiplies the risk budget above and below the BTC 200-day moving average. The engine does not implement it yet, so a passing regime variant is research only.
- The marked-to-market drawdown is the pain while trades are open; the closed drawdown is the pain after they close. Both are shown.
- The sealed holdout from 2026-12-01 is still untouched.

Nothing here is a promise. The losing years are shown on purpose.
