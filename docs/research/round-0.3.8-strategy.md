# Round 0.3.8 strategy research: day-of-week entry filters, near-miss refinements and return ideas

Paper research only. No account, no key, no order. Tests 6 day-of-week entry filters on the baseline 28-coin trades, 7 near-miss refinements on the 8 active coins and 14 pre-registered combinations against the shipped 0.3.1 construction. The strategy, the profile and the 2027 coin list stay as they are unless a variant passes every bar below.

- Pre-registration: `docs/research/round-0.3.8-preregistration.md` (sha256 `e40b4d7abed40ec29c08bdd32bab2e47bf8a3826a62612db30d5152ca9adb3e3`)
- Window: 2020-01-01 to 2026-12-01; the sealed holdout is not opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP.
- Hypotheses: 6 day-of-week entry filters, 7 near-miss refinements, 14 combinations.

## Baseline: the 0.3.1 chosen construction on 7 years

| Trades | Win rate | Profit factor | Net | Return | 7-year CAGR | Max DD (closed, peak) | Max DD (marked, peak) | Losing years |
|---|---|---|---|---|---|---|---|---|
| 998 | 30.1% | 2.06 | 470,941.61 | 1883.8% | 53.23% | 16.91% | 17.24% | none |

Per year: 2020 23,223.34, 2021 9,706.47, 2022 3,107.28, 2023 74,039.60, 2024 120,302.91, 2025 35,019.30, 2026 205,542.72

## Stage A: day-of-week entry filters (baseline 28-coin trades)

| Filter | Rule | Removed | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|---|
| skip_sat_fill | no Sat fills | 667 | 928 | 301,431.67 | 44.35% | 18.57% | 18.17% | none | no | 7-year CAGR 44.35% not above 53.23% |
| skip_sun_fill | no Sun fills | 484 | 922 | 483,584.25 | 53.79% | 14.97% | 15.74% | none | yes | 7-year CAGR 53.79% with drawdowns 14.97% / 15.74% |
| skip_weekend_fill | no Sat, Sun fills | 1151 | 794 | 329,700.89 | 46.07% | 12.61% | 13.15% | none | no | 7-year CAGR 46.07% not above 53.23% |
| skip_sun_us_fill | no Sun fills, hours 16:00, 20:00 | 192 | 1004 | 369,865.29 | 48.33% | 19.70% | 19.82% | none | no | 7-year CAGR 48.33% not above 53.23% |
| skip_weekend_short_fill | no Sat, Sun fills, short only | 506 | 949 | 403,918.20 | 50.09% | 17.30% | 17.41% | none | no | 7-year CAGR 50.09% not above 53.23% |
| skip_weekend_long_fill | no Sat, Sun fills, long only | 645 | 903 | 352,956.62 | 47.40% | 15.65% | 15.89% | none | no | 7-year CAGR 47.40% not above 53.23% |

## Stage B: near-miss refinements (single-symbol backtests, 8 active coins)

Baseline on the 8 active coins only: 994 trades, net 443,839.32, 7-year CAGR 52.01%, closed DD 16.91%, marked DD 17.24%.

| Variant | Change | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|
| pyramid_075 | pyramid_add_fraction 0.75 | 993 | 672,329.56 | 60.88% | 17.15% | 19.92% | none | no | closed drawdown 17.15% deeper than 16.91% |
| pyramid_100 | pyramid_add_fraction 1.0 | 992 | 897,817.68 | 67.45% | 18.06% | 21.40% | none | no | closed drawdown 18.06% deeper than 16.91% |
| trail_425 | trail_atr_k 4.25 | 978 | 452,810.06 | 52.42% | 17.04% | 18.18% | none | no | 7-year CAGR 52.42% not above 53.23% |
| stop_25_trail_45_adx_22 | stop_atr 2.5, trail_atr_k 4.5, adx_min 22.0 | 1011 | 1,406,667.92 | 78.29% | 20.48% | 20.43% | none | no | closed drawdown 20.48% deeper than 16.91% |
| stop_25_trail_45_filter_220 | stop_atr 2.5, trail_atr_k 4.5, filter 220 | 942 | 1,149,616.33 | 73.32% | 18.90% | 19.79% | none | no | closed drawdown 18.90% deeper than 16.91% |
| stop_25_trail_45_channel_28 | stop_atr 2.5, trail_atr_k 4.5, channel 28 | 997 | 1,195,150.47 | 74.27% | 20.47% | 20.79% | none | no | closed drawdown 20.47% deeper than 16.91% |
| reentry_1_stop_25_skip_weekend | stop_atr 2.5, excluded_entry_weekdays [5, 6], reentry_after_stop 1, reentry_window_bars 3 | 942 | 460,016.46 | 52.75% | 18.72% | 19.01% | none | no | 7-year CAGR 52.75% not above 53.23% |

