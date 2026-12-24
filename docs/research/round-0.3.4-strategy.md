# Round 0.3.4 strategy research: strategy families, more coins and timeframe combos

Paper research only. No account, no key, no order. Tests 6 strategy families, 4 timeframe combos and 7 coin rules on the 40-coin pool against the shipped 0.3.1 construction. The strategy, the profile and the 2027 coin list stay as they are unless a variant passes every bar below.

- Pre-registration: `docs/research/round-0.3.4-preregistration.md` (sha256 `cefc83e1f3e1bbe97ed4dc8f8bd556e37525f7bec7033623173b9887c534469a`)
- Window: 2020-01-01 to 2026-12-01; the sealed holdout is not opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP.
- Hypotheses: 7 coin rules, 28 strategy variants (strategy families and timeframe combos).

## Baseline: the 0.3.1 chosen construction on 7 years

| Trades | Win rate | Profit factor | Net | Return | 7-year CAGR | Max DD (closed, peak) | Max DD (marked, peak) | Losing years |
|---|---|---|---|---|---|---|---|---|
| 998 | 30.1% | 2.06 | 470,941.61 | 1883.8% | 53.23% | 16.91% | 17.24% | none |

Per year: 2020 23,223.34, 2021 9,706.47, 2022 3,107.28, 2023 74,039.60, 2024 120,302.91, 2025 35,019.30, 2026 205,542.72

## Stage A and B: strategy families and timeframe combos (single-symbol backtests, 8 active coins)

Baseline on the 8 active coins only: 994 trades, net 443,839.32, 7-year CAGR 52.01%, closed DD 16.91%, marked DD 17.24%.

| Variant | Change | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|
| trend_9_21 | strategy trend, fast 9, slow 21, trend 200, atr_period 14, stop_atr 1.5, rr 1.5 | 593 | -416.53 | -0.24% | 26.01% | 26.91% | 2022, 2023 | no | 7-year CAGR -0.24% not above 53.23% |
| trend_20_50 | strategy trend, fast 20, slow 50, trend 200, atr_period 14, stop_atr 2.0, rr 3.0 | 642 | 25,341.19 | 10.52% | 21.09% | 23.12% | none | no | 7-year CAGR 10.52% not above 53.23% |
| trend_50_100 | strategy trend, fast 50, slow 100, trend 200, atr_period 14, stop_atr 2.5, rr 4.0 | 322 | 2,160.60 | 1.19% | 24.26% | 26.36% | 2022, 2025 | no | 7-year CAGR 1.19% not above 53.23% |
| fade_20_2 | strategy fade, period 20, sigma 2.0, atr_period 14, stop_atr 1.0, require_close_inside True | 389 | -5,856.39 | -3.74% | 25.27% | 26.87% | 2020 | no | 7-year CAGR -3.74% not above 53.23% |
| fade_50_25 | strategy fade, period 50, sigma 2.5, atr_period 14, stop_atr 1.5, require_close_inside True | 412 | -4,973.70 | -3.12% | 26.55% | 26.72% | 2020, 2021 | no | 7-year CAGR -3.12% not above 53.23% |
| fade_20_25 | strategy fade, period 20, sigma 2.5, atr_period 14, stop_atr 1.5, require_close_inside True | 237 | -6,274.17 | -4.04% | 25.10% | 25.32% | 2020 | no | 7-year CAGR -4.04% not above 53.23% |
| donchian_20 | strategy donchian, channel 20, atr_period 14, stop_atr 1.2, rr 2.0 | 2211 | 30,479.25 | 12.06% | 25.80% | 25.92% | 2021, 2026 | no | 7-year CAGR 12.06% not above 53.23% |
| donchian_55 | strategy donchian, channel 55, atr_period 14, stop_atr 2.0, rr 4.0 | 435 | 30,524.26 | 12.07% | 26.63% | 26.57% | none | no | 7-year CAGR 12.07% not above 53.23% |
| donchian_30 | strategy donchian, channel 30, atr_period 14, stop_atr 3.0, rr 6.0 | 599 | 99,131.79 | 25.72% | 21.00% | 22.66% | none | no | 7-year CAGR 25.72% not above 53.23% |
| channel_50 | channel 50 | 850 | 224,308.77 | 38.89% | 13.41% | 17.41% | 2025 | no | 7-year CAGR 38.89% not above 53.23% |
| channel_30_filter_100 | filter 100 | 1139 | 287,244.14 | 43.43% | 19.23% | 19.58% | 2025 | no | 7-year CAGR 43.43% not above 53.23% |
| channel_30_filter_0 | filter 0 | 1208 | 220,126.49 | 38.56% | 20.45% | 22.16% | none | no | 7-year CAGR 38.56% not above 53.23% |
| channel_20_filter_100 | channel 20, filter 100 | 1343 | 174,467.70 | 34.54% | 25.87% | 27.25% | none | no | 7-year CAGR 34.54% not above 53.23% |
| momentum_30 | strategy momentum, lookback 30, threshold_pct 0.0, trend 200, atr_period 14, stop_atr 3.0, rr 6.0, target_mode trailing, trail_atr_k 4.0 | 2006 | 335,641.51 | 46.42% | 17.37% | 19.73% | none | no | 7-year CAGR 46.42% not above 53.23% |
| momentum_60 | strategy momentum, lookback 60, threshold_pct 0.0, trend 200, atr_period 14, stop_atr 3.0, rr 6.0, target_mode trailing, trail_atr_k 4.0 | 948 | 58,408.80 | 18.78% | 25.80% | 26.39% | 2023 | no | 7-year CAGR 18.78% not above 53.23% |
| momentum_30_10 | strategy momentum, lookback 30, threshold_pct 10.0, trend 200, atr_period 14, stop_atr 3.0, rr 6.0, target_mode trailing, trail_atr_k 4.0 | 1013 | 52,211.46 | 17.48% | 11.72% | 17.30% | 2024, 2025 | no | 7-year CAGR 17.48% not above 53.23% |
| volbreak_10 | strategy volbreak, move_atr 1.0, trend 200, atr_period 14, stop_atr 3.0, rr 6.0, target_mode trailing, trail_atr_k 4.0 | 1544 | 265,592.71 | 41.97% | 22.78% | 23.83% | none | no | 7-year CAGR 41.97% not above 53.23% |
| volbreak_15 | strategy volbreak, move_atr 1.5, trend 200, atr_period 14, stop_atr 3.0, rr 6.0, target_mode trailing, trail_atr_k 4.0 | 1021 | 476,822.36 | 53.49% | 21.09% | 22.82% | none | no | closed drawdown 21.09% deeper than 16.91% |
| volbreak_20 | strategy volbreak, move_atr 2.0, trend 200, atr_period 14, stop_atr 3.0, rr 6.0, target_mode trailing, trail_atr_k 4.0 | 496 | 253,232.91 | 41.09% | 11.13% | 12.45% | none | no | 7-year CAGR 41.09% not above 53.23% |
| atr_min_10 | atr_pct_min 1.0 | 968 | 144,944.92 | 31.50% | 16.72% | 21.60% | 2025 | no | 7-year CAGR 31.50% not above 53.23% |
| atr_max_25 | atr_pct_max 2.5 | 627 | 252,341.26 | 41.03% | 17.66% | 18.24% | none | no | 7-year CAGR 41.03% not above 53.23% |
| breakout_05 | min_breakout_atr 0.5 | 712 | 250,831.92 | 40.92% | 12.56% | 14.09% | 2025 | no | 7-year CAGR 40.92% not above 53.23% |
| funding_2 | funding filter 2 bps | 948 | 383,129.40 | 49.03% | 16.28% | 17.02% | none | no | 7-year CAGR 49.03% not above 53.23% |
| funding_15 | funding filter 15 bps | 1010 | 430,165.74 | 51.37% | 16.84% | 17.25% | none | no | 7-year CAGR 51.37% not above 53.23% |
| tf_4h_filter_days_50 | filter_days 50 | 915 | 365,363.12 | 48.08% | 15.71% | 16.15% | none | no | 7-year CAGR 48.08% not above 53.23% |
| tf_4h_filter_days_100 | filter_days 100 | 756 | 170,311.96 | 34.13% | 17.12% | 17.42% | none | no | 7-year CAGR 34.13% not above 53.23% |
| tf_8h_filter_days_200 | 8h bars, filter_days 200 | 278 | 55,282.26 | 18.14% | 13.67% | 17.80% | none | no | 7-year CAGR 18.14% not above 53.23% |
| tf_12h_filter_days_200 | 12h bars, filter_days 200 | 182 | 28,103.56 | 11.36% | 10.19% | 16.91% | 2021, 2025 | no | 7-year CAGR 11.36% not above 53.23% |

