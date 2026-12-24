# Round 0.3.6 strategy research: funding crowding filter, funding tilt, Donchian channel ensemble, ATR compression, body quality, volume and slope filters, partial exits, re-entry, break-even and trail-by-R

Paper research only. No account, no key, no order. Tests 22 strategy and risk variants on the 8 active coins, 6 Donchian channel ensemble variants, 8 funding crowding filters on the baseline 28-coin trades and 14 pre-registered combinations against the shipped 0.3.1 construction. The strategy, the profile and the 2027 coin list stay as they are unless a variant passes every bar below.

- Pre-registration: `docs/research/round-0.3.6-preregistration.md` (sha256 `b58b0ff491e8784002bea577621d7bcb48e078fc6bd11120b9dbb79d3ed07862`)
- Window: 2020-01-01 to 2026-12-01; the sealed holdout is not opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP.
- Hypotheses: 22 strategy and risk variants, 6 channel ensemble variants, 8 funding crowding filters, 14 combinations.

## Baseline: the 0.3.1 chosen construction on 7 years

| Trades | Win rate | Profit factor | Net | Return | 7-year CAGR | Max DD (closed, peak) | Max DD (marked, peak) | Losing years |
|---|---|---|---|---|---|---|---|---|
| 998 | 30.1% | 2.06 | 470,941.61 | 1883.8% | 53.23% | 16.91% | 17.24% | none |

Per year: 2020 23,223.34, 2021 9,706.47, 2022 3,107.28, 2023 74,039.60, 2024 120,302.91, 2025 35,019.30, 2026 205,542.72

## Stage A and B: strategy, risk and channel ensemble variants (single-symbol backtests, 8 active coins)

Baseline on the 8 active coins only: 994 trades, net 443,839.32, 7-year CAGR 52.01%, closed DD 16.91%, marked DD 17.24%.

| Variant | Change | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|
| vol_12 | vol_period 20, vol_mult 1.2 | 929 | 394,640.44 | 49.62% | 19.46% | 19.74% | none | no | 7-year CAGR 49.62% not above 53.23% |
| vol_15 | vol_period 20, vol_mult 1.5 | 844 | 342,746.87 | 46.83% | 18.57% | 18.91% | 2025 | no | 7-year CAGR 46.83% not above 53.23% |
| slope_10 | filter_slope_bars 10 | 742 | 187,597.31 | 35.77% | 15.17% | 15.75% | none | no | 7-year CAGR 35.77% not above 53.23% |
| slope_20 | filter_slope_bars 20 | 685 | 160,345.30 | 33.13% | 20.08% | 20.51% | none | no | 7-year CAGR 33.13% not above 53.23% |
| filter_days_100 | filter_days 100 | 756 | 170,311.96 | 34.13% | 17.12% | 17.42% | none | no | 7-year CAGR 34.13% not above 53.23% |
| filter_days_200 | filter_days 200 | 619 | 177,369.14 | 34.82% | 15.68% | 15.98% | 2025 | no | 7-year CAGR 34.82% not above 53.23% |
| mom_30 | momentum_days 30, momentum_min 0.0 | 870 | 247,916.02 | 40.70% | 20.38% | 20.67% | none | no | 7-year CAGR 40.70% not above 53.23% |
| mom_60 | momentum_days 60, momentum_min 0.0 | 688 | 329,396.41 | 46.05% | 17.83% | 18.56% | none | no | 7-year CAGR 46.05% not above 53.23% |
| compression_08 | atr_ratio_max 0.8 | 171 | 4,188.89 | 2.24% | 11.01% | 16.00% | 2020, 2022, 2025 | no | 7-year CAGR 2.24% not above 53.23% |
| compression_09 | atr_ratio_max 0.9 | 328 | 34,535.10 | 13.20% | 13.16% | 22.29% | 2022 | no | 7-year CAGR 13.20% not above 53.23% |
| body_70 | body_min 0.7 | 830 | 281,012.53 | 43.02% | 14.13% | 17.66% | none | no | 7-year CAGR 43.02% not above 53.23% |
| partial_10 | baseline | 1198 | 52,347.75 | 17.51% | 18.18% | 18.62% | 2022 | no | 7-year CAGR 17.51% not above 53.23% |
| partial_15 | baseline | 1073 | 39,354.86 | 14.46% | 19.42% | 20.12% | 2022 | no | 7-year CAGR 14.46% not above 53.23% |
| reentry_1 | baseline | 1082 | 455,253.85 | 52.53% | 16.79% | 17.68% | none | no | 7-year CAGR 52.53% not above 53.23% |
| be_05 | baseline | 1035 | 248,550.91 | 40.75% | 14.18% | 15.58% | none | no | 7-year CAGR 40.75% not above 53.23% |
| be_15 | baseline | 1001 | 397,816.65 | 49.78% | 21.75% | 21.97% | none | no | 7-year CAGR 49.78% not above 53.23% |
| trail_r_10 | baseline | 1202 | 45,271.53 | 15.91% | 19.55% | 20.52% | none | no | 7-year CAGR 15.91% not above 53.23% |
| pyramid_2 | baseline | 994 | 826,262.41 | 65.53% | 17.69% | 26.66% | none | no | closed drawdown 17.69% deeper than 16.91% |
| hold_100 | baseline | 1010 | 391,067.92 | 49.44% | 16.88% | 17.24% | none | no | 7-year CAGR 49.44% not above 53.23% |
| funding_0 | funding filter 0 bps | 1014 | 436,351.29 | 51.66% | 16.89% | 17.33% | none | no | 7-year CAGR 51.66% not above 53.23% |
| funding_1 | funding filter 1 bps | 935 | 323,736.49 | 45.72% | 16.00% | 16.97% | none | no | 7-year CAGR 45.72% not above 53.23% |
| funding_2 | funding filter 2 bps | 948 | 383,129.40 | 49.03% | 16.28% | 17.02% | none | no | 7-year CAGR 49.03% not above 53.23% |
| ensemble_2of4 | strategy channel_ensemble, channels [20, 40, 80, 160], min_votes 2 | 901 | 402,098.39 | 50.00% | 14.01% | 17.23% | none | no | 7-year CAGR 50.00% not above 53.23% |
| ensemble_3of4 | strategy channel_ensemble, channels [20, 40, 80, 160], min_votes 3 | 683 | 202,929.92 | 37.13% | 15.65% | 16.22% | 2025 | no | 7-year CAGR 37.13% not above 53.23% |
| ensemble_4of4 | strategy channel_ensemble, channels [20, 40, 80, 160], min_votes 4 | 395 | 181,594.86 | 35.22% | 11.00% | 12.70% | 2025 | no | 7-year CAGR 35.22% not above 53.23% |
| ensemble_2of3 | strategy channel_ensemble, channels [20, 40, 80], min_votes 2 | 901 | 402,098.39 | 50.00% | 14.01% | 17.23% | none | no | 7-year CAGR 50.00% not above 53.23% |
| ensemble_3of3 | strategy channel_ensemble, channels [20, 40, 80], min_votes 3 | 683 | 202,929.92 | 37.13% | 15.65% | 16.22% | 2025 | no | 7-year CAGR 37.13% not above 53.23% |
| ensemble_3of5 | strategy channel_ensemble, channels [10, 20, 40, 80, 160], min_votes 3 | 901 | 402,098.39 | 50.00% | 14.01% | 17.23% | none | no | 7-year CAGR 50.00% not above 53.23% |

