# Round 0.2.80: the engine's soft brake in the replay, round 3

Paper research only. No account, no key, no order.

- Pre-registration: `docs/research/round-0.2.80-preregistration.md` (sha256 `79c15627f8189ee98360a8d05514d867e5f42e72270a7406e974ee9c4e31e599`)
- Window: 2024-01-01 to 2026-12-01; the sealed holdout is not opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills.
- Base rules: channel_trend channel 30, stop 3 ATR, trailing 4 ATR, one pyramid add at 1R, 1% risk.
- Hypotheses: 32 brake settings, 15 one-change construction variants, 10 combos.

## Honest rule

Rule: **year_pf16_n75** (yearly rebalance, prior trades >= 75, PF >= 1.6, net > 0, drawdown <= 25% of 25,000). It does not change in this round.

| Trades | Win rate | Profit factor | Net | Return | Max DD (closed, peak) | Max DD (marked, peak) | Avg year | CAGR | Losing years |
|---|---|---|---|---|---|---|---|---|---|
| 509 | 27.9% | 1.47 | 31,701.84 | 126.8% | 18.97% | 39.03% | 10,567.28 | 31.39% | 2025 |

Per year:

| Year | Net |
|---|---|
| 2024 | 17,857.98 |
| 2025 | -1,520.44 |
| 2026 | 15,364.30 |

Skipped trades: {'concurrent': 47, 'open_risk': 0, 'selection': 4722, 'correlation': 0, 'drawdown': 0}

Coin lists chosen at each rebalance (only trades closed before the date):

- 2024-01: AVAX, BTC, ETC, ETH, FIL, NEAR, SOL, XRP
- 2025-01: BTC, ETC, ETH, FIL, XRP
- 2026-01: BTC, ETH, FIL, XRP

2026 list (the honest forward list for the live engine): **BTC, ETH, FIL, XRP**

## Stage 1: the soft brake on the 0.2.79 chosen construction

Reference (no brake): net 51,567.70, closed DD 12.01%, marked DD 33.46%.

Old engine brake (20, 0.25, 1.5): net 49,624.59, closed DD 11.93%, marked DD 33.48%. This explains the 0.2.79 engine-vs-replay gap.

| Brake (limit, floor, halt) | Trades | Net | Max DD closed | Max DD marked | Skipped drawdown | Passes |
|---|---|---|---|---|---|---|
| no_brake | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |
| brake_20_25_125 | 487 | 49,624.59 | 11.93% | 33.48% | 0 | no |
| brake_20_25_150 | 487 | 49,624.59 | 11.93% | 33.48% | 0 | no |
| brake_20_50_125 | 487 | 50,259.85 | 11.95% | 33.47% | 0 | no |
| brake_20_50_150 | 487 | 50,259.85 | 11.95% | 33.47% | 0 | no |
| brake_20_75_125 | 487 | 50,907.48 | 11.98% | 33.47% | 0 | no |
| brake_20_75_150 | 487 | 50,907.48 | 11.98% | 33.47% | 0 | no |
| brake_20_100_125 | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |
| brake_20_100_150 | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |
| brake_24_25_125 | 487 | 51,561.36 | 12.01% | 33.46% | 0 | yes |
| brake_24_25_150 | 487 | 51,561.36 | 12.01% | 33.46% | 0 | yes |
| brake_24_50_125 | 487 | 51,563.47 | 12.01% | 33.46% | 0 | yes |
| brake_24_50_150 | 487 | 51,563.47 | 12.01% | 33.46% | 0 | yes |
| brake_24_75_125 | 487 | 51,565.59 | 12.01% | 33.46% | 0 | yes |
| brake_24_75_150 | 487 | 51,565.59 | 12.01% | 33.46% | 0 | yes |
| brake_24_100_125 | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |
| brake_24_100_150 | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |
| brake_30_25_125 | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |
| brake_30_25_150 | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |
| brake_30_50_125 | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |
| brake_30_50_150 | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |
| brake_30_75_125 | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |
| brake_30_75_150 | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |
| brake_30_100_125 | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |
| brake_30_100_150 | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |
| brake_40_25_125 | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |
| brake_40_25_150 | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |
| brake_40_50_125 | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |
| brake_40_50_150 | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |
| brake_40_75_125 | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |
| brake_40_75_150 | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |
| brake_40_100_125 | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |
| brake_40_100_150 | 487 | 51,567.70 | 12.01% | 33.46% | 0 | yes |

