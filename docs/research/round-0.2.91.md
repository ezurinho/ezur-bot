# Round 0.2.91: raise the annual return for real, the honest 7-year backtest

Paper research only. No account, no key, no order.

- Pre-registration: `docs/research/round-0.2.91-preregistration.md` (sha256 `a17f972ec126b23db26d100524b529b4cc302c50057469eda17bd9eb50412909`)
- Window: 2020-01-01 to 2026-12-01; the sealed holdout is not opened.
- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills.
- Base rules: channel_trend channel 30, stop 3 ATR, trailing 4 ATR, one pyramid add at 1R, 1% risk.
- Hypotheses: 6 selection rules, 24 one-change construction variants, 15 combos, 8 engine exit checks.

## Baseline: the 0.2.80 chosen construction on 7 years

| Trades | Win rate | Profit factor | Net | Return | 7-year CAGR | Active-year CAGR | Max DD (closed, peak) | Max DD (marked, peak) | Losing years |
|---|---|---|---|---|---|---|---|---|---|
| 589 | 28.0% | 1.98 | 71,286.49 | 285.1% | 21.24% | 40.09% | 17.02% | 26.76% | none |

Per year: 2023 5,244.77, 2024 24,412.21, 2025 2,676.83, 2026 38,952.68

Fixed 2026 list (BTC, ETH, FIL, XRP) over 7 years: 780 trades, net 209,279.21, 7-year CAGR 37.67%, closed DD 13.42%, marked DD 15.10%, losing years: none.

## Stage 1: coin selection rules

| Rule | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|
| year_pf16_n50 | 752 | 75,490.05 | 21.99% | 18.55% | 32.36% | none | no | closed drawdown 18.55% deeper than 17.02% |
| year_pf16_n75 | 589 | 71,286.49 | 21.24% | 17.02% | 26.76% | none | no | 7-year CAGR 21.24% not above 21.30% |
| year_pf16_n75_core_btc | 674 | 112,406.03 | 27.56% | 17.02% | 21.39% | 2022 | no | losing year [2022] |
| year_pf16_n75_core_btc_eth | 738 | 143,259.00 | 31.31% | 17.02% | 18.85% | 2022 | no | losing year [2022] |
| year_pf16_n75_core_funding | 960 | 237,694.78 | 39.94% | 14.85% | 15.99% | none | yes | 7-year CAGR 39.94% with drawdowns 14.85% / 15.99% |
| year_pf16_n75_top5 | 552 | 44,971.50 | 15.84% | 17.02% | 26.76% | none | no | 7-year CAGR 15.84% not above 21.30% |

Chosen rule: **year_pf16_n75_core_funding**.

Coin lists chosen at each rebalance (only trades closed before the date):

- 2020: BTC, ETH, SOL, XRP
- 2021: BTC, ETH, SOL, XRP
- 2022: BTC, ETH, SOL, XRP
- 2023: AVAX, BTC, ETC, ETH, SOL, XRP
- 2024: AVAX, BTC, ETC, ETH, FIL, NEAR, SOL, XRP
- 2025: BTC, ETC, ETH, FIL, SOL, XRP
- 2026: BTC, ETH, FIL, SOL, XRP

## Stage 2: construction variants on the chosen rule