## Stage C: funding crowding filter (baseline 28-coin trades)

| Variant | Rule | Dropped | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|---|
| crowd_long_90 | long pct >= 90.0 | 146 | 892 | 201,466.02 | 37.00% | 15.85% | 16.39% | none | no | 7-year CAGR 37.00% not above 53.23% |
| crowd_long_95 | long pct >= 95.0 | 107 | 924 | 359,371.86 | 47.76% | 16.25% | 17.00% | none | no | 7-year CAGR 47.76% not above 53.23% |
| crowd_long_99 | long pct >= 99.0 | 77 | 948 | 342,409.54 | 46.81% | 16.30% | 17.24% | none | no | 7-year CAGR 46.81% not above 53.23% |
| crowd_both_90 | both sides pct 90.0 | 207 | 854 | 203,166.50 | 37.15% | 14.23% | 14.79% | none | no | 7-year CAGR 37.15% not above 53.23% |
| crowd_both_95 | both sides pct 95.0 | 142 | 901 | 378,196.07 | 48.77% | 14.98% | 17.00% | none | no | 7-year CAGR 48.77% not above 53.23% |
| crowd_long_95_180d | long pct >= 95.0 | 105 | 924 | 296,885.28 | 44.06% | 16.25% | 17.09% | none | no | 7-year CAGR 44.06% not above 53.23% |
| crowd_abs_38 | long bps > 3.8 | 30 | 973 | 438,748.78 | 51.77% | 16.91% | 17.18% | none | no | 7-year CAGR 51.77% not above 53.23% |
| crowd_abs_50 | long bps > 5.0 | 28 | 974 | 439,721.28 | 51.82% | 16.91% | 17.18% | none | no | 7-year CAGR 51.82% not above 53.23% |

## Stage D: combinations

