# Round 0.3.1 strategy research: risk management and position sizing

Paper research only. No account, no key, no order. Tests 33 single risk settings and 12 combinations against the shipped 0.2.98 construction. The strategy, the profile and the 2027 coin list stay as in round 0.2.98 unless a variant passes every bar below.

- Pre-registration: `docs/research/round-0.3.1-preregistration.md` (sha256 `d30d7f870418e2f381c98efbc5e535faea69d605720259af90fd00356fbe1b63`)
- Window: 2020-01-01 to 2026-12-01; the sealed holdout is not opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP.
- Hypotheses: 33 risk settings, 12 combinations.

## Baseline: the 0.2.98 chosen construction on 7 years

| Trades | Win rate | Profit factor | Net | Return | 7-year CAGR | Max DD (closed, peak) | Max DD (marked, peak) | Losing years |
|---|---|---|---|---|---|---|---|---|
| 998 | 30.1% | 2.06 | 470,941.61 | 1883.8% | 53.23% | 16.91% | 17.24% | none |

Per year: 2020 23,223.34, 2021 9,706.47, 2022 3,107.28, 2023 74,039.60, 2024 120,302.91, 2025 35,019.30, 2026 205,542.72

## Stage A: one change at a time (33 risk settings)

| Variant | Change | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|
| brake_15 | limit 15 | 998 | 470,941.61 | 53.23% | 16.91% | 17.24% | none | no | 7-year CAGR 53.23% not above 53.23% |
| brake_25 | limit 25 | 998 | 470,941.61 | 53.23% | 16.91% | 17.24% | none | no | 7-year CAGR 53.23% not above 53.23% |
| brake_floor_050 | floor 0.5 | 998 | 375,559.20 | 48.63% | 16.98% | 17.25% | none | no | 7-year CAGR 48.63% not above 53.23% |
| brake_floor_075 | floor 0.75 | 998 | 421,507.85 | 50.95% | 17.05% | 17.31% | none | no | 7-year CAGR 50.95% not above 53.23% |
| brake_halt_150 | halt 1.5 | 998 | 470,941.61 | 53.23% | 16.91% | 17.24% | none | no | 7-year CAGR 53.23% not above 53.23% |
| brake_halt_200 | halt 2 | 998 | 470,941.61 | 53.23% | 16.91% | 17.24% | none | no | 7-year CAGR 53.23% not above 53.23% |
| corr_050 | correlation cap 0.5 | 446 | 170,940.60 | 34.20% | 10.86% | 12.53% | none | no | 7-year CAGR 34.20% not above 53.23% |
| corr_060 | correlation cap 0.6 | 517 | 83,158.01 | 23.27% | 15.75% | 18.20% | none | no | 7-year CAGR 23.27% not above 53.23% |
| corr_070 | correlation cap 0.7 | 627 | 104,927.48 | 26.55% | 11.00% | 13.16% | none | no | 7-year CAGR 26.55% not above 53.23% |
| corr_080 | correlation cap 0.8 | 753 | 150,569.01 | 32.11% | 14.21% | 14.88% | none | no | 7-year CAGR 32.11% not above 53.23% |
| heat_10 | open risk 10% | 998 | 470,941.61 | 53.23% | 16.91% | 17.24% | none | no | 7-year CAGR 53.23% not above 53.23% |
| heat_3 | open risk 3% | 940 | 128,081.84 | 29.55% | 15.28% | 18.24% | none | no | 7-year CAGR 29.55% not above 53.23% |
| heat_4 | open risk 4% | 986 | 381,150.35 | 48.92% | 16.21% | 17.24% | none | no | 7-year CAGR 48.92% not above 53.23% |
| heat_8 | open risk 8% | 998 | 470,941.61 | 53.23% | 16.91% | 17.24% | none | no | 7-year CAGR 53.23% not above 53.23% |
| risk_050 | risk 0.5% | 998 | 105,261.48 | 26.59% | 8.69% | 24.65% | none | no | 7-year CAGR 26.59% not above 53.23% |
| risk_075 | risk 0.75% | 998 | 237,468.28 | 39.92% | 12.86% | 18.59% | none | no | 7-year CAGR 39.92% not above 53.23% |
| risk_125 | risk 1.25% | 995 | 806,992.12 | 64.99% | 20.84% | 20.99% | none | no | closed drawdown 20.84% deeper than 16.91% |
| risk_150 | risk 1.5% | 986 | 1,130,907.73 | 72.92% | 23.67% | 23.78% | none | no | closed drawdown 23.67% deeper than 16.91% |
| risk_200 | risk 2% | 423 | 68,360.02 | 20.71% | 27.34% | 27.36% | 2023 | no | 7-year CAGR 20.71% not above 53.23% |
| short_050 | short weight 0.5 | 998 | 388,865.47 | 49.32% | 16.60% | 20.57% | none | no | 7-year CAGR 49.32% not above 53.23% |
| short_070 | short weight 0.7 | 998 | 435,263.98 | 51.61% | 16.76% | 18.65% | none | no | 7-year CAGR 51.61% not above 53.23% |
| short_100 | short weight 1 | 998 | 507,180.17 | 54.79% | 17.09% | 17.32% | none | no | closed drawdown 17.09% deeper than 16.91% |
| slots_1 | 1 slot | 354 | 102,014.47 | 26.14% | 8.25% | 10.08% | none | no | 7-year CAGR 26.14% not above 53.23% |
| slots_2 | 2 slots | 645 | 183,490.84 | 35.39% | 12.28% | 12.37% | none | no | 7-year CAGR 35.39% not above 53.23% |
| slots_3 | 3 slots | 864 | 297,500.00 | 44.10% | 16.66% | 17.24% | none | no | 7-year CAGR 44.10% not above 53.23% |
| slots_5 | 5 slots | 1082 | 465,415.17 | 52.99% | 19.02% | 19.27% | none | no | 7-year CAGR 52.99% not above 53.23% |
| slots_6 | 6 slots | 1133 | 437,350.69 | 51.71% | 19.02% | 19.28% | none | no | 7-year CAGR 51.71% not above 53.23% |
| slots_8 | 8 slots | 1164 | 429,555.07 | 51.34% | 19.02% | 19.29% | none | no | 7-year CAGR 51.34% not above 53.23% |
| vol_035 | vol target 0.35 | 998 | 227,097.26 | 39.12% | 12.52% | 18.79% | none | no | 7-year CAGR 39.12% not above 53.23% |
| vol_040 | vol target 0.4 | 998 | 307,798.75 | 44.75% | 14.22% | 18.15% | none | no | 7-year CAGR 44.75% not above 53.23% |
| vol_055 | vol target 0.55 | 997 | 598,180.85 | 58.32% | 19.22% | 19.42% | none | no | closed drawdown 19.22% deeper than 16.91% |
| vol_060 | vol target 0.6 | 997 | 658,853.30 | 60.43% | 20.85% | 21.03% | none | no | closed drawdown 20.85% deeper than 16.91% |
| vol_off | vol target off | 998 | 267,292.91 | 42.09% | 20.45% | 20.80% | none | no | 7-year CAGR 42.09% not above 53.23% |

