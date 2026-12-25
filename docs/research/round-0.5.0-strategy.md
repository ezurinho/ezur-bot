# Round 0.5.0 strategy research: hour-of-day entry filters, 30-day momentum filter, trend filter in days and near-miss refinements

Paper research only. No account, no key, no order. Tests 12 hour-of-day entry filters on the baseline 28-coin trades, 16 strategy variants on the 8 active coins and 6 pre-registered combinations against the shipped 0.3.9 construction. The strategy, the profile and the 2027 coin list stay as they are unless a variant passes every bar below.

- Pre-registration: `docs/research/round-0.5.0-preregistration.md` (sha256 `ee5647a92fe705e6cf8d53f30d722cda9d985e36e43d5566d0410014b1f44154`)
- Window: 2020-01-01 to 2026-12-01; the sealed holdout is not opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP.
- Hypotheses: 12 hour-of-day entry filters, 16 strategy variants, 6 combinations.

## Baseline: the 0.3.9 shipped construction on 7 years

| Trades | Win rate | Profit factor | Net | Return | 7-year CAGR | Max DD (closed, peak) | Max DD (marked, peak) | Losing years |
|---|---|---|---|---|---|---|---|---|
| 922 | 30.1% | 2.23 | 483,584.25 | 1934.3% | 53.79% | 14.97% | 15.74% | none |

Per year: 2020 16,528.09, 2021 8,565.02, 2022 3,701.56, 2023 75,635.18, 2024 126,299.09, 2025 20,043.33, 2026 232,811.98

2024-2026 fresh start: 475 trades, net 73,235.50, closed DD 14.97%, marked DD 26.21%, losing years: none.

## Stage A: hour-of-day entry filters (baseline 28-coin trades)

| Variant | Rule | Removed | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|---|
| skip_00 | no 00:00 UTC entries | 852 | 768 | 184,549.82 | 35.49% | 16.46% | 16.99% | none | no | 7-year CAGR 35.49% not above 53.79% |
| skip_04 | no 04:00 UTC entries | 922 | 702 | 350,918.64 | 47.29% | 16.98% | 17.33% | none | no | 7-year CAGR 47.29% not above 53.79% |
| skip_08 | no 08:00 UTC entries | 625 | 845 | 324,264.57 | 45.75% | 14.18% | 18.16% | none | no | 7-year CAGR 45.75% not above 53.79% |
| skip_12 | no 12:00 UTC entries | 705 | 808 | 465,305.55 | 52.98% | 14.80% | 15.28% | none | no | 7-year CAGR 52.98% not above 53.79% |
| skip_16 | no 16:00 UTC entries | 981 | 759 | 352,290.41 | 47.36% | 16.97% | 17.45% | none | no | 7-year CAGR 47.36% not above 53.79% |
| skip_20 | no 20:00 UTC entries | 927 | 730 | 191,814.16 | 36.15% | 13.69% | 19.59% | 2022 | no | 7-year CAGR 36.15% not above 53.79% |
| skip_funding | no 00:00, 08:00, 16:00 UTC entries | 2458 | 455 | 83,571.65 | 23.34% | 12.95% | 18.98% | 2020 | no | 7-year CAGR 23.34% not above 53.79% |
| skip_00_16 | no 00:00, 16:00 UTC entries | 1833 | 612 | 122,308.53 | 28.84% | 14.08% | 16.77% | none | no | 7-year CAGR 28.84% not above 53.79% |
| skip_04_20 | no 04:00, 20:00 UTC entries | 1849 | 548 | 138,492.66 | 30.77% | 14.51% | 16.73% | 2022, 2025 | no | 7-year CAGR 30.77% not above 53.79% |
| skip_asia | no 00:00, 04:00, 08:00 UTC entries | 2399 | 475 | 69,909.34 | 20.99% | 10.72% | 18.40% | none | no | 7-year CAGR 20.99% not above 53.79% |
| skip_us | no 12:00, 16:00, 20:00 UTC entries | 2613 | 401 | 87,007.45 | 23.89% | 13.08% | 24.11% | 2022, 2025 | no | 7-year CAGR 23.89% not above 53.79% |
| skip_12_16 | no 12:00, 16:00 UTC entries | 1686 | 644 | 247,914.82 | 40.70% | 15.25% | 17.28% | none | no | 7-year CAGR 40.70% not above 53.79% |

## Stage B: strategy variants (8 active coins)

