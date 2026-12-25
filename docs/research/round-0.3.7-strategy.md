# Round 0.3.7 strategy research: market drawdown-state de-risk overlay and near-miss refinements

Paper research only. No account, no key, no order. Tests 16 near-miss refinements on the 8 active coins, 12 market drawdown-state de-risk overlays on the baseline 28-coin trades and 24 pre-registered overlay combinations against the shipped 0.3.1 construction. The strategy, the profile and the 2027 coin list stay as they are unless a variant passes every bar below.

- Pre-registration: `docs/research/round-0.3.7-preregistration.md` (sha256 `48d90b587092de1e7d12f7793ac8c411b44f3b8526580ade67d18d2b601aa027`)
- Window: 2020-01-01 to 2026-12-01; the sealed holdout is not opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP.
- Hypotheses: 16 near-miss refinements, 12 market de-risk overlays, 24 combinations.

## Baseline: the 0.3.1 chosen construction on 7 years

| Trades | Win rate | Profit factor | Net | Return | 7-year CAGR | Max DD (closed, peak) | Max DD (marked, peak) | Losing years |
|---|---|---|---|---|---|---|---|---|
| 998 | 30.1% | 2.06 | 470,941.61 | 1883.8% | 53.23% | 16.91% | 17.24% | none |

Per year: 2020 23,223.34, 2021 9,706.47, 2022 3,107.28, 2023 74,039.60, 2024 120,302.91, 2025 35,019.30, 2026 205,542.72

## Stage A: near-miss refinements (single-symbol backtests, 8 active coins)

Baseline on the 8 active coins only: 994 trades, net 443,839.32, 7-year CAGR 52.01%, closed DD 16.91%, marked DD 17.24%.

| Variant | Change | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|
| stop_275 | stop_atr 2.75 | 993 | 493,782.56 | 54.22% | 17.12% | 18.22% | none | no | closed drawdown 17.12% deeper than 16.91% |
| trail_45 | trail_atr_k 4.5 | 976 | 674,590.59 | 60.95% | 20.96% | 21.01% | 2022 | no | closed drawdown 20.96% deeper than 16.91% |
| adx_22 | adx_min 22.0 | 1045 | 520,254.55 | 55.32% | 17.29% | 17.82% | none | no | closed drawdown 17.29% deeper than 16.91% |
| channel_28 | channel 28 | 1024 | 475,664.12 | 53.44% | 16.29% | 17.45% | none | no | marked drawdown 17.45% deeper than 17.24% |
| channel_32 | channel 32 | 973 | 420,333.61 | 50.90% | 16.78% | 17.58% | none | no | 7-year CAGR 50.90% not above 53.23% |
| filter_180 | filter 180 | 1029 | 440,768.39 | 51.87% | 17.80% | 18.05% | none | no | 7-year CAGR 51.87% not above 53.23% |
| filter_220 | filter 220 | 962 | 545,367.89 | 56.33% | 18.00% | 18.21% | none | no | closed drawdown 18.00% deeper than 16.91% |
| pyramid_025 | max_pyramid_adds 1, pyramid_add_fraction 0.25 | 1006 | 326,917.72 | 45.91% | 16.74% | 16.83% | none | no | 7-year CAGR 45.91% not above 53.23% |
| pyramid_035 | max_pyramid_adds 1, pyramid_add_fraction 0.35 | 1005 | 373,901.63 | 48.54% | 16.69% | 16.84% | none | no | 7-year CAGR 48.54% not above 53.23% |
| pyramid_at_15 | pyramid_at_r 1.5 | 1005 | 383,691.84 | 49.06% | 16.69% | 17.25% | none | no | 7-year CAGR 49.06% not above 53.23% |
| pyramid_at_20 | pyramid_at_r 2.0 | 1005 | 388,770.25 | 49.32% | 17.07% | 17.33% | none | no | 7-year CAGR 49.32% not above 53.23% |
| pyramid_2x025 | max_pyramid_adds 2, pyramid_add_fraction 0.25 | 995 | 404,668.02 | 50.13% | 16.90% | 18.62% | none | no | 7-year CAGR 50.13% not above 53.23% |
| reentry_1_stop_25 | stop_atr 2.5, reentry_after_stop 1, reentry_window_bars 3 | 1054 | 582,081.65 | 57.73% | 19.41% | 19.72% | none | no | closed drawdown 19.41% deeper than 16.91% |
| stop_25_trail_45 | stop_atr 2.5, trail_atr_k 4.5 | 969 | 1,027,758.15 | 70.63% | 19.15% | 20.30% | none | no | closed drawdown 19.15% deeper than 16.91% |
| stop_25_trail_5 | stop_atr 2.5, trail_atr_k 5.0 | 951 | 870,578.43 | 66.73% | 20.52% | 21.72% | 2022 | no | closed drawdown 20.52% deeper than 16.91% |
| stop_25_adx_22 | stop_atr 2.5, adx_min 22.0 | 1029 | 690,731.25 | 61.48% | 19.63% | 20.08% | none | no | closed drawdown 19.63% deeper than 16.91% |

