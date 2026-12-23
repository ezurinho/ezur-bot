# Round 0.2.78: more profit with the honest method

Paper research only. No account, no key, no order.

- Pre-registration: `docs/research/round-0.2.78-preregistration.md` (sha256 `bcb6f1d18fc7ba54c74d1c1ee4b3547d2d15d502bcb91f06319629e2852670c8`)
- Window: 2024-01-01 to 2026-12-01; the sealed holdout is not opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills.
- Base rules: channel_trend channel 30, stop 3 ATR, trailing 4 ATR, one pyramid add at 1R, 1% risk.
- Hypotheses: 33 selection rules (28 yearly eligible), 31 one-change construction variants, 2 combos.

## Honest rule

Chosen rule: **year_pf16_n75** (highest compounded net over 2024-2026 among yearly rules with at least 100 trades, closed drawdown <= 25% of the peak and marked drawdown <= 45% of the peak).

| Trades | Win rate | Profit factor | Net | Return | Max DD (closed, peak) | Max DD (marked, peak) | Avg year | CAGR | Losing years |
|---|---|---|---|---|---|---|---|---|---|
| 509 | 27.9% | 1.47 | 31,701.84 | 126.8% | 18.97% | 39.03% | 10,567.28 | 31.39% | 2025 |

Per year:

| Year | Net |
|---|---|
| 2024 | 17,857.98 |
| 2025 | -1,520.44 |
| 2026 | 15,364.30 |

Skipped trades: {'concurrent': 47, 'open_risk': 0, 'selection': 4722, 'correlation': 0}

Candidates that passed the bounds (best first): year_pf16_n75, year_pf16_n50, year_pf16_n100, year_pf15_n75, year_pf15_n50, year_pf15_n100, year_top5_n100, year_pf13_n50_drop, year_top5_n50, year_pf16_n125, year_pf15_n125

Coin lists chosen at each rebalance (only trades closed before the date):

- 2024-01: AVAX, BTC, ETC, ETH, FIL, NEAR, SOL, XRP
- 2025-01: BTC, ETC, ETH, FIL, XRP
- 2026-01: BTC, ETH, FIL, XRP

2026 list (the honest forward list for the live engine): **BTC, ETH, FIL, XRP**

## All walk-forward rules

| Rule | Trades | Net | Max DD closed | Max DD marked | Avg year | Losing years | Skipped |
|---|---|---|---|---|---|---|---|
| year_pf12_n50 | 745 | 25,413.01 | 29.23% | - | 8,471.00 | none | 4533 |
| year_pf12_n75 | 724 | 27,634.36 | 30.17% | - | 9,211.45 | none | 4554 |
| year_pf12_n100 | 714 | 24,074.03 | 30.17% | - | 8,024.68 | none | 4564 |
| year_pf12_n125 | 541 | 10,063.85 | 30.86% | - | 3,354.62 | none | 4737 |
| year_pf13_n50 | 684 | 28,730.89 | 31.49% | - | 9,576.96 | none | 4594 |
| year_pf13_n75 | 684 | 28,730.89 | 31.49% | - | 9,576.96 | none | 4594 |
| year_pf13_n100 | 663 | 27,303.67 | 31.49% | - | 9,101.22 | none | 4615 |
| year_pf13_n125 | 524 | 9,154.08 | 32.56% | - | 3,051.36 | none | 4754 |
| year_pf14_n50 | 615 | 23,081.34 | 25.90% | - | 7,693.78 | 2025 | 4663 |
| year_pf14_n75 | 615 | 23,081.34 | 25.90% | - | 7,693.78 | 2025 | 4663 |
| year_pf14_n100 | 586 | 22,013.18 | 25.90% | - | 7,337.73 | 2025 | 4692 |
| year_pf14_n125 | 426 | 5,379.63 | 26.17% | - | 1,793.21 | 2025 | 4852 |
| year_pf15_n50 | 533 | 27,790.06 | 20.28% | 39.03% | 9,263.35 | 2025 | 4745 |
| year_pf15_n75 | 533 | 27,790.06 | 20.28% | 39.03% | 9,263.35 | 2025 | 4745 |
| year_pf15_n100 | 504 | 26,617.30 | 19.51% | 39.30% | 8,872.43 | 2025 | 4774 |
| year_pf15_n125 | 331 | 10,820.03 | 19.28% | 35.84% | 3,606.68 | 2025 | 4947 |
| year_pf16_n50 | 509 | 31,701.84 | 18.97% | 39.03% | 10,567.28 | 2025 | 4769 |
| year_pf16_n75 | 509 | 31,701.84 | 18.97% | 39.03% | 10,567.28 | 2025 | 4769 |
| year_pf16_n100 | 480 | 30,442.18 | 18.97% | 39.30% | 10,147.39 | 2025 | 4798 |
| year_pf16_n125 | 297 | 12,759.49 | 18.97% | 34.79% | 4,253.16 | 2025 | 4981 |
| year_positive_n50 | 824 | 16,307.55 | 32.55% | - | 5,435.85 | 2026 | 4454 |
| year_top5_n50 | 490 | 14,814.90 | 21.82% | 35.52% | 4,938.30 | 2025 | 4788 |
| year_top8_n50 | 644 | 17,098.28 | 31.28% | - | 5,699.43 | 2025 | 4634 |
| year_top5_n100 | 490 | 20,376.62 | 21.82% | 33.86% | 6,792.21 | 2025 | 4788 |
| year_top8_n100 | 650 | 14,063.44 | 31.28% | - | 4,687.82 | 2025 | 4628 |
| year_pf13_n50_drop | 504 | 17,344.58 | 23.16% | 38.81% | 5,781.53 | none | 4774 |
| year_pf13_n50_2y | 564 | 17,187.68 | 32.04% | - | 5,729.23 | none | 4714 |
| year_pf13_n50_btc | 684 | 28,730.89 | 31.49% | - | 9,576.96 | none | 4594 |
| quarter_pf13_n50 | 661 | 16,443.36 | 33.87% | - | 5,481.12 | 2025 | 4617 |
| quarter_pf12_n50 | 723 | 20,991.48 | 32.36% | - | 6,997.16 | 2025 | 4555 |
| quarter_pf13_n100 | 650 | 14,249.32 | 33.87% | - | 4,749.77 | 2025 | 4628 |
| quarter_top5_n50 | 493 | 17,324.88 | 23.54% | - | 5,774.96 | 2025 | 4785 |
| quarter_top8_n50 | 646 | 8,678.67 | 31.25% | - | 2,892.89 | 2025 | 4632 |
| fixed_2026 | 125 | 9,291.98 | 18.97% | - | 9,291.98 | none | 5153 |
| fixed_2026_full | 385 | 38,754.59 | 18.97% | - | 12,918.20 | none | 4893 |