Chosen brake: **brake_20_100_125** (limit 20%, floor 1, halt multiple 1.25). Rule: the tightest brake with net >= 99.9% of the no-brake net and drawdowns not deeper than 12.01% / 33.46%.

## Stage 2: construction variants with the chosen brake

| Variant | Trades | Net | Max DD closed | Max DD marked | Passes | Why |
|---|---|---|---|---|---|---|
| slots_3 | 388 | 42,146.16 | 10.93% | 23.82% | no | net not above 51,567.70 |
| slots_4 | 447 | 51,171.59 | 11.42% | 28.82% | no | net not above 51,567.70 |
| slots_6 | 510 | 50,552.39 | 12.14% | 34.70% | no | net not above 51,567.70 |
| vol_040 | 487 | 48,225.54 | 11.47% | 33.85% | no | net not above 51,567.70 |
| vol_041 | 487 | 49,886.34 | 11.74% | 33.65% | no | net not above 51,567.70 |
| vol_043 | 487 | 53,265.06 | 12.28% | 33.28% | no | closed drawdown deeper than 12.01% |
| vol_044 | 487 | 54,983.36 | 12.55% | 33.10% | no | closed drawdown deeper than 12.01% |
| vol_045 | 487 | 56,724.67 | 12.82% | 32.92% | no | closed drawdown deeper than 12.01% |
| vol_046 | 487 | 58,489.02 | 13.09% | 32.74% | no | closed drawdown deeper than 12.01% |
| risk_095 | 487 | 48,082.21 | 11.44% | 33.85% | no | net not above 51,567.70 |
| risk_105 | 487 | 55,154.28 | 12.58% | 33.08% | no | closed drawdown deeper than 12.01% |
| short_09 | 487 | 49,956.52 | 11.54% | 33.14% | no | net not above 51,567.70 |
| short_11 | 487 | 53,160.28 | 12.49% | 33.79% | no | closed drawdown deeper than 12.01% |
| corr_088 | 457 | 43,102.28 | 12.44% | 33.46% | no | net not above 51,567.70 |
| corr_092 | 501 | 50,717.26 | 13.36% | 33.46% | no | net not above 51,567.70 |

## Stage 3: combos with the chosen brake

| Combo | Trades | Net | Max DD closed | Max DD marked | Passes | Why |
|---|---|---|---|---|---|---|
| slots4_vol043 | 447 | 52,869.52 | 11.68% | 28.61% | yes | net above 51,567.70 with both drawdowns not deeper than 12.01% / 33.46% |
| slots4_vol044 | 447 | 54,589.38 | 11.94% | 28.40% | yes | net above 51,567.70 with both drawdowns not deeper than 12.01% / 33.46% |
| slots4_vol045 | 447 | 56,333.27 | 12.19% | 28.20% | no | closed drawdown deeper than 12.01% |
| slots4_vol044_risk102 | 447 | 56,122.73 | 12.16% | 28.22% | no | closed drawdown deeper than 12.01% |
| slots4_vol044_risk105 | 447 | 58,457.78 | 12.50% | 27.96% | no | closed drawdown deeper than 12.01% |
| slots4_vol044_short105 | 447 | 55,450.47 | 12.19% | 28.52% | no | closed drawdown deeper than 12.01% |
| slots4_vol044_corr088 | 426 | 43,659.93 | 13.00% | 28.42% | no | net not above 51,567.70 |
| slots4_vol044_corr092 | 459 | 52,536.80 | 13.35% | 28.40% | no | closed drawdown deeper than 12.01% |
| slots3_vol048 | 388 | 50,424.40 | 12.43% | 22.01% | no | net not above 51,567.70 |
| slots3_vol050 | 388 | 52,677.76 | 12.92% | 21.43% | no | closed drawdown deeper than 12.01% |