## Stage B: market drawdown-state de-risk overlay (baseline 28-coin trades)

| Variant | Rule | Reduced entries | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|---|
| derisk_btc_15_05 | btc index, 15% off peak, x0.5, 365d peak | 515 | 998 | 281,554.89 | 43.06% | 13.09% | 17.01% | none | no | 7-year CAGR 43.06% not above 53.23% |
| derisk_btc_10_05 | btc index, 10% off peak, x0.5, 365d peak | 643 | 998 | 217,657.85 | 38.36% | 13.09% | 23.81% | none | no | 7-year CAGR 38.36% not above 53.23% |
| derisk_btc_20_05 | btc index, 20% off peak, x0.5, 365d peak | 441 | 998 | 281,247.13 | 43.04% | 13.09% | 17.24% | none | no | 7-year CAGR 43.04% not above 53.23% |
| derisk_btc_25_05 | btc index, 25% off peak, x0.5, 365d peak | 406 | 998 | 288,851.15 | 43.54% | 13.09% | 17.25% | none | no | 7-year CAGR 43.54% not above 53.23% |
| derisk_btc_15_025 | btc index, 15% off peak, x0.25, 365d peak | 515 | 998 | 203,461.23 | 37.17% | 13.09% | 16.90% | none | no | 7-year CAGR 37.17% not above 53.23% |
| derisk_btc_15_00 | btc index, 15% off peak, x0, 365d peak | 515 | 998 | 137,122.00 | 30.61% | 13.09% | 28.04% | none | no | 7-year CAGR 30.61% not above 53.23% |
| derisk_btc_20_025 | btc index, 20% off peak, x0.25, 365d peak | 441 | 998 | 203,255.45 | 37.15% | 13.09% | 17.24% | none | no | 7-year CAGR 37.15% not above 53.23% |
| derisk_basket_15_05 | basket index, 15% off peak, x0.5, 365d peak | 813 | 998 | 129,985.67 | 29.78% | 8.69% | 25.39% | none | no | 7-year CAGR 29.78% not above 53.23% |
| derisk_basket_20_05 | basket index, 20% off peak, x0.5, 365d peak | 767 | 998 | 165,453.82 | 33.65% | 8.69% | 25.91% | none | no | 7-year CAGR 33.65% not above 53.23% |
| derisk_core_15_05 | core index, 15% off peak, x0.5, 365d peak | 663 | 998 | 169,799.08 | 34.08% | 9.58% | 25.39% | none | no | 7-year CAGR 34.08% not above 53.23% |
| derisk_btc_15_05_180d | btc index, 15% off peak, x0.5, 180d peak | 421 | 998 | 287,962.17 | 43.48% | 13.38% | 17.01% | none | no | 7-year CAGR 43.48% not above 53.23% |
| derisk_btc_15_05_ath | btc index, 15% off peak, x0.5, all history | 627 | 998 | 207,119.46 | 37.48% | 13.09% | 17.01% | none | no | 7-year CAGR 37.48% not above 53.23% |

