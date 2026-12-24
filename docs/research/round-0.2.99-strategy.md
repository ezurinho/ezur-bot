# Round 0.2.99 strategy research: can the honest 2020-2026 backtest make more money?

Paper research only. No account, no key, no order. No new backtest of the shipped strategy: the strategy, the profile and the 2027 coin list stay as in round 0.2.98 unless a variant passes the bars below.

- Pre-registration: `docs/research/round-0.2.99-preregistration.md` (sha256 `18518f6ae6d49bf2706bb7f0e28c8bfd35e4f1ef3f5feb2e477d8d61183a5680`)
- Window: 2020-01-01 to 2026-12-01; the sealed holdout is not opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP.
- Hypotheses: 9 selection rules, 8 sizing combos, 10 strategy variants.

## Baseline: the 0.2.98 chosen construction on 7 years

| Trades | Win rate | Profit factor | Net | Return | 7-year CAGR | Max DD (closed, peak) | Max DD (marked, peak) | Losing years |
|---|---|---|---|---|---|---|---|---|
| 998 | 30.1% | 2.06 | 470,941.61 | 1883.8% | 53.23% | 16.91% | 17.24% | none |

Per year: 2020 23,223.34, 2021 9,706.47, 2022 3,107.28, 2023 74,039.60, 2024 120,302.91, 2025 35,019.30, 2026 205,542.72

## Stage A1: coin selection rules

| Rule | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|
| baseline | 998 | 470,941.61 | 53.23% | 16.91% | 17.24% | none | no | 7-year CAGR 53.23% not above 53.23% |
| rule_top6 | 968 | 315,378.04 | 45.21% | 16.91% | 17.27% | none | no | 7-year CAGR 45.21% not above 53.23% |
| rule_top8 | 998 | 470,941.61 | 53.23% | 16.91% | 17.24% | none | no | 7-year CAGR 53.23% not above 53.23% |
| rule_minpf15 | 1040 | 391,867.76 | 49.48% | 20.85% | 20.95% | none | no | 7-year CAGR 49.48% not above 53.23% |
| rule_mintrades60 | 1016 | 421,509.02 | 50.95% | 16.91% | 17.24% | none | no | 7-year CAGR 50.95% not above 53.23% |
| rule_core_all8 | 1224 | 402,863.51 | 50.04% | 24.27% | 24.38% | none | no | 7-year CAGR 50.04% not above 53.23% |
| rule_core_btc_eth | 782 | 302,032.46 | 44.38% | 16.38% | 16.08% | none | no | 7-year CAGR 44.38% not above 53.23% |
| rule_core_btc_eth_sol | 908 | 370,620.96 | 48.37% | 16.91% | 17.22% | none | no | 7-year CAGR 48.37% not above 53.23% |
| rule_core_none | 617 | 151,888.33 | 32.25% | 16.38% | 18.57% | none | no | 7-year CAGR 32.25% not above 53.23% |

## Stage A2: sizing and construction combos

| Combo | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|
| baseline | 998 | 470,941.61 | 53.23% | 16.91% | 17.24% | none | no | 7-year CAGR 53.23% not above 53.23% |
| openrisk_4 | 986 | 381,150.35 | 48.92% | 16.21% | 17.24% | none | no | 7-year CAGR 48.92% not above 53.23% |
| openrisk_5 | 997 | 444,583.52 | 52.04% | 16.91% | 17.24% | none | no | 7-year CAGR 52.04% not above 53.23% |
| slots_3 | 864 | 297,500.00 | 44.10% | 16.66% | 17.24% | none | no | 7-year CAGR 44.10% not above 53.23% |
| short_09 | 998 | 482,967.65 | 53.76% | 16.97% | 17.21% | none | no | closed drawdown 16.97% deeper than 16.91% |
| long_105 | 997 | 502,497.69 | 54.59% | 17.66% | 17.90% | none | no | closed drawdown 17.66% deeper than 16.91% |
| corr_01 | 379 | 128,913.12 | 29.65% | 10.76% | 11.39% | none | no | 7-year CAGR 29.65% not above 53.23% |
| corr_02 | 382 | 141,486.58 | 31.11% | 10.76% | 16.55% | none | no | 7-year CAGR 31.11% not above 53.23% |

## Stage B: strategy variants (single-symbol backtests, 8 active coins)

| Variant | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|
| vol_10 | 969 | 522,259.65 | 55.40% | 19.73% | 19.96% | none | no | closed drawdown 19.73% deeper than 16.91% |
| vol_12 | 946 | 473,967.99 | 53.37% | 19.53% | 19.79% | none | no | closed drawdown 19.53% deeper than 16.91% |
| atr_max_4 | 921 | 492,992.59 | 54.19% | 18.51% | 18.72% | none | no | closed drawdown 18.51% deeper than 16.91% |
| filter_days_200 | 640 | 203,994.20 | 37.22% | 15.54% | 16.14% | 2025 | no | 7-year CAGR 37.22% not above 53.23% |
| stop_structural | 1031 | 135,781.22 | 30.46% | 13.02% | 13.11% | none | no | 7-year CAGR 30.46% not above 53.23% |
| trail_3 | 1145 | 133,682.45 | 30.21% | 20.36% | 21.11% | none | no | 7-year CAGR 30.21% not above 53.23% |
| trail_6 | 861 | 947,794.74 | 68.72% | 16.58% | 19.66% | none | no | marked drawdown 19.66% deeper than 17.24% |
| breakeven_05 | 1059 | 278,810.90 | 42.87% | 13.93% | 15.23% | none | no | 7-year CAGR 42.87% not above 53.23% |
| hold_200 | 1014 | 527,385.71 | 55.61% | 17.05% | 17.25% | none | no | closed drawdown 17.05% deeper than 16.91% |
| pyramid_05 | 1012 | 521,434.16 | 55.37% | 19.01% | 18.99% | none | no | closed drawdown 19.01% deeper than 16.91% |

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
- Stage B screens on the 8 coins that ever pass the rule; a passing variant is re-run on all 28 coins before it can ship.
- The marked-to-market drawdown is the pain while trades are open; the closed drawdown is the pain after they close. Both are shown.
- The sealed holdout from 2026-12-01 is still untouched.

## What changed in the profile

- Nothing: no variant passed the pre-registered bars, so the strategy, the profile, the validation file, the walk-forward file and the 2027 coin list stay as in round 0.2.98.
- The real profile on this PC stays in manual mode with the tested values and the hidden engine keeps running.

Nothing here is a promise. The losing years are shown on purpose.