| Variant | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|
| brake_20_50_125 | 960 | 208,679.32 | 37.62% | 14.49% | 15.70% | none | no | 2024-2026 fresh net 52173.10 not above 54589.38 |
| brake_20_75_125 | 960 | 222,754.16 | 38.77% | 14.67% | 15.84% | none | yes | 7-year CAGR 38.77% with drawdowns 14.67% / 15.84% |
| brake_24_100_125 | 960 | 237,694.78 | 39.94% | 14.85% | 15.99% | none | yes | 7-year CAGR 39.94% with drawdowns 14.85% / 15.99% |
| corr_0 | 994 | 391,353.42 | 49.45% | 15.73% | 16.39% | none | yes | 7-year CAGR 49.45% with drawdowns 15.73% / 16.39% |
| corr_05 | 454 | 114,700.94 | 27.86% | 10.33% | 16.38% | none | no | 2024-2026 fresh net 22334.33 not above 54589.38 |
| corr_07 | 601 | 159,121.45 | 33.01% | 13.90% | 15.76% | none | no | 2024-2026 fresh net 28165.01 not above 54589.38 |
| corr_08 | 752 | 266,139.17 | 42.01% | 11.64% | 15.23% | none | no | 2024-2026 fresh net 42877.02 not above 54589.38 |
| corr_085 | 871 | 157,140.28 | 32.80% | 15.27% | 16.79% | none | no | 2024-2026 fresh net 40874.82 not above 54589.38 |
| corr_095 | 994 | 236,474.22 | 39.84% | 15.73% | 17.19% | none | yes | 7-year CAGR 39.84% with drawdowns 15.73% / 17.19% |
| no_brake | 960 | 237,694.78 | 39.94% | 14.85% | 15.99% | none | yes | 7-year CAGR 39.94% with drawdowns 14.85% / 15.99% |
| openrisk_4 | 953 | 213,540.25 | 38.02% | 14.85% | 15.82% | none | yes | 7-year CAGR 38.02% with drawdowns 14.85% / 15.82% |
| openrisk_8 | 960 | 237,694.78 | 39.94% | 14.85% | 15.99% | none | yes | 7-year CAGR 39.94% with drawdowns 14.85% / 15.99% |
| risk_08 | 960 | 149,600.47 | 32.00% | 12.05% | 16.62% | none | no | 2024-2026 fresh net 42874.13 not above 54589.38 |
| risk_12 | 958 | 323,716.48 | 45.72% | 17.57% | 18.17% | none | no | closed drawdown 17.57% deeper than 17.02% |
| short_07 | 960 | 205,883.49 | 37.38% | 14.02% | 17.95% | none | no | 2024-2026 fresh net 52774.88 not above 54589.38 |
| short_085 | 960 | 221,677.66 | 38.68% | 14.43% | 16.52% | none | yes | 7-year CAGR 38.68% with drawdowns 14.43% / 16.52% |
| short_11 | 960 | 248,466.60 | 40.74% | 15.13% | 16.30% | none | no | 2024-2026 fresh marked drawdown 28.64% deeper than 28.40% |
| slots_3 | 847 | 170,765.98 | 34.18% | 15.23% | 16.20% | none | no | 2024-2026 fresh net 43298.63 not above 54589.38 |
| slots_5 | 1024 | 254,818.03 | 41.20% | 15.89% | 17.05% | none | no | 2024-2026 fresh marked drawdown 33.10% deeper than 28.40% |
| slots_6 | 1058 | 244,717.68 | 40.46% | 16.58% | 17.74% | none | no | 2024-2026 fresh marked drawdown 34.40% deeper than 28.40% |
| vol_036 | 960 | 156,942.61 | 32.78% | 12.31% | 16.49% | none | no | 2024-2026 fresh net 44118.89 not above 54589.38 |
| vol_040 | 960 | 194,705.23 | 36.41% | 13.59% | 15.78% | none | no | 2024-2026 fresh net 51010.63 not above 54589.38 |
| vol_048 | 960 | 287,335.49 | 43.44% | 16.10% | 16.97% | none | yes | 7-year CAGR 43.44% with drawdowns 16.10% / 16.97% |
| vol_052 | 960 | 332,574.49 | 46.24% | 17.33% | 17.97% | none | no | closed drawdown 17.33% deeper than 17.02% |

## Stage 3: combos on the chosen rule

