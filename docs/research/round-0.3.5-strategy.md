# Round 0.3.5 strategy research: funding carry, cross-sectional momentum, volatility targeting, breakout filters, mean reversion on 4h/1d, more coins and timeframes

Paper research only. No account, no key, no order. Tests 34 strategy variants (breakout filters, mean reversion on 4h and 1d, funding-rate carry filters, 1d and 2d timeframes), 8 coin rules on the 40-coin pool, 4 volatility target variants and 5 cross-sectional momentum book variants against the shipped 0.3.1 construction. The strategy, the profile and the 2027 coin list stay as they are unless a variant passes every bar below.

- Pre-registration: `docs/research/round-0.3.5-preregistration.md` (sha256 `aab3f0e54981421239b72cf54d6672b65bb1e78aa3a8c8f00480eee78f327b49`)
- Window: 2020-01-01 to 2026-12-01; the sealed holdout is not opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP.
- Hypotheses: 34 strategy variants, 8 coin rules, 4 volatility target variants, 5 cross-sectional momentum book variants.

## Baseline: the 0.3.1 chosen construction on 7 years

| Trades | Win rate | Profit factor | Net | Return | 7-year CAGR | Max DD (closed, peak) | Max DD (marked, peak) | Losing years |
|---|---|---|---|---|---|---|---|---|
| 998 | 30.1% | 2.06 | 470,941.61 | 1883.8% | 53.23% | 16.91% | 17.24% | none |

Per year: 2020 23,223.34, 2021 9,706.47, 2022 3,107.28, 2023 74,039.60, 2024 120,302.91, 2025 35,019.30, 2026 205,542.72

## Stage A and B: strategy variants (single-symbol backtests, 8 active coins)

Baseline on the 8 active coins only: 994 trades, net 443,839.32, 7-year CAGR 52.01%, closed DD 16.91%, marked DD 17.24%.

