# Round 0.2.97 strategy research: can the honest 2020-2026 backtest make more money?

Paper research only. No account, no key, no order. No new backtest of the shipped strategy: the strategy, the profile and the 2027 coin list stay as in round 0.2.91 unless a variant passes the bars below.

- Pre-registration: `docs/research/round-0.2.97-preregistration.md` (sha256 `a7fc62f266d6f00f6aac3c68397f2452a40a6cb5bb4efd51ca796d5012521216`)
- Window: 2020-01-01 to 2026-12-01; the sealed holdout is not opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP.
- Hypotheses: 14 selection rules, 15 sizing combos, 8 strategy variants.

## Baseline: the 0.2.91 chosen construction on 7 years

| Trades | Win rate | Profit factor | Net | Return | 7-year CAGR | Max DD (closed, peak) | Max DD (marked, peak) | Losing years |
|---|---|---|---|---|---|---|---|---|
| 994 | 29.9% | 2.03 | 443,839.32 | 1775.4% | 52.01% | 16.91% | 17.24% | none |

Per year: 2020 23,223.34, 2021 9,706.47, 2022 3,107.28, 2023 74,039.60, 2024 120,302.91, 2025 19,149.54, 2026 194,310.19

## Stage A1: coin selection rules

| Rule | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|
| baseline | 994 | 443,839.32 | 52.01% | 16.91% | 17.24% | none | no | 7-year CAGR 52.01% not above 52.01% |
| year_pf14_n50_core | 1102 | 330,542.82 | 46.12% | 22.46% | 22.65% | none | no | 7-year CAGR 46.12% not above 52.01% |
| year_pf18_n75_core | 959 | 438,825.61 | 51.78% | 16.91% | 17.24% | none | no | 7-year CAGR 51.78% not above 52.01% |
| year_pf16_n100_core | 931 | 462,015.30 | 52.84% | 16.91% | 17.24% | none | no | 2024-2026 fresh marked drawdown 31.23% deeper than 27.21% |
| year_pf16_n75_dd20_core | 994 | 443,839.32 | 52.01% | 16.91% | 17.24% | none | no | 7-year CAGR 52.01% not above 52.01% |
| year_pf16_n75_dd30_core | 998 | 470,941.61 | 53.23% | 16.91% | 17.24% | none | yes | 7-year CAGR 53.23% with drawdowns 16.91% / 17.24% |
| year_pf16_n75_top3_core | 608 | 94,705.99 | 25.07% | 16.06% | 20.33% | none | no | 7-year CAGR 25.07% not above 52.01% |
| year_pf16_n75_top6_core | 974 | 306,717.38 | 44.68% | 16.91% | 17.28% | none | no | 7-year CAGR 44.68% not above 52.01% |
| year_pf16_n75_top8_core | 994 | 443,839.32 | 52.01% | 16.91% | 17.24% | none | no | 7-year CAGR 52.01% not above 52.01% |
| half_pf16_n40_core | 1085 | 388,213.31 | 49.29% | 16.91% | 17.91% | none | no | 7-year CAGR 49.29% not above 52.01% |
| quarter_pf16_n20_core | 1162 | 414,666.16 | 50.62% | 16.91% | 17.24% | none | no | 7-year CAGR 50.62% not above 52.01% |
| year_pf16_n75_window365_core | 841 | 456,130.19 | 52.57% | 18.99% | 19.25% | none | no | closed drawdown 18.99% deeper than 16.91% |
| year_sharpe_top5_core | 919 | 311,561.66 | 44.98% | 16.91% | 17.28% | none | no | 7-year CAGR 44.98% not above 52.01% |
| year_pf16_n75_top5_core | 924 | 279,786.65 | 42.94% | 16.91% | 17.32% | none | no | 7-year CAGR 42.94% not above 52.01% |

## Stage A2: sizing and construction combos