## Stage C: combinations

| Combo | Base | Day filter | Overlay | Regime | Scaled entries | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| stop_25_trail_45_skip_weekend | stop_25_trail_45 | no Sat, Sun fills | none | none | 0 | 752 | 981,867.57 | 69.55% | 16.18% | 16.12% | none | no | 2024-2026 fresh marked drawdown 36.47% deeper than 27.21% |
| stop_25_trail_5_skip_weekend | stop_25_trail_5 | no Sat, Sun fills | none | none | 0 | 735 | 854,195.14 | 66.29% | 15.44% | 17.69% | none | no | marked drawdown 17.69% deeper than 17.24% |
| stop_25_adx_22_skip_weekend | stop_25_adx_22 | no Sat, Sun fills | none | none | 0 | 840 | 528,697.25 | 55.66% | 19.44% | 19.83% | none | no | closed drawdown 19.44% deeper than 16.91% |
| trail_5_skip_weekend | trail_5 | no Sat, Sun fills | none | none | 0 | 698 | 588,516.29 | 57.96% | 14.04% | 15.90% | none | no | without the best trade the net is 280067.68 |
| stop_25_skip_weekend | stop_25 | no Sat, Sun fills | none | none | 0 | 771 | 513,824.84 | 55.06% | 15.48% | 16.14% | none | no | 2024-2026 fresh marked drawdown 34.18% deeper than 27.21% |
| adx_20_skip_weekend | adx_20 | no Sat, Sun fills | none | none | 0 | 865 | 430,538.39 | 51.39% | 14.95% | 15.68% | none | no | 7-year CAGR 51.39% not above 53.23% |
| filter_150_skip_weekend | filter_150 | no Sat, Sun fills | none | none | 0 | 824 | 423,699.77 | 51.06% | 16.14% | 16.28% | none | no | 7-year CAGR 51.06% not above 53.23% |
| vol_065_derisk_btc_15_05 | baseline | none | btc index, 15% off peak, x0.5, 365d peak | none | 515 | 998 | 484,605.75 | 53.83% | 17.35% | 17.58% | none | no | closed drawdown 17.35% deeper than 16.91% |
| vol_070_derisk_btc_15_05 | baseline | none | btc index, 15% off peak, x0.5, 365d peak | none | 515 | 995 | 537,695.83 | 56.02% | 18.44% | 18.66% | none | no | closed drawdown 18.44% deeper than 16.91% |
| vol_065_derisk_btc_20_05 | baseline | none | btc index, 20% off peak, x0.5, 365d peak | none | 441 | 996 | 480,370.11 | 53.65% | 17.35% | 17.59% | none | no | closed drawdown 17.35% deeper than 16.91% |
| vol_070_derisk_btc_20_05 | baseline | none | btc index, 20% off peak, x0.5, 365d peak | none | 441 | 994 | 531,658.28 | 55.78% | 18.44% | 18.66% | none | no | closed drawdown 18.44% deeper than 16.91% |
| skip_weekend_fill_derisk_btc_15_05 | baseline | no Sat, Sun fills | btc index, 15% off peak, x0.5, 365d peak | none | 423 | 794 | 195,746.59 | 36.50% | 11.78% | 13.43% | none | no | 7-year CAGR 36.50% not above 53.23% |
| regime_risk_125_075 | baseline | none | none | BTC 200d SMA: x1.25 above, x0.75 below | 372 | 998 | 595,381.42 | 58.21% | 16.80% | 17.24% | none | yes | 7-year CAGR 58.21% with drawdowns 16.80% / 17.24% |
| regime_risk_150_050 | baseline | none | none | BTC 200d SMA: x1.5 above, x0.5 below | 372 | 994 | 565,827.65 | 57.11% | 19.96% | 19.29% | none | no | closed drawdown 19.96% deeper than 16.91% |

## Chosen

- Decision: **True** — skip_sun_fill passed every bar with the highest 7-year CAGR
- Chosen: skip_sun_fill (day)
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
- Stage B screens on the 8 coins that ever pass the rule; a passing variant is re-run on all 28 base coins and on the 40-coin pool before it can ship.
- The day-of-week filter removes trades by the fill time (`opened_ts`); the engine checks the UTC weekday of the fill bar (`excluded_entry_weekdays`). The hour and side filters are research only: the engine has no hour or side entry filter.
- The market de-risk overlay scales new entries only; the regime risk scaling multiplies the risk budget above and below the BTC 200-day moving average. The engine does not implement either mechanism yet, so a passing overlay or regime variant is research only.
- The marked-to-market drawdown is the pain while trades are open; the closed drawdown is the pain after they close. Both are shown.
- The sealed holdout from 2026-12-01 is still untouched.

Nothing here is a promise. The losing years are shown on purpose.