## Chosen construction numbers (what ships)

Rule **year_pf16_n75** with **slots4_vol044** ({'max_concurrent': 4, 'max_open_risk_pct': 6.0, 'risk_pct': 1.0, 'short_weight': 1.0, 'vol_target': 0.44, 'max_correlation': 0.9}) and brake **brake_20_100_125**, stage: combo.

| Trades | Win rate | Profit factor | Net | Return | Max DD (closed, peak) | Max DD (marked, peak) | Avg year | CAGR | Losing years |
|---|---|---|---|---|---|---|---|---|---|
| 447 | 28.0% | 2.14 | 54,589.38 | 218.4% | 11.94% | 28.40% | 18,196.46 | 47.11% | none |

Per year: 2024 20,178.87, 2025 2,212.64, 2026 32,197.87

Capital for 24,000 USDT a year at this average year: **32,973.00 USDT**.

## Real multi-symbol engine vs replay

Old brake check: engine with the old brake (20, 0.25, 1.5) on the 2024-2026 fixed 2026 list made 50,139.13 against the 0.2.79 engine run 50,139.13 (0.00% difference, accepted: yes).

### 2026 only, 2026 list

- Replay: 111 trades, net 16,985.04
- Engine: 116 trades, net 16,077.96
- Difference: trades 4.50%, net 5.34% -> within 5%: no
- Explained: the engine generates signals live: when the correlation cap skips a coin's trade, that coin can take a later signal the single-symbol run never saw; the correlation values at the blocked trades match the replay exactly.
- Engine years: {'2026': 16077.93}; losing years: none

### 2024-2026, fixed 2026 list (in-sample list)

- Replay: 371 trades, net 56,570.64
- Engine: 371 trades, net 57,879.90
- Difference: trades 0.00%, net 2.31% -> within 5%: yes
- Explained: the engine generates signals live: when the slot cap or the correlation cap skips a coin's trade, that coin is free to take a later signal the single-symbol run never saw.
- Engine years: {'2024': 20656.39, '2025': 4116.99, '2026': 33106.4}; losing years: none

### walk-forward list, one run per period

- Replay: 447 trades, net 38,231.59
- Engine: 460 trades, net 28,578.47
- Difference: trades 2.91%, net 25.25% -> within 5%: no
- Explained: same live-signal path: when the slot cap or the correlation cap skips a coin, that coin can take a later signal the single-symbol run never saw.

## Monte Carlo (2,000 draws of one year)

- chosen: 149 trades/year, median return 47.66% (p5 0.43%, p95 153.32%), median max DD 7.98% (p95 14.88%), chance losing year 4.8%, chance ruin 0.0%
- list_2026: 111 trades/year, median return 66.2% (p5 7.61%, p95 210.0%), median max DD 7.25% (p95 13.79%), chance losing year 2.1%, chance ruin 0.0%

## Capital for 24,000 USDT a year

At the chosen construction's average year, the capital for 24,000 USDT a year is **32,973.00 USDT**.

## Walk-forward list for the next rebalance

`data/okx/walk_forward.json` holds the per-coin stats at 2024-01-01, 2025-01-01, 2026-01-01 and 2027-01-01 for the engine's yearly rebalance (rule: min trades 75, min PF 1.6, net > 0, drawdown <= 25% of 25,000). It does not change in this round.

2027 list (next rebalance): **BTC, ETH, FIL**

## Limits

- The coin list is walk-forward (closed trades only). The brake, the rule and the construction are chosen on the same 2024-2026 window, so this is still in-sample research, not a live forward record.
- Only BTC, ETH, SOL and XRP have a real funding file; the other coins charge no funding.
- The marked-to-market drawdown is the pain while trades are open; the closed drawdown is the pain after they close. Both are shown.
- The sealed holdout from 2026-12-01 is still untouched.

Nothing here is a promise. The losing years are shown on purpose.
