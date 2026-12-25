# Round 0.6.0 strategy research: market breadth, ETH/BTC, funding regime, Fear & Greed, on-chain and volatility percentile

Paper research only. No account, no key, no order. Tests 8 market breadth filters, 6 ETH/BTC regime filters, 6 aggregate funding regime filters, 6 Fear & Greed filters, 6 on-chain active address filters, 6 volatility percentile filters and 1 one-day timeframe variant against the shipped 0.3.9 construction. The strategy, the profile and the 2027 coin list stay as they are unless a variant passes every bar below.

- Pre-registration: `docs/research/round-0.6.0-preregistration.md` (sha256 `44ec7bc2528cf10313da544b8505d1ccd415342e4137442eda4490eb4e62b998`)
- Window: 2020-01-01 to 2026-12-01; the sealed holdout is not opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP.
- Hypotheses: 8 market breadth filters, 6 ETH/BTC regime filters, 6 aggregate funding regime filters, 6 Fear & Greed filters, 6 on-chain active address filters, 6 volatility percentile filters and 1 one-day timeframe variant.

## Baseline: the 0.3.9 shipped construction on 7 years

| Trades | Win rate | Profit factor | Net | Return | 7-year CAGR | Max DD (closed, peak) | Max DD (marked, peak) | Losing years |
|---|---|---|---|---|---|---|---|---|
| 922 | 30.1% | 2.23 | 483,584.25 | 1934.3% | 53.79% | 14.97% | 15.74% | none |

Per year: 2020 16,528.09, 2021 8,565.02, 2022 3,701.56, 2023 75,635.18, 2024 126,299.09, 2025 20,043.33, 2026 232,811.98

2024-2026 fresh start: 475 trades, net 73,235.50, closed DD 14.97%, marked DD 26.21%, losing years: none.

## Stage A: market breadth filters (baseline 28-coin trades)

| Variant | Rule | Removed | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|---|
| skip_longs_breadth_lt_20 | skip longs when breadth is below 20% | 147 | 934 | 434,500.31 | 51.57% | 16.30% | 16.48% | none | no | 7-year CAGR 51.57% not above 53.79% |
| skip_longs_breadth_lt_30 | skip longs when breadth is below 30% | 272 | 918 | 392,792.80 | 49.53% | 16.77% | 16.97% | none | no | 7-year CAGR 49.53% not above 53.79% |
| skip_longs_breadth_lt_50 | skip longs when breadth is below 50% | 489 | 882 | 371,519.09 | 48.41% | 16.13% | 16.34% | none | no | 7-year CAGR 48.41% not above 53.79% |
| skip_all_breadth_lt_30 | skip all entries when breadth is below 30% | 2002 | 529 | 303,672.62 | 44.49% | 20.52% | 20.78% | 2022 | no | 7-year CAGR 44.49% not above 53.79% |
| skip_all_breadth_lt_50 | skip all entries when breadth is below 50% | 2519 | 403 | 219,211.18 | 38.49% | 14.56% | 15.74% | none | no | 7-year CAGR 38.49% not above 53.79% |
| skip_longs_breadth_gt_90 | skip longs when breadth is above 90% | 1111 | 681 | 161,600.65 | 33.26% | 13.64% | 21.72% | 2020 | no | 7-year CAGR 33.26% not above 53.79% |
| skip_all_breadth_gt_90 | skip all entries when breadth is above 90% | 1204 | 690 | 157,692.66 | 32.86% | 13.64% | 21.72% | 2020 | no | 7-year CAGR 32.86% not above 53.79% |
| skip_shorts_breadth_gt_70 | skip shorts when breadth is above 70% | 264 | 922 | 507,997.99 | 54.82% | 16.64% | 16.79% | none | no | closed drawdown 16.64% deeper than 14.97% |

## Stage B: ETH/BTC regime filters (baseline 28-coin trades)

| Variant | Rule | Removed | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|---|
| skip_longs_ethbtc_below | skip longs when ETH/BTC is below its SMA(200) | 1195 | 666 | 198,510.06 | 36.74% | 14.02% | 16.79% | none | no | 7-year CAGR 36.74% not above 53.79% |
| skip_longs_ethbtc_above | skip longs when ETH/BTC is above its SMA(200) | 1280 | 625 | 40,652.65 | 14.79% | 13.38% | 23.91% | 2025 | no | 7-year CAGR 14.79% not above 53.79% |
| skip_shorts_ethbtc_below | skip shorts when ETH/BTC is below its SMA(200) | 1714 | 605 | 347,252.97 | 47.08% | 20.27% | 20.50% | 2022 | no | 7-year CAGR 47.08% not above 53.79% |
| skip_shorts_ethbtc_above | skip shorts when ETH/BTC is above its SMA(200) | 823 | 756 | 500,229.20 | 54.50% | 12.87% | 16.23% | none | no | marked drawdown 16.23% deeper than 15.74% |
| skip_all_ethbtc_below | skip all entries when ETH/BTC is below its SMA(200) | 2909 | 348 | 141,649.74 | 31.13% | 20.01% | 21.26% | none | no | 7-year CAGR 31.13% not above 53.79% |
| skip_all_ethbtc_above | skip all entries when ETH/BTC is above its SMA(200) | 2103 | 481 | 44,940.59 | 15.83% | 10.99% | 22.75% | none | no | 7-year CAGR 15.83% not above 53.79% |