| Variant | Change | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|
| adx_20 | adx_min 20.0 | 1072 | 560,795.72 | 56.92% | 18.55% | 18.86% | none | no | closed drawdown 18.55% deeper than 16.91% |
| adx_30 | adx_min 30.0 | 909 | 371,859.34 | 48.43% | 20.72% | 20.97% | none | no | 7-year CAGR 48.43% not above 53.23% |
| filter_150 | filter 150 | 1050 | 504,338.99 | 54.67% | 19.61% | 19.83% | none | no | closed drawdown 19.61% deeper than 16.91% |
| filter_250 | filter 250 | 928 | 390,146.08 | 49.39% | 15.25% | 16.64% | none | no | 7-year CAGR 49.39% not above 53.23% |
| channel_25 | channel 25 | 1078 | 467,902.71 | 53.10% | 19.59% | 20.88% | none | no | 7-year CAGR 53.10% not above 53.23% |
| channel_40 | channel 40 | 901 | 402,098.39 | 50.00% | 14.01% | 17.23% | none | no | 7-year CAGR 50.00% not above 53.23% |
| long_only | long_only True | 429 | 279,816.52 | 42.94% | 21.02% | 21.35% | 2022 | no | 7-year CAGR 42.94% not above 53.23% |
| trail_3 | trail_atr_k 3.0 | 1113 | 121,794.68 | 28.77% | 20.45% | 21.30% | none | no | 7-year CAGR 28.77% not above 53.23% |
| trail_5 | trail_atr_k 5.0 | 930 | 659,227.32 | 60.44% | 16.43% | 19.83% | 2022 | no | marked drawdown 19.83% deeper than 17.24% |
| rr_4 | rr 4.0 | 994 | 452,150.13 | 52.39% | 16.98% | 17.24% | none | no | 7-year CAGR 52.39% not above 53.23% |
| rr_8 | rr 8.0 | 994 | 452,150.13 | 52.39% | 16.98% | 17.24% | none | no | 7-year CAGR 52.39% not above 53.23% |
| stop_25 | stop_atr 2.5 | 991 | 583,603.28 | 57.78% | 17.44% | 19.19% | none | no | closed drawdown 17.44% deeper than 16.91% |
| stop_35 | stop_atr 3.5 | 993 | 311,491.69 | 44.97% | 19.24% | 19.45% | none | no | 7-year CAGR 44.97% not above 53.23% |
| min_breakout_025 | min_breakout_atr 0.25 | 871 | 357,421.89 | 47.65% | 17.07% | 17.43% | 2025 | no | 7-year CAGR 47.65% not above 53.23% |
| min_breakout_10 | min_breakout_atr 1.0 | 385 | 137,908.71 | 30.70% | 11.08% | 11.74% | 2022 | no | 7-year CAGR 30.70% not above 53.23% |
| atr_min_05 | atr_pct_min 0.5 | 993 | 271,080.47 | 42.35% | 16.93% | 17.27% | none | no | 7-year CAGR 42.35% not above 53.23% |
| atr_max_20 | atr_pct_max 2.0 | 469 | 190,958.03 | 36.07% | 17.04% | 17.72% | 2022 | no | 7-year CAGR 36.07% not above 53.23% |
| atr_max_30 | atr_pct_max 3.0 | 765 | 307,093.22 | 44.70% | 16.13% | 16.51% | none | no | 7-year CAGR 44.70% not above 53.23% |
| fade_1d_20_2 | strategy fade, 1d bars, period 20, sigma 2.0, atr_period 14, stop_atr 1.0, require_close_inside True | 550 | -4,215.14 | -2.60% | 17.33% | 19.77% | 2020, 2022, 2024, 2026 | no | 7-year CAGR -2.60% not above 53.23% |
| fade_1d_50_25 | strategy fade, 1d bars, period 50, sigma 2.5, atr_period 14, stop_atr 1.5, require_close_inside True | 278 | -4,395.36 | -2.72% | 19.70% | 21.90% | 2020, 2021, 2023, 2026 | no | 7-year CAGR -2.72% not above 53.23% |
| fade_4h_30_2 | strategy fade, period 30, sigma 2.0, atr_period 14, stop_atr 1.0, require_close_inside True | 619 | -2,860.15 | -1.72% | 18.20% | 18.41% | 2020, 2022 | no | 7-year CAGR -1.72% not above 53.23% |
| zscore_4h_20_2 | strategy zscore_fade, N 20, z 2.0, atr_period 14, stop_atr 1.0, rr 2.0 | 931 | 10,385.51 | 5.09% | 20.36% | 20.89% | none | no | 7-year CAGR 5.09% not above 53.23% |
| zscore_4h_50_25 | strategy zscore_fade, N 50, z 2.5, atr_period 14, stop_atr 1.5, rr 2.0 | 177 | -6,263.38 | -4.04% | 25.41% | 26.37% | 2020 | no | 7-year CAGR -4.04% not above 53.23% |
| zscore_1d_20_2 | strategy zscore_fade, 1d bars, N 20, z 2.0, atr_period 14, stop_atr 1.5, rr 2.0 | 467 | 5,016.86 | 2.65% | 18.19% | 19.22% | 2020, 2021, 2022, 2026 | no | 7-year CAGR 2.65% not above 53.23% |
| zscore_1d_50_25 | strategy zscore_fade, 1d bars, N 50, z 2.5, atr_period 14, stop_atr 2.0, rr 2.0 | 238 | -5,164.02 | -3.25% | 25.05% | 25.41% | 2020, 2021, 2023, 2024, 2026 | no | 7-year CAGR -3.25% not above 53.23% |
| funding_5 | funding filter 5 bps | 986 | 425,999.66 | 51.17% | 16.97% | 17.44% | none | no | 7-year CAGR 51.17% not above 53.23% |
| funding_10 | funding filter 10 bps | 1001 | 428,748.42 | 51.30% | 16.85% | 17.25% | none | no | 7-year CAGR 51.30% not above 53.23% |
| funding_20 | funding filter 20 bps | 1013 | 431,291.16 | 51.42% | 16.83% | 17.25% | none | no | 7-year CAGR 51.42% not above 53.23% |
| funding_30 | funding filter 30 bps | 1014 | 436,351.29 | 51.66% | 16.89% | 17.33% | none | no | 7-year CAGR 51.66% not above 53.23% |
| tf_1d_filter_days_100 | 1d bars, filter_days 100 | 114 | 14,243.20 | 6.65% | 8.12% | 21.98% | 2021, 2022, 2023, 2025 | no | 7-year CAGR 6.65% not above 53.23% |
| tf_1d_filter_days_200 | 1d bars, filter_days 200 | 59 | 8,932.85 | 4.46% | 6.91% | 17.11% | 2023, 2025 | no | 7-year CAGR 4.46% not above 53.23% |
| tf_1d_channel_20 | 1d bars, channel 20 | 130 | 46,069.73 | 16.10% | 6.99% | 14.34% | 2023, 2025 | no | 7-year CAGR 16.10% not above 53.23% |
| tf_1d_channel_50 | 1d bars, channel 50 | 90 | 24,119.44 | 10.13% | 5.01% | 13.08% | 2023, 2025, 2026 | no | 7-year CAGR 10.13% not above 53.23% |
| tf_2d_filter_days_100 | 2d bars, filter_days 100 | 41 | -418.62 | -0.24% | 6.70% | 14.42% | 2023, 2025, 2026 | no | 7-year CAGR -0.24% not above 53.23% |