| Combo | Base | Filter | Dropped | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline_crowd_long_95 | baseline | crowd_long_95 | 107 | 924 | 359,371.86 | 47.76% | 16.25% | 17.00% | none | no | 7-year CAGR 47.76% not above 53.23% |
| baseline_crowd_both_95 | baseline | crowd_both_95 | 142 | 901 | 378,196.07 | 48.77% | 14.98% | 17.00% | none | no | 7-year CAGR 48.77% not above 53.23% |
| baseline_tilt | baseline | tilt | 0 | 998 | 397,180.41 | 49.75% | 15.73% | 17.82% | none | no | 7-year CAGR 49.75% not above 53.23% |
| trail_5_crowd_long_95 | trail_5 | crowd_long_95 | 98 | 869 | 323,401.24 | 45.70% | 13.78% | 19.74% | none | no | 7-year CAGR 45.70% not above 53.23% |
| trail_5_crowd_both_95 | trail_5 | crowd_both_95 | 130 | 851 | 341,283.23 | 46.74% | 11.99% | 19.74% | none | no | 7-year CAGR 46.74% not above 53.23% |
| stop_25_crowd_long_95 | stop_25 | crowd_long_95 | 111 | 904 | 459,577.94 | 52.73% | 17.80% | 18.95% | none | no | 7-year CAGR 52.73% not above 53.23% |
| adx_20_crowd_long_95 | adx_20 | crowd_long_95 | 116 | 992 | 426,994.99 | 51.22% | 18.34% | 19.00% | none | no | 7-year CAGR 51.22% not above 53.23% |
| vol_target_060_crowd_long_95 | baseline | crowd_long_95 | 107 | 923 | 517,102.84 | 55.19% | 19.91% | 20.20% | none | no | closed drawdown 19.91% deeper than 16.91% |
| universe_40_mom60_crowd_long_95 | universe_40 | crowd_long_95 | 107 | 854 | 379,314.03 | 48.83% | 17.83% | 18.23% | none | no | 7-year CAGR 48.83% not above 53.23% |
| ensemble_2of4_crowd_long_95 | ensemble_2of4 | crowd_long_95 | 111 | 816 | 315,598.59 | 45.23% | 13.91% | 16.24% | none | no | 7-year CAGR 45.23% not above 53.23% |
| ensemble_3of4_crowd_long_95 | ensemble_3of4 | crowd_long_95 | 91 | 611 | 158,280.66 | 32.92% | 14.45% | 15.20% | 2025 | no | 7-year CAGR 32.92% not above 53.23% |
| partial_15_crowd_long_95 | partial_15 | crowd_long_95 | 124 | 989 | 38,482.53 | 14.24% | 18.82% | 19.99% | none | no | 7-year CAGR 14.24% not above 53.23% |
| vol_15_crowd_long_95 | vol_15 | crowd_long_95 | 95 | 770 | 268,064.18 | 42.14% | 16.70% | 17.13% | 2025 | no | 7-year CAGR 42.14% not above 53.23% |
| compression_08_crowd_long_95 | compression_08 | crowd_long_95 | 16 | 155 | 2,306.56 | 1.27% | 11.57% | 15.10% | 2020, 2022, 2023, 2025 | no | 7-year CAGR 1.27% not above 53.23% |

## Chosen

- Decision: **False** — no variant passed the pre-registered bars; the strategy stays as in round 0.3.1
- Chosen: baseline (baseline)
- 7 years: 998 trades, profit factor 2.06, net 470,941.61, 7-year CAGR 53.23%, closed DD 16.91%, marked DD 17.24%, losing years: none
- Without the best trade: net 363,688.05, 7-year CAGR 47.99%, closed DD 16.91%, marked DD 17.24%, losing years: none
- 2024-2026 fresh start: 501 trades, net 66,788.90, closed DD 16.91%, marked DD 27.21%, losing years: none

## Real engine check

- 2026_only: replay 17,694.86/142 trades, engine 19,648.35/142 trades, net diff 11.04%, trades diff 0.00%, accepted: True
- 2024_2026: replay 63,274.82/444 trades, engine 63,442.14/441 trades, net diff 0.26%, trades diff 0.68%, accepted: True

## Monte Carlo (2,000 draws of one year)

- median return 50.93% (p5 2.74%, p95 201.05%), median max DD 7.59% (p95 13.97%), chance losing year 3.8%, chance ruin 0.0%

## Limits

- The 7-year window includes 2020-2023, which were used in earlier rounds to pick the base rules, so this is still in-sample research, not a live forward record.
- The core list is the four coins with a real funding file (data availability, not a performance pick). Only BTC, ETH, SOL and XRP charge real funding.
- Stage A and B screen on the 8 coins that ever pass the rule; a passing variant is re-run on all 28 base coins and on the 40-coin pool before it can ship.
- The funding crowding filter drops a trade when the funding rate at entry sits in the top tail of its trailing distribution (90, 95 or 99 percentile over 90 or 180 days) for longs, or the bottom tail for shorts; coins without a funding file keep every trade.
- The funding tilt scales the risk budget: longs keep full size while funding is at or below 1 bp per 8h and shrink to 30% at 3.8 bp; shorts take half size at zero or negative funding and grow to 1.2x at 3.8 bp.
- The channel ensemble votes across several Donchian lengths; the stop, the trailing stop and the trend filter are the same as channel_trend.
- The marked-to-market drawdown is the pain while trades are open; the closed drawdown is the pain after they close. Both are shown.
- The sealed holdout from 2026-12-01 is still untouched.

Nothing here is a promise. The losing years are shown on purpose.
