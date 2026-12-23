# Round 0.2.79: more profit with the honest method, round 2

Paper research only. No account, no key, no order.

- Pre-registration: `docs/research/round-0.2.79-preregistration.md` (sha256 `62b8dfbaf0eeda66714ab093d4f5f75b4a34d3408c9763320f2b6da51727d4f6`)
- Window: 2024-01-01 to 2026-12-01; the sealed holdout is not opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills.
- Base rules: channel_trend channel 30, stop 3 ATR, trailing 4 ATR, one pyramid add at 1R, 1% risk.
- Hypotheses: 42 selection rules (36 yearly eligible), 16 one-change construction variants, 8 combos.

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

Candidates that passed the bounds (best first): year_pf16_n75, year_pf16_n75_btc, year_pf16_n50, year_pf16_n100, year_pf15_n75, year_pf15_n50, year_pf15_n100, year_top5_n100, year_pf16_n75_top4, year_pf13_n50_drop, year_pf16_n75_top5, year_pf18_n75, year_pf16_n75_top6, year_top5_n50, year_pf17_n75, year_pf16_n125, year_pf15_n125, year_pf16_n75_2y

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
| year_pf17_n75 | 448 | 14,540.90 | 17.74% | 32.62% | 4,846.97 | 2025 | 4830 |
| year_pf18_n75 | 353 | 17,114.98 | 13.65% | 26.59% | 5,704.99 | none | 4925 |
| year_pf16_n75_top4 | 387 | 17,424.62 | 18.97% | 32.55% | 5,808.21 | none | 4891 |
| year_pf16_n75_top5 | 457 | 17,186.82 | 18.97% | 32.66% | 5,728.94 | 2025 | 4821 |
| year_pf16_n75_top6 | 482 | 14,831.62 | 18.97% | 33.75% | 4,943.88 | 2025 | 4796 |
| year_pf16_n75_btc | 509 | 31,701.84 | 18.97% | 39.03% | 10,567.28 | 2025 | 4769 |
| year_pf16_n75_2y | 326 | 8,883.43 | 24.57% | 42.29% | 4,441.72 | 2025 | 4952 |
| year_pf16_n75_recent | 0 | 0.00 | 0.00% | - | 0.00 | none | 5278 |
| quarter_pf16_n75 | 432 | 21,659.40 | 17.74% | - | 7,219.80 | none | 4846 |
| fixed_2026 | 125 | 9,291.98 | 18.97% | - | 9,291.98 | none | 5153 |
| fixed_2026_full | 385 | 38,754.59 | 18.97% | - | 12,918.20 | none | 4893 |

## Construction on the honest rule

Base (round 0.2.78 chosen): **{'max_concurrent': 5, 'max_open_risk_pct': 6.0, 'risk_pct': 1.0, 'short_weight': 1.0, 'vol_target': 0.35, 'max_correlation': 0.9}** -> net 40,262.28, closed DD 10.10%, marked DD 34.83%.

| Variant | Trades | Net | Max DD closed | Max DD marked | Calmar | Passes | Why |
|---|---|---|---|---|---|---|---|
| vol_036 | 487 | 41,805.83 | 10.38% | 34.63% | 3.73 | yes | raises net with both drawdowns not deeper by more than 2 points |
| vol_038 | 487 | 44,969.21 | 10.93% | 34.24% | 3.75 | yes | raises net with both drawdowns not deeper by more than 2 points |
| vol_040 | 487 | 48,225.54 | 11.47% | 33.85% | 3.76 | yes | raises net with both drawdowns not deeper by more than 2 points |
| vol_042 | 487 | 51,567.70 | 12.01% | 33.46% | 3.77 | yes | raises net with both drawdowns not deeper by more than 2 points |
| vol_044 | 487 | 54,983.36 | 12.55% | 33.10% | 3.77 | no | closed drawdown deeper by more than 2 points |
| risk_105 | 487 | 42,957.68 | 10.59% | 34.50% | 3.74 | yes | raises net with both drawdowns not deeper by more than 2 points |
| risk_110 | 487 | 45,721.96 | 11.06% | 34.17% | 3.75 | yes | raises net with both drawdowns not deeper by more than 2 points |
| risk_115 | 487 | 48,555.46 | 11.54% | 33.84% | 3.75 | yes | raises net with both drawdowns not deeper by more than 2 points |
| risk_120 | 487 | 51,458.46 | 12.01% | 33.52% | 3.76 | yes | raises net with both drawdowns not deeper by more than 2 points |
| risk_125 | 487 | 54,431.22 | 12.49% | 33.20% | 3.76 | no | closed drawdown deeper by more than 2 points |
| short_11 | 487 | 41,455.44 | 10.51% | 35.10% | 3.67 | yes | raises net with both drawdowns not deeper by more than 2 points |
| short_12 | 487 | 42,637.78 | 10.91% | 35.36% | 3.61 | yes | raises net with both drawdowns not deeper by more than 2 points |
| short_13 | 487 | 43,808.61 | 11.31% | 35.63% | 3.55 | yes | raises net with both drawdowns not deeper by more than 2 points |
| short_14 | 487 | 44,967.25 | 11.71% | 35.89% | 3.49 | yes | raises net with both drawdowns not deeper by more than 2 points |
| corr_085 | 426 | 29,831.91 | 11.12% | 34.88% | 2.69 | no | does not raise net |
| corr_095 | 509 | 38,036.47 | 11.47% | 34.83% | 3.15 | no | does not raise net |

## Stage 4 combos

