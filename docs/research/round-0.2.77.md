# Round 0.2.77: honest coin list and the real multi-symbol engine

Paper research only. No account, no key, no order.

- Pre-registration: `docs/research/round-0.2.77-preregistration.md` (sha256 `df2378dac9761485d0e9265645cdc8bac4252a33fa3f602ee30dc02ea9ed78b3`)
- Window: 2024-01-01 to 2026-12-01; the sealed holdout is not opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills.
- Base rules: channel_trend channel 30, stop 3 ATR, trailing 4 ATR, one pyramid add at 1R, 1% risk.

## Honest rule

Chosen rule: **year_pf15_n100** (highest compounded net over 2024-2026 with at least 100 trades and max drawdown <= 25% of the peak).

| Trades | Win rate | Profit factor | Net | Return | Max DD (peak) | Avg year | CAGR | Losing years |
|---|---|---|---|---|---|---|---|---|
| 504 | 27.6% | 1.40 | 26,617.30 | 106.5% | 19.51% | 8,872.43 | 27.34% | 2025 |

Per year:

| Year | Net |
|---|---|
| 2024 | 16,458.26 |
| 2025 | -3,538.08 |
| 2026 | 13,697.12 |

Skipped trades: {'concurrent': 19, 'open_risk': 0, 'selection': 4755, 'correlation': 0}

Coin lists chosen at each rebalance (only trades closed before the date):

- 2024-01: AVAX, BTC, ETC, ETH, SOL, XRP
- 2025-01: BTC, ETC, ETH, FIL, NEAR, XRP
- 2026-01: BTC, ETH, FIL, XRP

2026 list (the honest forward list for the live engine): **BTC, ETH, FIL, XRP**

## All walk-forward rules

| Rule | Trades | Net | Max DD (peak) | Avg year | Losing years | Skipped |
|---|---|---|---|---|---|---|
| year_pf13_n100 | 663 | 27,303.67 | 31.49% | 9,101.22 | none | 4615 |
| year_pf12_n100 | 714 | 24,074.03 | 30.17% | 8,024.68 | none | 4564 |
| year_pf15_n100 | 504 | 26,617.30 | 19.51% | 8,872.43 | 2025 | 4774 |
| year_pf13_n50 | 684 | 28,730.89 | 31.49% | 9,576.96 | none | 4594 |
| year_pf13_n30 | 694 | 33,124.29 | 31.49% | 11,041.43 | none | 4584 |
| year_pf13_n20 | 694 | 33,124.29 | 31.49% | 11,041.43 | none | 4584 |
| year_positive_n50 | 824 | 16,307.55 | 32.55% | 5,435.85 | 2026 | 4454 |
| year_top5_n50 | 490 | 14,814.90 | 21.82% | 4,938.30 | 2025 | 4788 |
| year_top8_n50 | 644 | 17,098.28 | 31.28% | 5,699.43 | 2025 | 4634 |
| year_top5_n100 | 490 | 20,376.62 | 21.82% | 6,792.21 | 2025 | 4788 |
| year_top8_n100 | 650 | 14,063.44 | 31.28% | 4,687.82 | 2025 | 4628 |
| year_pf13_n50_btc | 684 | 28,730.89 | 31.49% | 9,576.96 | none | 4594 |
| year_pf13_n50_drop | 504 | 17,344.58 | 23.16% | 5,781.53 | none | 4774 |
| year_pf13_n50_2y | 564 | 17,187.68 | 32.04% | 5,729.23 | none | 4714 |
| quarter_pf13_n50 | 661 | 16,443.36 | 33.87% | 5,481.12 | 2025 | 4617 |
| quarter_pf12_n50 | 723 | 20,991.48 | 32.36% | 6,997.16 | 2025 | 4555 |
| quarter_pf13_n100 | 650 | 14,249.32 | 33.87% | 4,749.77 | 2025 | 4628 |
| quarter_top5_n50 | 493 | 17,324.88 | 23.54% | 5,774.96 | 2025 | 4785 |
| quarter_top8_n50 | 646 | 8,678.67 | 31.25% | 2,892.89 | 2025 | 4632 |
| fixed_2026 | 216 | 2,525.26 | 31.42% | 2,525.26 | none | 5062 |
| fixed_2026_full | 667 | 32,431.52 | 33.35% | 10,810.51 | none | 4611 |
| year_pf13_n50_vol20 | 684 | 17,721.76 | 12.20% | 5,907.25 | none | 4594 |
| year_pf13_n50_vol30 | 684 | 29,680.63 | 17.56% | 9,893.54 | none | 4594 |
| year_pf13_n50_slots3 | 472 | 30,633.44 | 24.16% | 10,211.15 | none | 4806 |
| year_pf13_n50_slots8 | 709 | 29,706.07 | 32.28% | 9,902.02 | none | 4569 |
| year_pf13_n50_r05 | 684 | 14,560.66 | 17.14% | 4,853.55 | none | 4594 |
| year_pf13_n50_r15 | 511 | 52,634.02 | 33.47% | 17,544.67 | none | 4767 |
| year_pf13_n50_short07 | 684 | 31,744.24 | 29.68% | 10,581.41 | none | 4594 |
| year_pf13_n50_corr | 514 | 31,466.49 | 22.09% | 10,488.83 | none | 4764 |
| year_pf13_n50_btc_core | 490 | 14,814.90 | 21.82% | 4,938.30 | 2025 | 4788 |
| year_pf13_n50_momentum | 485 | 15,603.32 | 25.05% | 5,201.11 | 2025 | 4793 |