## Stage C: overlay combinations

| Combo | Base | Overlay | Reduced entries | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|---|---|
| stop_25_derisk_btc_15_05 | stop_25 | btc index, 15% off peak, x0.5, 365d peak | 520 | 991 | 330,817.03 | 46.14% | 13.05% | 19.16% | none | no | 7-year CAGR 46.14% not above 53.23% |
| stop_25_derisk_btc_20_05 | stop_25 | btc index, 20% off peak, x0.5, 365d peak | 450 | 991 | 330,853.80 | 46.14% | 12.97% | 19.39% | none | no | 7-year CAGR 46.14% not above 53.23% |
| stop_25_derisk_btc_15_025 | stop_25 | btc index, 15% off peak, x0.25, 365d peak | 520 | 991 | 228,919.57 | 39.26% | 12.97% | 19.56% | none | no | 7-year CAGR 39.26% not above 53.23% |
| stop_25_derisk_basket_15_05 | stop_25 | basket index, 15% off peak, x0.5, 365d peak | 807 | 991 | 143,300.03 | 31.31% | 8.94% | 27.17% | none | no | 7-year CAGR 31.31% not above 53.23% |
| trail_5_derisk_btc_15_05 | trail_5 | btc index, 15% off peak, x0.5, 365d peak | 493 | 930 | 446,463.42 | 52.13% | 12.77% | 19.52% | 2022 | no | 7-year CAGR 52.13% not above 53.23% |
| trail_5_derisk_btc_20_05 | trail_5 | btc index, 20% off peak, x0.5, 365d peak | 418 | 930 | 424,110.85 | 51.08% | 12.77% | 19.74% | 2022 | no | 7-year CAGR 51.08% not above 53.23% |
| trail_5_derisk_btc_15_025 | trail_5 | btc index, 15% off peak, x0.25, 365d peak | 493 | 930 | 346,434.99 | 47.03% | 12.77% | 19.37% | 2022 | no | 7-year CAGR 47.03% not above 53.23% |
| trail_5_derisk_basket_15_05 | trail_5 | basket index, 15% off peak, x0.5, 365d peak | 761 | 930 | 164,871.52 | 33.59% | 8.55% | 28.00% | 2022 | no | 7-year CAGR 33.59% not above 53.23% |
| adx_20_derisk_btc_15_05 | adx_20 | btc index, 15% off peak, x0.5, 365d peak | 556 | 1072 | 303,802.47 | 44.50% | 13.55% | 16.77% | none | no | 7-year CAGR 44.50% not above 53.23% |
| adx_20_derisk_btc_20_05 | adx_20 | btc index, 20% off peak, x0.5, 365d peak | 475 | 1072 | 308,910.52 | 44.81% | 13.55% | 16.99% | none | no | 7-year CAGR 44.81% not above 53.23% |
| adx_20_derisk_btc_15_025 | adx_20 | btc index, 15% off peak, x0.25, 365d peak | 556 | 1072 | 205,232.97 | 37.32% | 13.55% | 17.51% | none | no | 7-year CAGR 37.32% not above 53.23% |
| filter_150_derisk_btc_15_05 | filter_150 | btc index, 15% off peak, x0.5, 365d peak | 552 | 1050 | 313,362.73 | 45.09% | 12.89% | 13.58% | none | no | 7-year CAGR 45.09% not above 53.23% |
| filter_150_derisk_btc_20_05 | filter_150 | btc index, 20% off peak, x0.5, 365d peak | 473 | 1050 | 305,595.58 | 44.61% | 12.89% | 13.82% | none | no | 7-year CAGR 44.61% not above 53.23% |
| vol_target_060_derisk_btc_15_05 | vol_target_060 | btc index, 15% off peak, x0.5, 365d peak | 515 | 998 | 419,289.48 | 50.85% | 16.11% | 16.38% | none | no | 7-year CAGR 50.85% not above 53.23% |
| vol_target_060_derisk_btc_20_05 | vol_target_060 | btc index, 20% off peak, x0.5, 365d peak | 441 | 997 | 414,656.31 | 50.62% | 16.11% | 16.39% | none | no | 7-year CAGR 50.62% not above 53.23% |
| vol_target_060_derisk_btc_15_025 | vol_target_060 | btc index, 15% off peak, x0.25, 365d peak | 515 | 998 | 300,570.45 | 44.29% | 16.11% | 16.44% | none | no | 7-year CAGR 44.29% not above 53.23% |
| vol_target_060_derisk_basket_15_05 | vol_target_060 | basket index, 15% off peak, x0.5, 365d peak | 813 | 998 | 178,034.94 | 34.88% | 10.80% | 23.05% | none | no | 7-year CAGR 34.88% not above 53.23% |
| pyramid_2_derisk_btc_15_05 | pyramid_2 | btc index, 15% off peak, x0.5, 365d peak | 513 | 994 | 462,208.96 | 52.85% | 14.85% | 26.07% | none | no | 7-year CAGR 52.85% not above 53.23% |
| pyramid_2_derisk_btc_20_05 | pyramid_2 | btc index, 20% off peak, x0.5, 365d peak | 441 | 994 | 457,052.11 | 52.61% | 14.97% | 26.29% | none | no | 7-year CAGR 52.61% not above 53.23% |
| pyramid_2_derisk_btc_15_025 | pyramid_2 | btc index, 15% off peak, x0.25, 365d peak | 513 | 994 | 315,129.03 | 45.20% | 15.06% | 25.78% | none | no | 7-year CAGR 45.20% not above 53.23% |
| pyramid_2_derisk_basket_15_05 | pyramid_2 | basket index, 15% off peak, x0.5, 365d peak | 809 | 994 | 205,259.80 | 37.33% | 10.42% | 32.78% | none | no | 7-year CAGR 37.33% not above 53.23% |
| reentry_1_derisk_btc_15_05 | reentry_1 | btc index, 15% off peak, x0.5, 365d peak | 556 | 1082 | 271,831.35 | 42.40% | 14.22% | 17.45% | none | no | 7-year CAGR 42.40% not above 53.23% |
| reentry_1_derisk_btc_20_05 | reentry_1 | btc index, 20% off peak, x0.5, 365d peak | 473 | 1082 | 273,749.62 | 42.53% | 14.22% | 17.68% | none | no | 7-year CAGR 42.53% not above 53.23% |
| reentry_1_derisk_btc_15_025 | reentry_1 | btc index, 15% off peak, x0.25, 365d peak | 556 | 1082 | 195,657.26 | 36.49% | 14.22% | 17.34% | none | no | 7-year CAGR 36.49% not above 53.23% |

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
- Stage A screens on the 8 coins that ever pass the rule; a passing variant is re-run on all 28 base coins and on the 40-coin pool before it can ship.
- The overlay scales new entries only: while the market index is more than X% below its trailing peak, a new trade takes factor x size; open trades keep their size. The paper scales the whole book's gross exposure continuously, so this test is a lighter version of the same rule.
- The market index is BTC alone or an equal-weight basket of the 8 active coins (or of the 4 core coins); the paper uses the equal-weight average of seven crypto majors.
- The marked-to-market drawdown is the pain while trades are open; the closed drawdown is the pain after they close. Both are shown.
- The sealed holdout from 2026-12-01 is still untouched.

Nothing here is a promise. The losing years are shown on purpose.