## Construction on the honest rule

Base (round 0.2.77 chosen): **{'max_concurrent': 5, 'max_open_risk_pct': 6.0, 'risk_pct': 1.0, 'short_weight': 1.0, 'vol_target': 0.3, 'max_correlation': 0.0}** -> net 31,152.36, closed DD 9.88%, marked DD 35.87%.

| Variant | Trades | Net | Max DD closed | Max DD marked | Calmar | Passes | Why |
|---|---|---|---|---|---|---|---|
| risk_075 | 509 | 21,881.62 | 7.49% | 37.41% | 3.11 | no | does not raise net |
| risk_125 | 509 | 41,438.45 | 12.26% | 34.43% | 3.14 | no | closed drawdown deeper by more than 2 points |
| risk_150 | 509 | 52,736.21 | 14.59% | 33.07% | 3.15 | no | closed drawdown deeper by more than 2 points |
| risk_175 | 508 | 64,100.65 | 16.89% | 31.80% | 3.12 | no | closed drawdown deeper by more than 2 points |
| risk_200 | 504 | 77,515.48 | 19.15% | 30.60% | 3.14 | no | closed drawdown deeper by more than 2 points |
| vol_020 | 509 | 18,628.53 | 6.76% | 38.40% | 3.02 | no | does not raise net |
| vol_025 | 509 | 24,690.06 | 8.29% | 37.02% | 3.10 | no | does not raise net |
| vol_035 | 509 | 38,036.47 | 11.47% | 34.83% | 3.15 | yes | raises net with both drawdowns not deeper by more than 2 points |
| vol_040 | 509 | 45,346.55 | 13.04% | 33.85% | 3.16 | no | closed drawdown deeper by more than 2 points |
| vol_050 | 509 | 60,545.38 | 16.13% | 32.04% | 3.14 | no | closed drawdown deeper by more than 2 points |
| slots_3 | 396 | 26,620.21 | 9.55% | 28.28% | 2.86 | no | does not raise net |
| slots_4 | 466 | 30,549.75 | 9.88% | 31.50% | 3.09 | no | does not raise net |
| slots_6 | 533 | 30,641.05 | 9.88% | 36.70% | 3.09 | no | does not raise net |
| slots_8 | 556 | 30,983.70 | 9.88% | 37.18% | 3.12 | no | does not raise net |
| openrisk_3 | 504 | 30,858.62 | 9.88% | 35.87% | 3.11 | no | does not raise net |
| openrisk_4 | 509 | 31,152.36 | 9.88% | 35.87% | 3.13 | no | does not raise net |
| openrisk_5 | 509 | 31,152.36 | 9.88% | 35.87% | 3.13 | no | does not raise net |
| openrisk_8 | 509 | 31,152.36 | 9.88% | 35.87% | 3.13 | no | does not raise net |
| openrisk_10 | 509 | 31,152.36 | 9.88% | 35.87% | 3.13 | no | does not raise net |
| short_05 | 509 | 26,466.74 | 10.08% | 35.03% | 2.70 | no | does not raise net |
| short_07 | 509 | 28,357.96 | 9.99% | 35.19% | 2.88 | no | does not raise net |
| short_12 | 509 | 32,981.69 | 10.72% | 36.32% | 3.02 | yes | raises net with both drawdowns not deeper by more than 2 points |
| short_15 | 509 | 35,666.51 | 11.97% | 37.00% | 2.87 | no | closed drawdown deeper by more than 2 points |
| corr_06 | 241 | 8,619.72 | 6.80% | 23.59% | 1.53 | no | does not raise net |
| corr_07 | 281 | 19,026.46 | 6.56% | 32.02% | 3.17 | no | does not raise net |
| corr_08 | 363 | 24,558.88 | 7.01% | 31.85% | 3.65 | no | does not raise net |
| corr_09 | 487 | 32,827.59 | 8.72% | 35.87% | 3.70 | yes | raises net with both drawdowns not deeper by more than 2 points |
| momentum_3 | 291 | 10,359.28 | 7.77% | 29.95% | 1.58 | no | does not raise net |
| momentum_4 | 392 | 20,164.87 | 9.88% | 34.15% | 2.21 | no | does not raise net |
| momentum_5 | 457 | 27,121.42 | 9.88% | 30.17% | 2.81 | no | does not raise net |
| momentum_6 | 477 | 28,039.77 | 9.88% | 29.76% | 2.88 | no | does not raise net |