## Construction on the honest rule

Default: 5 slots, 6% open risk, 1% risk. Chosen: **year_pf13_n50_vol30** ({'max_concurrent': 5, 'max_open_risk_pct': 6.0, 'risk_pct': 1.0, 'short_weight': 1.0, 'vol_target': 0.3, 'max_correlation': 0.0}).

| Variant | Trades | Net | Max DD (peak) | Calmar | Passes | Why |
|---|---|---|---|---|---|---|
| year_pf13_n50_vol20 | 504 | 17,455.04 | 6.76% | 2.86 | no | does not raise net or deepens drawdown by more than 2 points |
| year_pf13_n50_vol30 | 504 | 29,430.70 | 9.88% | 3.00 | yes | raises net with drawdown not deeper by more than 2 points |
| year_pf13_n50_slots3 | 394 | 28,541.39 | 17.57% | 1.65 | yes | raises net with drawdown not deeper by more than 2 points |
| year_pf13_n50_slots8 | 512 | 25,970.66 | 19.53% | 1.37 | no | does not raise net or deepens drawdown by more than 2 points |
| year_pf13_n50_r05 | 504 | 13,151.67 | 10.04% | 1.51 | no | does not raise net or deepens drawdown by more than 2 points |
| year_pf13_n50_r15 | 439 | 41,630.92 | 29.39% | 1.31 | no | does not raise net or deepens drawdown by more than 2 points |
| year_pf13_n50_short07 | 504 | 26,049.53 | 18.47% | 1.46 | no | does not raise net or deepens drawdown by more than 2 points |
| year_pf13_n50_corr | 349 | 22,391.75 | 16.09% | 1.48 | no | does not raise net or deepens drawdown by more than 2 points |
| year_pf13_n50_btc_core | 457 | 23,079.87 | 18.97% | 1.28 | no | does not raise net or deepens drawdown by more than 2 points |
| year_pf13_n50_momentum | 458 | 32,491.16 | 18.97% | 1.69 | yes | raises net with drawdown not deeper by more than 2 points |

## Chosen construction numbers (what ships)

Rule **year_pf15_n100** with **year_pf13_n50_vol30** ({'max_concurrent': 5, 'max_open_risk_pct': 6.0, 'risk_pct': 1.0, 'short_weight': 1.0, 'vol_target': 0.3, 'max_correlation': 0.0}).

| Trades | Win rate | Profit factor | Net | Return | Max DD (closed, peak) | Max DD (marked, peak) | Avg year | CAGR | Losing years |
|---|---|---|---|---|---|---|---|---|---|
| 504 | 27.6% | 1.91 | 29,430.70 | 117.7% | 9.88% | 36.33% | 9,810.23 | 29.61% | none |

Per year: 2024 13,130.92, 2025 196.20, 2026 16,103.58

Capital for 24,000 USDT a year at this average year: **61,161.00 USDT**.

## Real multi-symbol engine vs replay

### 2026 only, 2026 list

- Replay: 125 trades, net 10,598.76
- Engine: 123 trades, net 10,576.43
- Difference: trades 1.60%, net 0.21% -> within 5%: yes
- Engine years: {'2026': 10576.43}; losing years: none

### 2024-2026, fixed 2026 list (in-sample list)

- Replay: 385 trades, net 32,134.04
- Engine: 373 trades, net 29,517.90
- Difference: trades 3.12%, net 8.14% -> within 5%: no
- Explained: the engine generates signals live: when the 5-slot cap skips a coin's trade, that coin is free to take a later signal the single-symbol run never saw; the 2026-only run, where the cap did not bind, matches within 0.21%.
- Engine years: {'2024': 11077.39, '2025': 2159.16, '2026': 16281.25}; losing years: none

### walk-forward list, one run per period

- Replay: 504 trades, net 23,709.25
- Engine: 499 trades, net 19,317.03
- Difference: trades 0.99%, net 18.53% -> within 5%: no
- Explained: same live-signal path: in 2024 the cap skipped ETH on 2024-11-06, ETH took the 2024-11-11 signal instead (a trade the single-symbol run never saw) and that slot blocked XRP's 34.8R trade on 2024-11-12; 2025 and 2026 match closely.

## Monte Carlo (2,000 draws of one year)

- honest: 168 trades/year, median return 30.35% (p5 -11.9%, p95 127.14%), median max DD 13.12% (p95 23.97%), chance losing year 14.6%, chance ruin 0.0%
- list_2026: 125 trades/year, median return 39.2% (p5 4.28%, p95 120.76%), median max DD 5.75% (p95 10.44%), chance losing year 2.5%, chance ruin 0.0%

## Capital for 24,000 USDT a year

At the honest rule's average year, the capital for 24,000 USDT a year is **67,625.00 USDT**.

Nothing here is a promise. The losing years are shown on purpose.