## Stage C: aggregate funding regime filters (baseline 28-coin trades)

| Variant | Rule | Removed | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|---|
| skip_longs_funding_p90 | skip longs when aggregate funding is above its p90 (180d) | 586 | 835 | 291,602.54 | 43.72% | 18.91% | 19.29% | none | no | 7-year CAGR 43.72% not above 53.79% |
| skip_longs_funding_p95 | skip longs when aggregate funding is above its p95 (180d) | 366 | 876 | 297,273.42 | 44.08% | 18.66% | 19.02% | none | no | 7-year CAGR 44.08% not above 53.79% |
| skip_longs_funding_gt_3 | skip longs when aggregate funding is above 3 bps/8h | 2405 | 407 | 12,928.94 | 6.14% | 16.42% | 29.72% | 2020, 2024, 2025 | no | 7-year CAGR 6.14% not above 53.79% |
| skip_all_funding_p10 | skip all entries when aggregate funding is below its p10 (180d) | 561 | 832 | 363,929.84 | 48.00% | 15.50% | 15.81% | none | no | 7-year CAGR 48.00% not above 53.79% |
| skip_all_funding_p90 | skip all entries when aggregate funding is above its p90 (180d) | 671 | 835 | 317,676.02 | 45.35% | 18.91% | 19.29% | none | no | 7-year CAGR 45.35% not above 53.79% |
| skip_shorts_funding_p10 | skip shorts when aggregate funding is below its p10 (180d) | 398 | 856 | 396,118.66 | 49.70% | 16.82% | 17.06% | none | no | 7-year CAGR 49.70% not above 53.79% |

## Stage D: Fear & Greed filters (baseline 28-coin trades)

| Variant | Rule | Removed | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|---|
| skip_longs_fng_ge_75 | skip longs when Fear & Greed is at least 75 | 430 | 806 | 362,778.35 | 47.94% | 14.97% | 17.01% | none | no | 7-year CAGR 47.94% not above 53.79% |
| skip_longs_fng_ge_80 | skip longs when Fear & Greed is at least 80 | 217 | 881 | 332,026.29 | 46.21% | 14.97% | 17.55% | none | no | 7-year CAGR 46.21% not above 53.79% |
| skip_all_fng_le_25 | skip all entries when Fear & Greed is at most 25 | 1074 | 653 | 313,516.51 | 45.10% | 12.31% | 13.66% | 2022 | no | 7-year CAGR 45.10% not above 53.79% |
| skip_all_fng_le_10 | skip all entries when Fear & Greed is at most 10 | 68 | 910 | 507,505.57 | 54.80% | 13.97% | 15.72% | none | yes | 7-year CAGR 54.80% with drawdowns 13.97% / 15.72% |
| skip_all_fng_ge_75 | skip all entries when Fear & Greed is at least 75 | 629 | 798 | 334,048.07 | 46.32% | 18.96% | 19.31% | none | no | 7-year CAGR 46.32% not above 53.79% |
| skip_longs_fng_le_25 | skip longs when Fear & Greed is at most 25 | 343 | 824 | 305,651.82 | 44.61% | 13.50% | 16.99% | none | no | 7-year CAGR 44.61% not above 53.79% |

## Stage E: on-chain active address filters (baseline 28-coin trades)