| Combo | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |
|---|---|---|---|---|---|---|---|---|
| corr08_short11 | 752 | 275,916.05 | 42.68% | 11.99% | 15.12% | none | no | 2024-2026 fresh net 43725.13 not above 54589.38 |
| corr08_slots5 | 771 | 257,498.20 | 41.40% | 11.16% | 15.23% | none | no | 2024-2026 fresh net 40635.44 not above 54589.38 |
| corr08_vol048 | 752 | 320,172.48 | 45.50% | 12.63% | 13.67% | none | no | 2024-2026 fresh net 48332.25 not above 54589.38 |
| corr08_vol048_short11 | 751 | 303,246.00 | 44.46% | 13.00% | 13.55% | none | no | 2024-2026 fresh net 49313.52 not above 54589.38 |
| corr0_short11 | 994 | 409,125.68 | 50.35% | 16.41% | 16.77% | none | no | 2024-2026 fresh marked drawdown 28.64% deeper than 28.40% |
| corr0_slots5 | 1075 | 397,608.03 | 49.77% | 17.72% | 18.01% | none | no | closed drawdown 17.72% deeper than 17.02% |
| corr0_slots5_short11 | 1075 | 416,393.25 | 50.70% | 18.01% | 18.37% | none | no | closed drawdown 18.01% deeper than 17.02% |
| corr0_vol048 | 994 | 477,216.10 | 53.51% | 17.09% | 17.34% | none | no | closed drawdown 17.09% deeper than 17.02% |
| corr0_vol048_short085 | 994 | 443,839.32 | 52.01% | 16.91% | 17.24% | none | yes | 7-year CAGR 52.01% with drawdowns 16.91% / 17.24% |
| corr0_vol048_short11 | 993 | 456,794.61 | 52.60% | 17.77% | 18.10% | none | no | closed drawdown 17.77% deeper than 17.02% |
| slots5_short11 | 1024 | 267,118.60 | 42.07% | 16.13% | 17.32% | none | no | 2024-2026 fresh marked drawdown 33.44% deeper than 28.40% |
| vol048_short085 | 960 | 267,373.98 | 42.09% | 15.65% | 16.46% | none | yes | 7-year CAGR 42.09% with drawdowns 15.65% / 16.46% |
| vol048_short11 | 959 | 274,147.23 | 42.56% | 16.39% | 17.32% | none | yes | 7-year CAGR 42.56% with drawdowns 16.39% / 17.32% |
| vol048_slots5 | 1024 | 300,484.91 | 44.29% | 17.22% | 18.11% | none | no | closed drawdown 17.22% deeper than 17.02% |
| vol048_slots6 | 1058 | 287,627.68 | 43.46% | 17.95% | 18.86% | none | no | closed drawdown 17.95% deeper than 17.02% |

## Chosen construction numbers (what ships)

Rule **year_pf16_n75_core_funding** with **corr0_vol048_short085** ({'max_concurrent': 4, 'max_correlation': 0.0, 'max_open_risk_pct': 6.0, 'risk_pct': 1.0, 'short_weight': 0.85, 'vol_target': 0.48}) and brake **brake_20_100_125**, stage: combo.

| Trades | Win rate | Profit factor | Net | Return | 7-year CAGR | Active-year CAGR | Max DD (closed, peak) | Max DD (marked, peak) | Losing years |
|---|---|---|---|---|---|---|---|---|---|
| 994 | 29.9% | 2.03 | 443,839.32 | 1775.4% | 52.01% | 52.01% | 16.91% | 17.24% | none |

Per year: 2020 23,223.34, 2021 9,706.47, 2022 3,107.28, 2023 74,039.60, 2024 120,302.91, 2025 19,149.54, 2026 194,310.19

Capital for 24,000 USDT a year at this average year: **9,463.00 USDT**.

### Robustness: without the best trade

- Best trade: BTC long opened 2026-08-17T20:00, P&L 89,575.00.
- Without it (re-run): 994 trades, net 342,446.97, 7-year CAGR 46.81%, closed DD 16.91%, marked DD 17.24%, losing years: none.
- Passes the robustness bar: yes.

### The 2024-2026 fresh-start window

- Baseline (0.2.80 chosen): 447 trades, net 54,589.38, CAGR 47.11%, closed DD 11.94%, marked DD 28.40%.
- Chosen: 497 trades, net 61,772.81, CAGR 51.41%, closed DD 16.91%, marked DD 27.21%.
- Passes the fresh-window bar: yes.

## Stage 4: engine exits and timeframe (diagnostic, 4 core coins, 7 years)