| Combo | Trades | Net | Max DD closed | Max DD marked | Calmar | Passes | Why |
|---|---|---|---|---|---|---|---|
| vol_042+risk_120 | 487 | 66,524.04 | 14.26% | 31.97% | 3.79 | no | closed drawdown deeper by more than 2 points |
| vol_042+risk_115 | 487 | 62,632.20 | 13.70% | 32.33% | 3.79 | no | closed drawdown deeper by more than 2 points |
| vol_042+risk_110 | 487 | 58,842.35 | 13.14% | 32.70% | 3.78 | no | closed drawdown deeper by more than 2 points |
| vol_042+short_14 | 486 | 56,862.07 | 13.90% | 34.75% | 3.49 | no | closed drawdown deeper by more than 2 points |
| vol_042+short_13 | 486 | 55,414.75 | 13.43% | 34.43% | 3.55 | no | closed drawdown deeper by more than 2 points |
| vol_042+risk_105 | 487 | 55,154.28 | 12.58% | 33.08% | 3.77 | no | closed drawdown deeper by more than 2 points |
| vol_042+short_12 | 487 | 54,732.93 | 12.96% | 34.11% | 3.64 | no | closed drawdown deeper by more than 2 points |
| vol_042+short_11 | 487 | 53,160.28 | 12.49% | 33.79% | 3.70 | no | closed drawdown deeper by more than 2 points |

## Market regime filter (BTC 200-day SMA, tested)

| Filter | Construction | Trades | Net | Max DD closed | Max DD marked | Losing years |
|---|---|---|---|---|---|---|
| above_honest_default | 338 | 35,089.12 | 18.81% | 39.03% | none |
| above_base | 330 | 30,623.97 | 10.10% | 34.83% | none |
| below_short_honest_default | 449 | 32,756.36 | 18.82% | 39.03% | 2025 |
| below_short_base | 435 | 32,542.77 | 10.10% | 34.83% | none |

## Chosen construction numbers (what ships)

Rule **year_pf16_n75** with **vol_042** ({'max_concurrent': 5, 'max_open_risk_pct': 6.0, 'risk_pct': 1.0, 'short_weight': 1.0, 'vol_target': 0.42, 'max_correlation': 0.9}), stage: variant.

| Trades | Win rate | Profit factor | Net | Return | Max DD (closed, peak) | Max DD (marked, peak) | Avg year | CAGR | Losing years |
|---|---|---|---|---|---|---|---|---|---|
| 487 | 28.3% | 2.08 | 51,567.70 | 206.3% | 12.01% | 33.46% | 17,189.23 | 45.22% | none |

Per year: 2024 19,829.60, 2025 1,685.95, 2026 30,052.14

Capital for 24,000 USDT a year at this average year: **34,906.00 USDT**.

## Real multi-symbol engine vs replay

The engine counts open risk as the money at risk to the stop. A stop that trails past the entry locks profit and adds no open risk. Round 0.2.78 fixed this: before, the distance from entry to a trailed stop was counted as risk and blocked good trades.

### 2026 only, 2026 list

- Replay: 111 trades, net 16,151.66
- Engine: 116 trades, net 12,814.37
- Difference: trades 4.50%, net 20.66% -> within 5%: no
- Explained: the engine generates signals live: when the correlation cap skips a coin's trade, that coin can take a later signal the single-symbol run never saw; the correlation values at the blocked trades match the replay exactly.
- Engine years: {'2026': 12814.37}; losing years: none

### 2024-2026, fixed 2026 list (in-sample list)

- Replay: 371 trades, net 52,894.62
- Engine: 371 trades, net 50,139.13
- Difference: trades 0.00%, net 5.21% -> within 5%: no
- Explained: the engine generates signals live: when the slot cap or the correlation cap skips a coin's trade, that coin is free to take a later signal the single-symbol run never saw.
- Engine years: {'2024': 19595.98, '2025': 3584.63, '2026': 26958.42}; losing years: none

### walk-forward list, one run per period

- Replay: 487 trades, net 36,711.82
- Engine: 496 trades, net 25,958.36
- Difference: trades 1.85%, net 29.29% -> within 5%: no
- Explained: same live-signal path: when the slot cap or the correlation cap skips a coin, that coin can take a later signal the single-symbol run never saw.

## Monte Carlo (2,000 draws of one year)

- honest: 162 trades/year, median return 43.71% (p5 0.46%, p95 146.68%), median max DD 7.78% (p95 15.25%), chance losing year 4.8%, chance ruin 0.0%
- list_2026: 111 trades/year, median return 62.58% (p5 7.3%, p95 195.75%), median max DD 6.93% (p95 13.2%), chance losing year 2.1%, chance ruin 0.0%

## Capital for 24,000 USDT a year

At the honest rule's average year, the capital for 24,000 USDT a year is **34,906.00 USDT**.

## Walk-forward list for the next rebalance

`data/okx/walk_forward.json` holds the per-coin stats at 2024-01-01, 2025-01-01, 2026-01-01 and 2027-01-01 for the engine's yearly rebalance (rule: min trades 75, min PF 1.6, net > 0, drawdown <= 25% of 25,000).

2027 list (next rebalance): **BTC, ETH, FIL**

## Limits

- The coin list is walk-forward (closed trades only). The rule grid and the construction are chosen on the same 2024-2026 window, so this is still in-sample research, not a live forward record.
- Only BTC, ETH, SOL and XRP have a real funding file; the other coins charge no funding.
- The marked-to-market drawdown is the pain while trades are open; the closed drawdown is the pain after they close. Both are shown.
- The sealed holdout from 2026-12-01 is still untouched.

Nothing here is a promise. The losing years are shown on purpose.
