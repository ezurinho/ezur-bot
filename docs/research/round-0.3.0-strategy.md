# Round 0.3.0 strategy research: more coins, another timeframe, funding and momentum

Paper research only. No account, no key, no order. Tests 11 selection rules and 11 strategy variants against the shipped 0.2.98 construction. The strategy, the profile and the 2027 coin list stay as in round 0.2.98 unless a variant passes every bar below.

- Pre-registration: `docs/research/round-0.3.0-preregistration.md` (sha256 `4cbc1b5e670e52bcdc381b48277aebf303691c7498f5ba7c64904d651a782a67`)
- Window: 2020-01-01 to 2026-12-01; the sealed holdout is not opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP.
- Hypotheses: 11 selection rules, 11 strategy variants.

## Data: 28 base coins plus 12 new coins

| Coin | First 4h bar | Bars |
|---|---|---|
| PEPE | 2023-05-01 | 7978 |
| WIF | 2024-04-15 | 5878 |
| TIA | 2023-10-31 | 6878 |
| SEI | 2025-11-14 | 2411 |
| INJ | 2023-11-30 | 6700 |
| WLD | 2023-07-24 | 7474 |
| JUP | 2024-01-31 | 6327 |
| PYTH | 2023-11-20 | 6759 |
| ENA | 2025-09-17 | 2759 |
| STX | 2021-03-04 | 12706 |
| RENDER | 2024-07-15 | 5333 |
| ORDI | 2023-05-20 | 7863 |

SEI and ENA have short OKX history, so they can only trade in the last part of the window.

## Baseline: the 0.2.98 chosen construction on 7 years

| Trades | Win rate | Profit factor | Net | Return | 7-year CAGR | Max DD (closed, peak) | Max DD (marked, peak) | Losing years |
|---|---|---|---|---|---|---|---|---|
| 998 | 30.1% | 2.06 | 470,941.61 | 1883.8% | 53.23% | 16.91% | 17.24% | none |

Per year: 2020 23,223.34, 2021 9,706.47, 2022 3,107.28, 2023 74,039.60, 2024 120,302.91, 2025 35,019.30, 2026 205,542.72

## Stage A: selection rules (28 or 40 coins)

| Rule | Coins | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|
| baseline_28 | 28 | 998 | 470,941.61 | 53.23% | 16.91% | 17.24% | none | no | 7-year CAGR 53.23% not above 53.23% |
| universe_40 | 40 | 1018 | 414,727.06 | 50.62% | 15.16% | 17.24% | none | no | 7-year CAGR 50.62% not above 53.23% |
| universe_40_top8 | 40 | 1018 | 414,727.06 | 50.62% | 15.16% | 17.24% | none | no | 7-year CAGR 50.62% not above 53.23% |
| universe_40_core_all8 | 40 | 1235 | 411,347.53 | 50.46% | 19.89% | 19.99% | none | no | 7-year CAGR 50.46% not above 53.23% |
| mom_90_pos | 28 | 938 | 495,138.48 | 54.28% | 18.99% | 19.23% | none | no | closed drawdown 18.99% deeper than 16.91% |
| mom_180_pos | 28 | 967 | 509,460.02 | 54.88% | 18.99% | 19.22% | none | no | closed drawdown 18.99% deeper than 16.91% |
| mom_top5_90 | 28 | 922 | 265,115.26 | 41.94% | 16.91% | 17.34% | none | no | 7-year CAGR 41.94% not above 53.23% |
| mom_top8_90 | 28 | 998 | 470,941.61 | 53.23% | 16.91% | 17.24% | none | no | 7-year CAGR 53.23% not above 53.23% |
| mom_btc_90 | 28 | 909 | 476,876.60 | 53.49% | 18.99% | 19.23% | none | no | closed drawdown 18.99% deeper than 16.91% |
| mom_90_core | 28 | 529 | 90,804.68 | 24.48% | 13.09% | 17.24% | none | no | 7-year CAGR 24.48% not above 53.23% |
| mom_90_pos_40 | 40 | 938 | 495,138.48 | 54.28% | 18.99% | 19.23% | none | no | closed drawdown 18.99% deeper than 16.91% |

## Stage B: strategy variants (single-symbol backtests, 8 active coins)

Baseline on the 8 active coins only: 994 trades, net 443,839.32, 7-year CAGR 52.01%, closed DD 16.91%, marked DD 17.24%.

| Variant | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|
| tf_1d | 107 | 45,755.57 | 16.02% | 6.85% | 14.73% | 2023, 2025 | no | 7-year CAGR 16.02% not above 53.23% |
| tf_12h | 263 | 83,222.24 | 23.29% | 10.72% | 14.05% | 2025 | no | 7-year CAGR 23.29% not above 53.23% |
| tf_8h | 419 | 194,473.17 | 36.39% | 13.73% | 14.76% | 2025 | no | 7-year CAGR 36.39% not above 53.23% |
| funding_none | 1014 | 436,351.29 | 51.66% | 16.89% | 17.33% | none | no | 7-year CAGR 51.66% not above 53.23% |
| funding_all3 | 969 | 390,180.22 | 49.39% | 17.00% | 17.41% | none | no | 7-year CAGR 49.39% not above 53.23% |
| funding_5 | 986 | 425,999.66 | 51.17% | 16.97% | 17.44% | none | no | 7-year CAGR 51.17% not above 53.23% |
| funding_10 | 1001 | 428,748.42 | 51.30% | 16.85% | 17.25% | none | no | 7-year CAGR 51.30% not above 53.23% |
| mom_30_0 | 870 | 247,916.02 | 40.70% | 20.38% | 20.67% | none | no | 7-year CAGR 40.70% not above 53.23% |
| mom_90_0 | 578 | 82,669.15 | 23.19% | 17.34% | 17.94% | 2025 | no | 7-year CAGR 23.19% not above 53.23% |
| mom_90_10 | 474 | 57,588.13 | 18.62% | 14.27% | 18.10% | 2023, 2025 | no | 7-year CAGR 18.62% not above 53.23% |
| mom_30_5 | 746 | 136,311.83 | 30.52% | 12.46% | 12.85% | none | no | 7-year CAGR 30.52% not above 53.23% |

## Chosen

- Decision: **False** — no variant passed the pre-registered bars; the strategy stays as in round 0.2.98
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
- Stage B screens on the 8 coins that ever pass the rule; a passing variant is re-run on all 28 base coins before it can ship.
- Stage B single-symbol runs charge real funding for BTC, ETH, SOL and XRP and use the same funding filter as the baseline (BTC and ETH 3 bps, SOL and XRP off), except the funding variants that set the filter to 0, 3, 5 or 10 bps for all four.
- The 12 new coins have shorter OKX history; SEI and ENA only start in late 2025, so they can only trade in the last part of the window.
- The 1-day, 12-hour and 8-hour bars are resampled from the 4h files; the first ~200 bars are warmup, so daily bars start trading later.
- The marked-to-market drawdown is the pain while trades are open; the closed drawdown is the pain after they close. Both are shown.
- The sealed holdout from 2026-12-01 is still untouched.


## What changed in the profile

- Nothing: no variant passed the pre-registered bars, so the strategy, the profile, the validation file, the walk-forward file and the 2027 coin list stay as in round 0.2.98.
- The real profile on this PC stays in manual mode with the tested values and the hidden engine keeps running.

Nothing here is a promise. The losing years are shown on purpose.