| Variant | Rule | Removed | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|---|
| skip_longs_onchain_below | skip longs when BTC active addresses are below their 30-day SMA | 921 | 743 | 106,969.65 | 26.83% | 11.87% | 19.09% | 2025 | no | 7-year CAGR 26.83% not above 53.79% |
| skip_longs_onchain_above | skip longs when BTC active addresses are above their 30-day SMA | 1554 | 630 | 136,184.47 | 30.50% | 12.59% | 17.75% | none | no | 7-year CAGR 30.50% not above 53.79% |
| skip_shorts_onchain_below | skip shorts when BTC active addresses are below their 30-day SMA | 1260 | 688 | 410,594.47 | 50.42% | 22.50% | 22.46% | none | no | 7-year CAGR 50.42% not above 53.79% |
| skip_shorts_onchain_above | skip shorts when BTC active addresses are above their 30-day SMA | 1277 | 676 | 485,569.13 | 53.87% | 10.93% | 15.66% | none | no | 2024-2026 fresh marked drawdown 29.06% deeper than 26.21% |
| skip_all_onchain_below | skip all entries when BTC active addresses are below their 30-day SMA | 2181 | 508 | 68,098.59 | 20.66% | 15.66% | 16.04% | 2026 | no | 7-year CAGR 20.66% not above 53.79% |
| skip_all_onchain_above | skip all entries when BTC active addresses are above their 30-day SMA | 2831 | 391 | 125,698.93 | 29.26% | 11.27% | 21.33% | none | no | 7-year CAGR 29.26% not above 53.79% |

## Stage F: volatility percentile filters (baseline 28-coin trades)

| Variant | Rule | Removed | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|---|
| skip_all_vol_pct_gt_90 | skip all entries when BTC 30-day volatility percentile is above 90 | 369 | 868 | 593,086.23 | 58.13% | 13.38% | 14.00% | none | yes | 7-year CAGR 58.13% with drawdowns 13.38% / 14.00% |
| skip_all_vol_pct_gt_80 | skip all entries when BTC 30-day volatility percentile is above 80 | 795 | 747 | 591,269.79 | 58.06% | 14.35% | 14.68% | none | yes | 7-year CAGR 58.06% with drawdowns 14.35% / 14.68% |
| skip_longs_vol_pct_gt_90 | skip longs when BTC 30-day volatility percentile is above 90 | 138 | 904 | 472,886.76 | 53.32% | 14.47% | 15.05% | none | no | 7-year CAGR 53.32% not above 53.79% |
| skip_all_vol_pct_lt_10 | skip all entries when BTC 30-day volatility percentile is below 10 | 883 | 740 | 77,087.65 | 22.26% | 22.66% | 31.93% | 2025 | no | 7-year CAGR 22.26% not above 53.79% |
| skip_all_vol_pct_lt_20 | skip all entries when BTC 30-day volatility percentile is below 20 | 1395 | 636 | 49,062.63 | 16.78% | 19.50% | 29.25% | 2023, 2025 | no | 7-year CAGR 16.78% not above 53.79% |
| skip_longs_vol_pct_lt_20 | skip longs when BTC 30-day volatility percentile is below 20 | 600 | 822 | 68,028.75 | 20.65% | 16.46% | 22.66% | 2025 | no | 7-year CAGR 20.65% not above 53.79% |

## Stage G: one-day timeframe variant (core coins)

| Variant | Rule | Removed | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|---|
| timeframe_1d | 1d bars on BTC, ETH, SOL, XRP (fixed core list) | 0 | 107 | 32,546.97 | 12.65% | 9.05% | 12.78% | 2023, 2025 | no | 7-year CAGR 12.65% not above 53.79% |

## Chosen

- Name: skip_all_vol_pct_gt_90 (stage vol)
- Strategy params: {"adx_min": 25.0, "adx_period": 14, "atr_period": 14, "channel": 30, "excluded_entry_weekdays": [6], "filter": 200, "long_only": false, "rr": 6.0, "stop_atr": 3.0, "target_mode": "trailing", "trail_atr_k": 4.0, "vol_percentile_max": 90.0}
- 7 years: 868 trades, profit factor 2.294, win rate 32.14%, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%, losing years: none.
- Without the best trade: net 459,655.30, CAGR 52.73%, closed drawdown 13.38%, marked drawdown 14.00%.
- 2024-2026 fresh start: 451 trades, net 90,104.48, closed drawdown 13.38%, marked drawdown 24.69%, losing years: none.
- Real engine 2026_only: replay 23,223.55 / 121 trades against the engine 22,949.96 / 123 trades (net 1.18%, trades 1.65%, accepted).
- Real engine 2024_2026: replay 82,158.15 / 379 trades against the engine 75,428.61 / 390 trades (net 8.19%, trades 2.90%, accepted).
- Monte Carlo (2,000 draws of one year): median +57.23% (p5 +6.43%, p95 +197.09%), median max drawdown 6.84% (p95 12.86%), 2.4% chance of a losing year, 0.0% ruin.
- Walk-forward: 5 of 5 folds positive, out-of-sample profit factor 2.27.
- Multiple testing: deflated Sharpe 1.0 (bar 0.95), Bonferroni p 0.0 (bar 0.05), 69 trials counted.

## Decision

- Ship: yes.
- Reason: skip_all_vol_pct_gt_90 passed every bar with the highest 7-year CAGR.