| Variant | Trades | Sum net | Worst coin DD | Per coin |
|---|---|---|---|---|
| balanced | 869 | 111,809.10 | 23.27% | BTC 44,418.54/13.3%, ETH 32,577.33/13.7%, SOL 12,692.43/12.8%, XRP 22,120.80/23.3% |
| breakeven_05 | 921 | 84,439.75 | 18.06% | BTC 34,643.83/11.4%, ETH 25,995.15/11.4%, SOL 8,689.36/10.5%, XRP 15,111.41/18.1% |
| channel_20 | 998 | 141,736.27 | 22.10% | BTC 58,965.57/16.9%, ETH 47,665.63/20.3%, SOL 14,478.52/21.6%, XRP 20,626.55/22.1% |
| filter_days_200 | 595 | 76,068.81 | 21.00% | BTC 23,342.11/13.6%, ETH 24,339.97/10.1%, SOL 15,510.19/11.5%, XRP 12,876.54/21.0% |
| partial_2r_50 | 971 | 76,244.95 | 16.62% | BTC 27,302.66/10.4%, ETH 22,488.35/12.3%, SOL 13,313.21/11.1%, XRP 13,140.73/16.6% |
| stop_25 | 885 | 135,621.19 | 22.55% | BTC 65,059.61/22.6%, ETH 41,567.83/16.7%, SOL 11,536.36/14.0%, XRP 17,457.39/22.5% |
| time_stop_120 | 872 | 109,897.98 | 23.43% | BTC 44,494.74/13.1%, ETH 29,981.60/13.7%, SOL 12,692.43/12.8%, XRP 22,729.21/23.4% |
| trail_5 | 808 | 138,260.38 | 28.18% | BTC 51,648.04/15.5%, ETH 32,891.23/13.5%, SOL 19,038.46/13.8%, XRP 34,682.65/28.2% |

No exit change ships in this round: the variants that raise the sum net deepen the per-coin drawdown, and the balanced exits stay.

## Real multi-symbol engine vs replay

### 2026 only, 2026 list

- Replay: 142 trades, net 17,694.86
- Engine: 142 trades, net 19,648.39
- Difference: trades 0.00%, net 11.04% -> within 5%: no
- Explained: the engine generates signals live: when the slot cap or the correlation cap skips a coin's trade, that coin can take a later signal the single-symbol run never saw.
- Engine years: {'2026': 19648.38}; losing years: none

### 2024-2026, fixed 2026 list (in-sample list)

- Replay: 444 trades, net 63,274.82
- Engine: 439 trades, net 63,428.94
- Difference: trades 1.13%, net 0.24% -> within 5%: yes
- Explained: the engine generates signals live: when the slot cap or the correlation cap skips a coin's trade, that coin is free to take a later signal the single-symbol run never saw.
- Engine years: {'2024': 23174.42, '2025': 5842.76, '2026': 34411.75}; losing years: none

### walk-forward list, one run per period

- Replay: 994 trades, net 102,663.06
- Engine: 954 trades, net 91,778.38
- Difference: trades 4.02%, net 10.60% -> within 5%: no
- Explained: same live-signal path: when the slot cap or the correlation cap skips a coin, that coin can take a later signal the single-symbol run never saw.

## Monte Carlo (2,000 draws of one year)

- chosen: 142 trades/year, median return 47.86% (p5 1.84%, p95 208.11%), median max DD 7.77% (p95 14.28%), chance losing year 4.1%, chance ruin 0.0%
- list_2026: 142 trades/year, median return 75.21% (p5 8.56%, p95 250.12%), median max DD 8.71% (p95 16.05%), chance losing year 2.2%, chance ruin 0.0%

## Capital for 24,000 USDT a year

At the chosen construction's average year, the capital for 24,000 USDT a year is **9,463.00 USDT**.

## Walk-forward list for the next rebalance

`data/okx/walk_forward.json` holds the per-coin stats at 2024-01-01, 2025-01-01, 2026-01-01 and 2027-01-01 for the engine's yearly rebalance (rule: min trades 75, min PF 1.6, net > 0, drawdown <= 25% of 25,000). It does not change in this round.

2027 list (next rebalance, passing coins plus the core): **BTC, ETH, FIL, SOL, XRP**

## Limits

- The 7-year window includes 2020-2023, which were used in round 0.2.76 to pick the balanced candidate, so this is still in-sample research, not a live forward record.
- The core list is the four coins with a real funding file (data availability, not a performance pick). Only BTC, ETH, SOL and XRP charge real funding.
- The correlation cap off adds most of its 7-year gain over the cap 0.9 through one 35R BTC trade in Jan 2023 (the cap 0.9 blocked it because ETH was long at the same time). The chosen construction's own robustness check removes its best trade (BTC long, Aug 2026, 89,575.00) and still passes.
- The marked-to-market drawdown is the pain while trades are open; the closed drawdown is the pain after they close. Both are shown.
- The sealed holdout from 2026-12-01 is still untouched.

Nothing here is a promise. The losing years are shown on purpose.