## Stage B: combinations (12 variants)

| Variant | Change | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|---|
| combo_risk075_slots6 | risk 0.75%, 6 slots | 1138 | 242,292.15 | 40.28% | 14.51% | 18.59% | none | no | 7-year CAGR 40.28% not above 53.23% |
| combo_risk125_brake15 | risk 1.25%, limit 15 | 953 | 445,184.81 | 52.07% | 19.96% | 19.92% | none | no | 7-year CAGR 52.07% not above 53.23% |
| combo_risk125_corr070 | risk 1.25%, correlation cap 0.7 | 627 | 158,864.38 | 32.98% | 13.59% | 14.16% | none | no | 7-year CAGR 32.98% not above 53.23% |
| combo_risk125_corr070_vol040 | risk 1.25%, correlation cap 0.7, vol target 0.4 | 627 | 112,163.32 | 27.53% | 11.43% | 12.76% | none | no | 7-year CAGR 27.53% not above 53.23% |
| combo_risk125_heat4 | risk 1.25%, open risk 4% | 962 | 251,478.08 | 40.96% | 20.41% | 20.33% | none | no | 7-year CAGR 40.96% not above 53.23% |
| combo_risk125_short070 | risk 1.25%, short weight 0.7 | 995 | 737,878.54 | 62.96% | 20.62% | 20.78% | none | no | closed drawdown 20.62% deeper than 16.91% |
| combo_risk125_slots3 | risk 1.25%, 3 slots | 864 | 506,950.51 | 54.78% | 20.48% | 20.68% | none | no | closed drawdown 20.48% deeper than 16.91% |
| combo_risk125_vol040 | risk 1.25%, vol target 0.4 | 997 | 514,329.34 | 55.08% | 17.57% | 17.81% | none | no | closed drawdown 17.57% deeper than 16.91% |
| combo_risk150_corr070_heat4 | risk 1.5%, correlation cap 0.7, open risk 4% | 615 | 137,000.40 | 30.60% | 16.12% | 16.08% | none | no | 7-year CAGR 30.60% not above 53.23% |
| combo_risk150_corr070_slots3 | risk 1.5%, correlation cap 0.7, 3 slots | 604 | 239,604.41 | 40.08% | 16.12% | 16.53% | none | no | 7-year CAGR 40.08% not above 53.23% |
| combo_slots6_corr070 | 6 slots, correlation cap 0.7 | 635 | 104,615.05 | 26.50% | 11.00% | 13.16% | none | no | 7-year CAGR 26.50% not above 53.23% |
| combo_slots6_heat8 | 6 slots, open risk 8% | 1138 | 477,547.17 | 53.52% | 19.02% | 19.26% | none | no | closed drawdown 19.02% deeper than 16.91% |