## Stage C: more coins (40-coin pool, baseline single-symbol trades)

| Rule | Coins | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|
| universe_40_mom30 | 40 | 924 | 450,689.19 | 52.32% | 15.91% | 17.24% | none | no | 7-year CAGR 52.32% not above 53.23% |
| universe_40_mom60 | 40 | 938 | 495,138.48 | 54.28% | 18.99% | 19.23% | none | no | closed drawdown 18.99% deeper than 16.91% |
| universe_40_top10_mom90 | 40 | 1018 | 414,727.06 | 50.62% | 15.16% | 17.24% | none | no | 7-year CAGR 50.62% not above 53.23% |
| universe_40_min_pf_18 | 40 | 959 | 438,825.61 | 51.78% | 16.91% | 17.24% | none | no | 7-year CAGR 51.78% not above 53.23% |
| universe_40_min_pf_20 | 40 | 928 | 484,078.79 | 53.81% | 16.91% | 17.24% | none | no | 2024-2026 fresh net 63274.82 not above 66788.90 |
| universe_40_min_trades_100 | 40 | 935 | 490,168.30 | 54.07% | 16.91% | 17.24% | none | no | 2024-2026 fresh marked drawdown 31.23% deeper than 27.21% |
| universe_40_core4_top4 | 40 | 551 | 145,372.99 | 31.54% | 15.56% | 16.19% | none | no | 7-year CAGR 31.54% not above 53.23% |
| universe_40_beat_btc_180 | 40 | 938 | 490,695.32 | 54.09% | 18.99% | 19.23% | none | no | closed drawdown 18.99% deeper than 16.91% |

## Stage D: volatility targeting (replay of the baseline trades)

| Variant | Vol target | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|
| vol_target_030 | 0.30 | 998 | 163,450.67 | 33.45% | 10.79% | 20.73% | none | no | 7-year CAGR 33.45% not above 53.23% |
| vol_target_040 | 0.40 | 998 | 307,798.75 | 44.75% | 14.22% | 18.15% | none | no | 7-year CAGR 44.75% not above 53.23% |
| vol_target_060 | 0.60 | 997 | 658,853.30 | 60.43% | 20.85% | 21.03% | none | no | closed drawdown 20.85% deeper than 16.91% |
| vol_target_080 | 0.80 | 984 | 848,217.03 | 66.13% | 25.47% | 25.47% | none | no | closed drawdown 25.47% deeper than 16.91% |

## Stage E: cross-sectional momentum book (40 coins, weekly rebalance, 4h bars)

| Variant | Rank days | Top | Long only | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|---|---|
| xsmom_30_top5 | 30 | 5 | no | 3560 | 30,386.27 | 12.03% | 52.27% | 53.55% | 2022, 2024, 2025, 2026 | no | 7-year CAGR 12.03% not above 53.23% |
| xsmom_90_top5 | 90 | 5 | no | 3480 | -16,417.93 | -14.16% | 73.44% | 73.97% | 2021, 2022, 2024, 2025, 2026 | no | 7-year CAGR -14.16% not above 53.23% |
| xsmom_180_top5 | 180 | 5 | no | 3350 | -19,335.16 | -19.11% | 78.28% | 79.69% | 2020, 2023, 2024, 2025, 2026 | no | 7-year CAGR -19.11% not above 53.23% |
| xsmom_90_top10 | 90 | 10 | no | 6612 | -12,869.58 | -9.82% | 72.04% | 72.75% | 2022, 2024, 2025, 2026 | no | 7-year CAGR -9.82% not above 53.23% |
| xsmom_90_top5_long | 90 | 5 | yes | 1740 | 184,184.69 | 35.46% | 86.36% | 88.23% | 2022, 2025, 2026 | no | 7-year CAGR 35.46% not above 53.23% |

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
- The single-symbol runs charge real funding for BTC, ETH, SOL and XRP and use the same funding filter as the baseline (BTC and ETH 3 bps, SOL and XRP off), except the funding variants that set the filter to 5, 10, 20 or 30 bps for all four.
- The 1d and 2d bars are resampled from the 4h files; the first bars are warmup, so the slower bars start trading later.
- The cross-sectional momentum book is a different book: equal notional per coin, 5 bps taker per side plus one tick slippage per side (capped at 0.1% of the price for coins without a contract spec), weekly rebalance, no stop and no trend filter. It is compared with the same bars and reported honestly.
- The marked-to-market drawdown is the pain while trades are open; the closed drawdown is the pain after they close. Both are shown.
- The sealed holdout from 2026-12-01 is still untouched.

Nothing here is a promise. The losing years are shown on purpose.