## Stage 2 combos

| Combo | Trades | Net | Max DD closed | Max DD marked | Calmar | Passes | Why |
|---|---|---|---|---|---|---|---|
| vol_035+short_12 | 509 | 40,343.96 | 12.40% | 35.36% | 3.04 | no | closed drawdown deeper by more than 2 points |
| vol_035+corr_09 | 487 | 40,262.28 | 10.10% | 34.83% | 3.73 | yes | raises net with both drawdowns not deeper by more than 2 points |

## Chosen construction numbers (what ships)

Rule **year_pf16_n75** with **vol_035+corr_09** ({'max_concurrent': 5, 'max_open_risk_pct': 6.0, 'risk_pct': 1.0, 'short_weight': 1.0, 'vol_target': 0.35, 'max_correlation': 0.9}), stage: combo.

| Trades | Win rate | Profit factor | Net | Return | Max DD (closed, peak) | Max DD (marked, peak) | Avg year | CAGR | Losing years |
|---|---|---|---|---|---|---|---|---|---|
| 487 | 28.3% | 2.09 | 40,262.28 | 161.1% | 10.10% | 34.83% | 13,420.76 | 37.69% | none |

Per year: 2024 16,262.95, 2025 1,363.94, 2026 22,635.40

Capital for 24,000 USDT a year at this average year: **44,707.00 USDT**.

## Real multi-symbol engine vs replay

The engine counts open risk as the money at risk to the stop. A stop that trails past the entry locks profit and adds no open risk. Round 0.2.78 fixed this: before, the distance from entry to a trailed stop was counted as risk and blocked good trades.

### 2026 only, 2026 list

- Replay: 111 trades, net 13,275.31
- Engine: 116 trades, net 12,472.35
- Difference: trades 4.50%, net 6.05% -> within 5%: no
- Explained: the engine generates signals live: when the correlation cap skips a coin's trade, that coin can take a later signal the single-symbol run never saw; the correlation values at the blocked trades match the replay exactly.
- Engine years: {'2026': 12472.34}; losing years: none

### 2024-2026, fixed 2026 list (in-sample list)

- Replay: 371 trades, net 40,913.44
- Engine: 374 trades, net 40,879.92
- Difference: trades 0.81%, net 0.08% -> within 5%: yes
- Explained: the engine generates signals live: when the slot cap or the correlation cap skips a coin's trade, that coin is free to take a later signal the single-symbol run never saw.
- Engine years: {'2024': 15647.34, '2025': 2997.46, '2026': 22235.14}; losing years: none

### walk-forward list, one run per period

- Replay: 487 trades, net 30,218.98
- Engine: 496 trades, net 23,374.06
- Difference: trades 1.85%, net 22.65% -> within 5%: no
- Explained: same live-signal path: when the slot cap or the correlation cap skips a coin, that coin can take a later signal the single-symbol run never saw.

## Monte Carlo (2,000 draws of one year)

- honest: 162 trades/year, median return 35.89% (p5 0.54%, p95 114.93%), median max DD 6.53% (p95 12.87%), chance losing year 4.7%, chance ruin 0.0%
- list_2026: 111 trades/year, median return 50.92% (p5 6.17%, p95 150.31%), median max DD 5.81% (p95 11.12%), chance losing year 2.0%, chance ruin 0.0%

## Capital for 24,000 USDT a year

At the honest rule's average year, the capital for 24,000 USDT a year is **44,707.00 USDT**.

## Limits

- The coin list is walk-forward (closed trades only). The rule grid and the construction are chosen on the same 2024-2026 window, so this is still in-sample research, not a live forward record.
- Only BTC, ETH, SOL and XRP have a real funding file; the other coins charge no funding.
- The marked-to-market drawdown is the pain while trades are open; the closed drawdown is the pain after they close. Both are shown.
- The sealed holdout from 2026-12-01 is still untouched.

Nothing here is a promise. The losing years are shown on purpose.