## Chosen

- Decision: **False** — no variant passed the pre-registered bars; the risk settings stay as in round 0.2.98
- Chosen: baseline (baseline)
- 7 years: 998 trades, profit factor 2.06, net 470,941.61, 7-year CAGR 53.23%, closed DD 16.91%, marked DD 17.24%, losing years: none
- Without the best trade: net 363,688.05, 7-year CAGR 47.99%, closed DD 16.91%, marked DD 17.24%, losing years: none
- 2024-2026 fresh start: 501 trades, net 66,788.90, closed DD 16.91%, marked DD 27.21%, losing years: none

## Real engine check

- 2024_2026: replay 63,274.82/444 trades, engine 63,442.14/441 trades, net diff 0.26%, trades diff 0.68%, accepted: True
- 2026_only: replay 17,694.86/142 trades, engine 19,648.35/142 trades, net diff 11.04%, trades diff 0.00%, accepted: True

## Monte Carlo (2,000 draws of one year)

- median return 50.93% (p5 2.74%, p95 201.05%), median max DD 7.59% (p95 13.97%), chance losing year 3.8%, chance ruin 0.0%

## Limits

- The 7-year window includes 2020-2023, which were used in earlier rounds to pick the base rules, so this is still in-sample research, not a live forward record.
- Every variant is a portfolio replay of the same 28-coin single-symbol trades on one shared account; the single-symbol trades do not change, only how they are sized and combined.
- The replay models risk per trade, slots, max open risk, correlation cap, short weight, vol target and the drawdown brake. Engine-only risk rules (daily loss cap, loss streak brake, max trades per day, Kelly sizing) are not modeled here and stay as tested in earlier rounds.
- The correlation cap uses the 30-day daily-return correlation of the two coins; a new trade is skipped when an open trade in the same direction is above the cap.
- The marked-to-market drawdown is the pain while trades are open; the closed drawdown is the pain after they close. Both are shown.
- The sealed holdout from 2026-12-01 is still untouched.

Nothing here is a promise. The losing years are shown on purpose.