| Variant | Change | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|
| momentum_30d_5 | momentum_days 30, momentum_min 5.0 | 675 | 128,448.10 | 29.59% | 11.19% | 13.02% | none | no | 7-year CAGR 29.59% not above 53.79% |
| momentum_30d_10 | momentum_days 30, momentum_min 10.0 | 578 | 37,182.23 | 13.90% | 13.87% | 17.33% | none | no | 7-year CAGR 13.90% not above 53.79% |
| momentum_30d_20 | momentum_days 30, momentum_min 20.0 | 330 | 29,486.28 | 11.77% | 9.05% | 16.17% | none | no | 7-year CAGR 11.77% not above 53.79% |
| momentum_90d_10 | momentum_days 90, momentum_min 10.0 | 457 | 57,720.95 | 18.64% | 14.60% | 19.05% | 2023, 2025 | no | 7-year CAGR 18.64% not above 53.79% |
| momentum_90d_20 | momentum_days 90, momentum_min 20.0 | 344 | 55,462.90 | 18.17% | 11.89% | 11.96% | 2025 | no | 7-year CAGR 18.17% not above 53.79% |
| filter_days_30 | filter_days 30 | 981 | 337,140.77 | 46.50% | 16.35% | 16.95% | none | no | 7-year CAGR 46.50% not above 53.79% |
| filter_days_45 | filter_days 45 | 884 | 347,386.54 | 47.09% | 13.33% | 14.61% | none | no | 7-year CAGR 47.09% not above 53.79% |
| filter_days_60 | filter_days 60 | 835 | 279,393.78 | 42.91% | 15.99% | 16.38% | none | no | 7-year CAGR 42.91% not above 53.79% |
| stop_325 | stop_atr 3.25 | 949 | 314,371.94 | 45.15% | 14.20% | 15.93% | none | no | 7-year CAGR 45.15% not above 53.79% |
| stop_350 | stop_atr 3.5 | 955 | 286,631.09 | 43.39% | 17.79% | 18.04% | none | no | 7-year CAGR 43.39% not above 53.79% |
| trail_35 | trail_atr_k 3.5 | 1051 | 203,676.81 | 37.19% | 15.54% | 16.18% | none | no | 7-year CAGR 37.19% not above 53.79% |
| channel_26 | channel 26 | 1030 | 369,146.95 | 48.29% | 16.49% | 18.16% | none | no | 7-year CAGR 48.29% not above 53.79% |
| channel_34 | channel 34 | 921 | 309,278.87 | 44.84% | 14.38% | 16.28% | none | no | 7-year CAGR 44.84% not above 53.79% |
| filter_250 | filter 250 | 904 | 382,405.41 | 48.99% | 13.97% | 15.72% | none | no | 7-year CAGR 48.99% not above 53.79% |
| adx_min_28 | adx_min 28.0 | 905 | 308,811.45 | 44.81% | 15.00% | 16.89% | none | no | 7-year CAGR 44.81% not above 53.79% |
| adx_min_30 | adx_min 30.0 | 862 | 256,050.81 | 41.29% | 18.37% | 18.72% | 2025 | no | 7-year CAGR 41.29% not above 53.79% |

## Stage C: combinations (8 active coins)

| Variant | Base | Hour filter | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|---|
| skip_12_trail_35 | trail_35 | no 12:00 UTC entries | 882 | 203,622.11 | 37.19% | 14.95% | 15.59% | none | no | 7-year CAGR 37.19% not above 53.79% |
| skip_12_stop_325 | stop_325 | no 12:00 UTC entries | 836 | 266,453.29 | 42.03% | 17.43% | 17.78% | none | no | 7-year CAGR 42.03% not above 53.79% |
| skip_12_momentum_30d_10 | momentum_30d_10 | no 12:00 UTC entries | 506 | 43,918.63 | 15.59% | 19.69% | 22.19% | 2025 | no | 7-year CAGR 15.59% not above 53.79% |
| skip_funding_trail_35 | trail_35 | no 00:00, 08:00, 16:00 UTC entries | 464 | 56,775.11 | 18.45% | 13.42% | 16.56% | 2020 | no | 7-year CAGR 18.45% not above 53.79% |
| skip_12_channel_26 | channel_26 | no 12:00 UTC entries | 880 | 396,279.81 | 49.70% | 15.41% | 17.01% | none | no | 7-year CAGR 49.70% not above 53.79% |
| skip_16_momentum_30d_10 | momentum_30d_10 | no 16:00 UTC entries | 448 | 35,531.93 | 13.47% | 11.62% | 16.84% | 2025 | no | 7-year CAGR 13.47% not above 53.79% |

## Chosen

- Name: baseline (stage baseline)
- Strategy params: {"adx_min": 25.0, "adx_period": 14, "atr_period": 14, "channel": 30, "excluded_entry_weekdays": [6], "filter": 200, "long_only": false, "rr": 6.0, "stop_atr": 3.0, "target_mode": "trailing", "trail_atr_k": 4.0}
- 7 years: 922 trades, profit factor 2.225, win rate 30.15%, net 483,584.25, 7-year CAGR 53.79%, closed drawdown 14.97%, marked drawdown 15.74%, losing years: none.
- Without the best trade: net 373,596.56, CAGR 48.52%, closed drawdown 14.97%, marked drawdown 15.74%.
- 2024-2026 fresh start: 475 trades, net 73,235.50, closed drawdown 14.97%, marked drawdown 26.21%, losing years: none.
- Real engine 2026_only: replay 21,105.46 / 135 trades against the engine 20,889.85 / 137 trades (net 1.02%, trades 1.48%, accepted).
- Real engine 2024_2026: replay 74,182.58 / 419 trades against the engine 66,308.63 / 430 trades (net 10.61%, trades 2.63%, accepted).
- Monte Carlo (2,000 draws of one year): median +52.29% (p5 +2.43%, p95 +196.74%), median max drawdown 7.27% (p95 13.23%), 3.4% chance of a losing year, 0.0% ruin.
- Walk-forward: 5 of 5 folds positive, out-of-sample profit factor 2.199.
- Multiple testing: deflated Sharpe 1.0 (bar 0.95), Bonferroni p 0.0 (bar 0.05), 64 trials counted.

## Decision

- Ship: no.
- Reason: no variant passed the pre-registered bars; the strategy stays as in round 0.3.9.