| Combo | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|
| baseline | 998 | 470,941.61 | 53.23% | 16.91% | 17.24% | none | yes | 7-year CAGR 53.23% with drawdowns 16.91% / 17.24% |
| vol_052 | 998 | 540,890.48 | 56.15% | 18.23% | 18.45% | none | no | closed drawdown 18.23% deeper than 16.91% |
| vol_056 | 997 | 617,451.57 | 59.01% | 19.54% | 19.74% | none | no | closed drawdown 19.54% deeper than 16.91% |
| short_07 | 998 | 435,263.98 | 51.61% | 16.76% | 18.65% | none | no | 7-year CAGR 51.61% not above 52.01% |
| short_10 | 998 | 507,180.17 | 54.79% | 17.09% | 17.32% | none | no | closed drawdown 17.09% deeper than 16.91% |
| risk_11 | 998 | 597,004.60 | 58.27% | 18.50% | 18.70% | none | no | closed drawdown 18.50% deeper than 16.91% |
| risk_12 | 997 | 720,157.77 | 62.41% | 20.06% | 20.23% | none | no | closed drawdown 20.06% deeper than 16.91% |
| slots_5 | 1082 | 465,415.17 | 52.99% | 19.02% | 19.27% | none | no | closed drawdown 19.02% deeper than 16.91% |
| openrisk_8 | 998 | 470,941.61 | 53.23% | 16.91% | 17.24% | none | yes | 7-year CAGR 53.23% with drawdowns 16.91% / 17.24% |
| brake_24 | 998 | 470,941.61 | 53.23% | 16.91% | 17.24% | none | yes | 7-year CAGR 53.23% with drawdowns 16.91% / 17.24% |
| no_brake | 998 | 470,941.61 | 53.23% | 16.91% | 17.24% | none | yes | 7-year CAGR 53.23% with drawdowns 16.91% / 17.24% |
| corr_03 | 396 | 160,821.12 | 33.18% | 10.76% | 14.33% | none | no | 7-year CAGR 33.18% not above 52.01% |
| corr_05 | 446 | 170,940.60 | 34.20% | 10.86% | 12.53% | none | no | 7-year CAGR 34.20% not above 52.01% |
| long_085 | 998 | 338,197.41 | 46.56% | 14.64% | 16.83% | none | no | 7-year CAGR 46.56% not above 52.01% |
| long_11 | 998 | 572,335.49 | 57.36% | 18.40% | 18.61% | none | no | closed drawdown 18.40% deeper than 16.91% |

## Stage B: strategy variants (single-symbol backtests, 8 active coins)

| Variant | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|
| channel_20 | 1181 | 599,125.08 | 58.35% | 20.27% | 21.25% | none | no | closed drawdown 20.27% deeper than 16.91% |
| stop_25 | 1012 | 702,769.51 | 61.86% | 17.23% | 18.85% | none | no | closed drawdown 17.23% deeper than 16.91% |
| trail_5 | 943 | 817,271.77 | 65.28% | 16.15% | 19.57% | 2022 | no | marked drawdown 19.57% deeper than 17.24% |
| channel_20_stop_25 | 1169 | 823,482.88 | 65.45% | 21.99% | 22.06% | none | no | closed drawdown 21.99% deeper than 16.91% |
| slope_10 | 764 | 217,943.35 | 38.38% | 15.16% | 15.69% | none | no | 7-year CAGR 38.38% not above 52.01% |
| atr_min_05 | 1013 | 318,159.64 | 45.38% | 17.08% | 17.38% | none | no | 7-year CAGR 45.38% not above 52.01% |
| adx_20 | 1098 | 627,670.15 | 59.37% | 18.66% | 18.93% | none | no | closed drawdown 18.66% deeper than 16.91% |
| min_breakout_02 | 929 | 526,365.27 | 55.57% | 16.88% | 17.17% | none | no | 2024-2026 fresh net 56168.69 not above 61772.81 |

## Chosen

- Decision: **True** — baseline passed every bar with the highest 7-year CAGR
- Chosen: baseline (combo)
- 7 years: 998 trades, profit factor 2.06, net 470,941.61, 7-year CAGR 53.23%, closed DD 16.91%, marked DD 17.24%, losing years: none
- Without the best trade: net 363,688.05, 7-year CAGR 47.99%, closed DD 16.91%, marked DD 17.24%, losing years: none
- 2024-2026 fresh start: 501 trades, net 66,788.90, closed DD 16.91%, marked DD 27.21%, losing years: none

## Real engine check

- 2026_only: replay 17,694.86/142 trades, engine 19,648.39/142 trades, net diff 11.04%, trades diff 0.00%, accepted: True
- 2024_2026: replay 63,274.82/444 trades, engine 63,428.94/439 trades, net diff 0.24%, trades diff 1.13%, accepted: True

## Monte Carlo (2,000 draws of one year)

- median return 50.93% (p5 2.74%, p95 201.05%), median max DD 7.59% (p95 13.97%), chance losing year 3.8%, chance ruin 0.0%

## Limits

- The 7-year window includes 2020-2023, which were used in earlier rounds to pick the base rules, so this is still in-sample research, not a live forward record.
- The core list is the four coins with a real funding file (data availability, not a performance pick). Only BTC, ETH, SOL and XRP charge real funding.
- Stage B screens on the 8 coins that ever pass the rule; a passing variant is re-run on all 28 coins before it can ship.
- The marked-to-market drawdown is the pain while trades are open; the closed drawdown is the pain after they close. Both are shown.
- The sealed holdout from 2026-12-01 is still untouched.

## What changed in the profile

- `profiles/okx/config.json`: `portfolio.max_dd_pct` 25.0 to 30.0 (the only change).
- `config/okx-validation.json`: the same.
- `data/okx/walk_forward.json`: `rule.max_dd_pct` 25.0 to 30.0.
- The 2026 and 2027 lists stay BTC, ETH, FIL, SOL and XRP; the 2025 list adds DOGE (in the past).
- The real profile on this PC was updated and the hidden engine restarted.

Nothing here is a promise. The losing years are shown on purpose.