## Stage C: more coins (40-coin pool, baseline single-symbol trades)

| Rule | Coins | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|
| universe_40 | 40 | 1018 | 414,727.06 | 50.62% | 15.16% | 17.24% | none | no | 7-year CAGR 50.62% not above 53.23% |
| universe_40_core8 | 40 | 1235 | 411,347.53 | 50.46% | 19.89% | 19.99% | none | no | 7-year CAGR 50.46% not above 53.23% |
| universe_40_top8 | 40 | 1018 | 414,727.06 | 50.62% | 15.16% | 17.24% | none | no | 7-year CAGR 50.62% not above 53.23% |
| universe_40_mom90 | 40 | 938 | 495,138.48 | 54.28% | 18.99% | 19.23% | none | no | closed drawdown 18.99% deeper than 16.91% |
| universe_40_mom180 | 40 | 967 | 509,460.02 | 54.88% | 18.99% | 19.22% | none | no | closed drawdown 18.99% deeper than 16.91% |
| universe_40_top5_mom90 | 40 | 922 | 265,115.26 | 41.94% | 16.91% | 17.34% | none | no | 7-year CAGR 41.94% not above 53.23% |
| universe_40_beat_btc | 40 | 909 | 476,876.60 | 53.49% | 18.99% | 19.23% | none | no | closed drawdown 18.99% deeper than 16.91% |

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
- The single-symbol runs charge real funding for BTC, ETH, SOL and XRP and use the same funding filter as the baseline (BTC and ETH 3 bps, SOL and XRP off), except the funding variants that set the filter to 2 or 15 bps for all four.
- The 12 new coins have shorter OKX history; SEI and ENA only start in late 2025, so they can only trade in the last part of the window.
- The 8-hour and 12-hour bars are resampled from the 4h files; the first bars are warmup, so the slower bars start trading later.
- The marked-to-market drawdown is the pain while trades are open; the closed drawdown is the pain after they close. Both are shown.
- The sealed holdout from 2026-12-01 is still untouched.

Nothing here is a promise. The losing years are shown on purpose.
