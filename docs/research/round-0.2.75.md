# Research note - round 0.2.75 (2026-12-23)

Question: what raises the annual profit of the shipped 4h BTC profile, and by
how much? The eleven ideas from the Captain and esteban are tested one by one,
then together.

Pre-registration: `docs/research/round-0.2.75-preregistration.md`, SHA-256
`eff0d1a0dee44feca0e8b02c5a39a2c3c6fdc057771d60b6c2fb4a2719ceba15`, written
before the first run. Script: `tools/run_round275_research.py`, SHA-256
`42eb712c4de74a14d30fab961cdcd1faa534cf93578ed5faf73440befd3f0de4`, 85 runs,
0 errors. Raw report: `docs/research/round-0.2.75-report.json`, SHA-256
`5826fa68c7e90986b3717841c350d57605973dd5c1ab631fd695bdb966e7cb77`.
Funding file: `data/funding/BTCUSDT_funding_binance.csv`, SHA-256
`0cb0e8f87796d53b381808fb173eb635e89d67c35c25487b7b0d356b8db097c3`.
Contract specs: `data/okx/contract_specs.json`, SHA-256
`0b753f213fd71395a7883e84749ba7a7613a5abed616eb7b9e609bb6cb4708ac`.
Paper research only: no account, no key, no order.

## What is forward and what is historical

- **Live forward paper trades: 0.** Nothing here is a live forward result.
- **Historical**: OKX public 4h candles for 11 symbols (spot USDT pairs in
  `data/okx/{SYMBOL}_4h.csv`), 2020-01-01 to 2026-12-01 UTC. Every run ends at
  2026-12-01. The annual backtest card uses the bundled swap file
  `data/okx/BTC-USDT-SWAP_4h.csv` for BTC, so its numbers differ a little
  (117 trades, PF 1.93, +7,745 USDT, max drawdown 6.7%, losing 2022 and 2025).
- **Sealed holdout 2026-12-01..2027-05-31**: never opened.
- **Costs**: 5 bps taker fee per side, explicit commission 0, one tick of
  slippage, next-open fills, 25,000 USDT start, real OKX contract sizes
  (ct_val, tick, lot) from `data/okx/contract_specs.json`.
- **Funding**: real Binance BTCUSDT funding payments for BTC (2020-01 to
  2026-11). The alt runs have no funding file and charge no funding; the
  report says so.
- **Base profile**: `channel_trend` channel 30, stop 3 ATR, target 6R, filter
  200 bars, ADX 14/25, break-even 1R, 0.5% risk, funding CSV with a 3 bps
  filter. This is the shipped default profile.

## Deviation from pre-registration

The pre-registration said the Monte Carlo would bootstrap the balanced
candidate's R multiples at 1% risk. That basis understated the real return:
the R multiple is measured against the total risk of the position including
the pyramid add (about 2% of equity on a pyramid trade, not 1%), so
compounding R x 1% gave a median year of -0.68% while the same backtest made
an average year of +16.41% (CAGR 15.45%). The report now bootstraps the
actual per-trade return on equity (`pnl_net` over the equity before the
trade), which carries the real size, the pyramid add, fees and funding. The
pre-registered R-multiple result is kept here for the record: median -0.68%,
p5 -10.37%, p95 +18.92%, chance losing year 53.4%, max drawdown median 6.4%.
The corrected result is in the Monte Carlo section below.

## 1. 200-day trend filter (`filter_days`)

| Candidate | Trades | Win % | PF | Net USDT | Return % | Max DD USDT | Max DD % | Avg year | CAGR % | Losing years |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base | 115 | 28.7 | 2.06 | +8,748 | +35.0 | 1,104 | 4.4 | +1,250 | 4.4 | 2022 |
| filter_days_100 | 107 | 25.2 | 1.94 | +7,431 | +29.7 | 1,201 | 4.8 | +1,062 | 3.8 | 2022 |
| filter_days_200 | 92 | 19.6 | 1.93 | +6,240 | +25.0 | 1,751 | 7.0 | +891 | 3.2 | 2023, 2025 |
| filter_days_200_slope20 | 83 | 18.1 | 1.74 | +4,640 | +18.6 | 1,280 | 5.1 | +663 | 2.5 | 2021, 2023, 2025 |

The 200-day filter does not help. It cuts trades, profit and PF, and it makes
the drawdown deeper (7.0% against 4.4%). The 100-day filter also loses to the
base.

## 2. Trailing stop instead of the fixed target

| Candidate | Trades | Win % | PF | Net USDT | Return % | Max DD USDT | Max DD % | Avg year | CAGR % | Losing years |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base (fixed 6R) | 115 | 28.7 | 2.06 | +8,748 | +35.0 | 1,104 | 4.4 | +1,250 | 4.4 | 2022 |
| trail_atr_2 | 310 | 33.6 | 1.16 | +1,454 | +5.8 | 966 | 3.9 | +208 | 0.8 | 2021, 2022 |
| trail_atr_3 | 236 | 39.8 | 1.84 | +8,485 | +33.9 | 1,092 | 4.4 | +1,212 | 4.3 | 2021 |
| **trail_atr_4** | 214 | 35.5 | 1.99 | **+11,593** | **+46.4** | **880** | **3.5** | **+1,656** | **5.6** | none |
| trail_atr_5 | 203 | 34.0 | 1.96 | +12,529 | +50.1 | 968 | 3.9 | +1,790 | 6.0 | 2022 |
| trail_r_1_1 | 216 | 50.0 | 1.13 | +1,681 | +6.7 | 1,604 | 6.4 | +240 | 0.9 | 2026 |
| trail_r_2_1 | 192 | 34.9 | 1.17 | +2,082 | +8.3 | 1,747 | 7.0 | +297 | 1.1 | 2022, 2025, 2026 |
| rr10_trail3 | 239 | 39.8 | 1.83 | +8,625 | +34.5 | 1,053 | 4.2 | +1,232 | 4.3 | 2021 |

A 4 ATR trailing stop at the same 0.5% risk raises the net from +8,748 to
+11,593 USDT (+2,845, +32.5%) and cuts the max drawdown from 1,104 to 880
USDT (4.4% to 3.5%). It is the only trailing variant with no losing year. A 5
ATR trailing stop makes a little more (+12,529) but has a losing year (2022).
The R-based trailing rules (`trail_after_r`) do not help.

## 3. More risk, with and without the pyramid add

| Candidate | Trades | Win % | PF | Net USDT | Return % | Max DD USDT | Max DD % | Avg year | CAGR % | Losing years |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base_r05 | 115 | 28.7 | 2.06 | +8,748 | +35.0 | 1,104 | 4.4 | +1,250 | 4.4 | 2022 |
| base_r1 | 115 | 28.7 | 2.02 | +20,924 | +83.7 | 2,927 | 11.7 | +2,989 | 9.1 | 2022 |
| base_r1_5 | 117 | 29.1 | 1.97 | +37,735 | +150.9 | 5,246 | 21.0 | +5,391 | 14.1 | 2022 |
| base_r2 | 117 | 29.1 | 1.88 | +48,753 | +195.0 | 6,766 | 27.1 | +6,965 | 16.7 | 2022 |
| trail4_pyr_r05 | 214 | 31.8 | 2.19 | +17,037 | +68.2 | 1,119 | 4.5 | +2,434 | 7.7 | 2025 |
| **trail4_pyr_r1** | 214 | 31.8 | 2.10 | **+43,331** | **+173.3** | **3,285** | **13.1** | **+6,190** | **15.4** | 2025 |
| trail4_pyr_r1_5 | 212 | 32.1 | 2.05 | +81,075 | +324.3 | 7,229 | 28.9 | +11,582 | 22.9 | 2025 |
| trail4_pyr_r2 | 210 | 31.9 | 1.88 | +98,063 | +392.2 | 10,993 | 44.0 | +14,009 | 25.6 | 2025 |

More risk raises the profit almost in a straight line, and the drawdown rises
with it. At 1% risk the base rules make +20,924 USDT (max drawdown 11.7%);
the 4 ATR trailing stop plus one pyramid add at 1R makes +43,331 USDT
(+22,407, +107.1% more) with a max drawdown of 13.1%. At 1.5% risk the same
balanced rules make +81,075 USDT (+37,744 over 1% risk) with a 28.9%
drawdown. At 2% risk the drawdown reaches 44.0% of the starting capital, so
2% is not a safe setting for a 25,000 USDT book.

## 4. Compounding

| Candidate | Trades | PF | Net USDT | Return % | Max DD USDT | Max DD % | Avg year | CAGR % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| trail4_pyr_r1_fixed250 | 214 | 2.25 | +27,300 | +109.2 | 1,903 | 7.6 | +3,900 | 11.1 |
| trail4_pyr_r1_compound | 214 | 2.10 | +43,331 | +173.3 | 3,285 | 13.1 | +6,190 | 15.4 |
| trail4_pyr_r1_5_fixed375 | 214 | 2.24 | +41,469 | +165.9 | 2,868 | 11.5 | +5,924 | 15.0 |
| trail4_pyr_r1_5_compound | 212 | 2.05 | +81,075 | +324.3 | 7,229 | 28.9 | +11,582 | 22.9 |
| trail4_pyr_r2_fixed500 | 214 | 2.24 | +55,556 | +222.2 | 4,029 | 16.1 | +7,937 | 18.2 |
| trail4_pyr_r2_compound | 210 | 1.88 | +98,063 | +392.2 | 10,993 | 44.0 | +14,009 | 25.6 |

Compounding (risk as a percent of the running equity) against a fixed dollar
risk: at 1% risk it adds +16,031 USDT (+58.7%) over the fixed $250 risk; at
1.5% it adds +39,606 USDT; at 2% it adds +42,507 USDT. The drawdown also
grows because the position size grows with the book.

## 5. Funding

| Candidate | Trades | Win % | PF | Net USDT | Return % | Max DD % | Avg year | CAGR % | Losing years |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base_r05_none | 128 | 17.2 | 1.98 | +8,551 | +34.2 | 4.6 | +1,222 | 4.3 | 2022 |
| base_r05_csv | 128 | 25.8 | 1.82 | +7,573 | +30.3 | 4.8 | +1,082 | 3.9 | 2022 |
| base_r05_filter3 | 115 | 28.7 | 2.06 | +8,748 | +35.0 | 4.4 | +1,250 | 4.4 | 2022 |
| trail4_pyr_r1_none | 223 | 30.9 | 2.07 | +44,419 | +177.7 | 13.3 | +6,346 | 15.7 | 2025 |
| trail4_pyr_r1_csv | 223 | 30.9 | 2.00 | +39,790 | +159.2 | 12.3 | +5,684 | 14.6 | 2025 |
| trail4_pyr_r1_filter1 | 208 | 32.2 | 2.00 | +36,130 | +144.5 | 11.9 | +5,161 | 13.6 | 2025 |
| trail4_pyr_r1_filter2 | 209 | 32.1 | 2.00 | +36,965 | +147.9 | 12.0 | +5,281 | 13.8 | 2025 |
| trail4_pyr_r1_filter3 | 214 | 31.8 | 2.10 | +43,331 | +173.3 | 13.1 | +6,190 | 15.4 | 2025 |
| trail4_pyr_r1_filter5 | 218 | 31.2 | 2.08 | +43,360 | +173.4 | 13.1 | +6,194 | 15.4 | 2025 |

Paying all the real funding costs 4,629 USDT on the 1% balanced run (+44,419
without funding, +39,790 paying all). A filter that skips entries when the 8h
funding is above 3 bps recovers almost all of it: +43,331 USDT (+3,541 over
paying all, only -1,088 against no funding at all). The 5 bps filter is
almost the same (+43,360). The 1 and 2 bps filters are too tight and lose
more profit. On the default 0.5% profile the funding cost is 978 USDT and the
3 bps filter turns +7,573 into +8,748.

## 6. More coins (balanced rules, 1% risk, real contract sizes)

| Symbol | Trades | Win % | PF | Net USDT | Return % | Max DD % | Avg year | CAGR % | Losing years | Pass bar |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| BTC | 214 | 31.8 | 2.10 | +43,331 | +173.3 | 13.1 | +6,190 | 15.4 | 2025 | yes |
| ETH | 202 | 35.1 | 1.97 | +30,998 | +124.0 | 13.6 | +4,428 | 12.2 | none | yes |
| SOL | 204 | 30.4 | 1.49 | +13,178 | +52.7 | 11.2 | +1,883 | 6.2 | 2020, 2024, 2025 | yes |
| XRP | 209 | 30.1 | 1.54 | +17,114 | +68.5 | 20.7 | +2,445 | 7.7 | 2025 | yes |
| DOGE | 197 | 28.9 | 1.25 | +5,113 | +20.4 | 20.2 | +730 | 2.7 | 2020, 2022, 2023, 2026 | no (PF) |
| AVAX | 198 | 29.8 | 1.17 | +3,645 | +14.6 | 11.4 | +521 | 2.0 | 2020, 2022, 2024, 2026 | no (PF) |
| ADA | 210 | 28.6 | 1.09 | +2,126 | +8.5 | 15.4 | +304 | 1.2 | 2021, 2024, 2026 | no (PF) |
| DOT | 192 | 32.8 | 0.91 | -934 | -3.7 | 11.1 | -133 | -0.5 | 2020, 2021, 2022, 2024, 2025 | no |
| BNB | 135 | 21.5 | 0.82 | -972 | -3.9 | 8.4 | -243 | -1.0 | 2023, 2024 | no |
| LINK | 221 | 26.7 | 0.85 | -2,499 | -10.0 | 20.6 | -357 | -1.5 | 2021, 2022, 2023, 2024, 2025 | no |
| LTC | 206 | 23.3 | 0.95 | -858 | -3.4 | 28.6 | -123 | -0.5 | 2022, 2023, 2024, 2025 | no |

The pass bar was PF >= 1.3, at least 100 trades, positive net and max
drawdown <= 25%. BTC, ETH, SOL and XRP pass. ETH is the best second coin: PF
1.97, +30,998 USDT, max drawdown 13.6%, no losing year. SOL and XRP pass but
have losing years and lower PF. The alt runs charge no funding (no funding
file), so their numbers are a little optimistic.

## 7. Grid and DCA (sideways markets)

| Candidate | Trades | Win % | PF | Net USDT | Return % | Max DD % | Avg year | CAGR % | Losing years |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| grid_default | 491 | 71.3 | 0.77 | -2,934 | -11.7 | 12.4 | -419 | -1.8 | 2020, 2021, 2022, 2024, 2025, 2026 |
| grid_step3_take3_stop10 | 255 | 75.3 | 0.88 | -784 | -3.1 | 4.9 | -112 | -0.5 | 2021, 2022, 2023, 2026 |
| grid_slope2 | 276 | 72.1 | 0.79 | -1,804 | -7.2 | 8.4 | -258 | -1.1 | 2022, 2024, 2025, 2026 |
| grid_both_sides | 722 | 70.8 | 0.72 | -4,141 | -16.6 | 17.5 | -690 | -3.0 | 2020, 2021, 2022, 2023, 2024 |
| dca_tp10_stop10_r1 | 149 | 54.4 | 1.16 | +2,720 | +10.9 | 12.3 | +389 | 1.5 | 2022, 2025, 2026 |
| dca_tp10_stop20_r05 | 72 | 77.8 | 1.77 | +1,234 | +4.9 | 3.3 | +206 | 0.8 | 2022 |
| dca_tp5_stop20_r1 | 147 | 83.7 | 1.29 | +1,487 | +6.0 | 5.1 | +212 | 0.8 | 2022, 2025, 2026 |
| dca_below200_tp20 | 8 | 62.5 | 1.30 | +81 | +0.3 | 1.1 | +27 | 0.1 | 2022 |

Every grid variant loses money after costs: the win rate is high (71-75%)
but the losses are bigger than the wins (PF 0.72-0.88). DCA is positive but
small: the best DCA run makes +2,720 USDT over 6.9 years (+10.9%, average
year +389 USDT, CAGR 1.5%) and loses in 2022, 2025 and 2026. Neither grid
nor DCA is mixed into the trend profile; both ship as optional strategies.

## 8. Walk-forward (fit 2 years, test the next year, no refit)

| Fit | Test | Chosen on fit | Test trades | Test PF | Test net USDT | Test max DD USDT |
|---|---|---|---:|---:|---:|---:|
| 2020-2021 | 2022 | trail4_pyr_r1 | 32 | 1.09 | +478 | 2,655 |
| 2021-2022 | 2023 | trail4_pyr_filter100_r1 | 23 | 2.47 | +4,570 | 1,125 |
| 2022-2023 | 2024 | trail4_pyr_r1 | 29 | 2.68 | +6,508 | 1,516 |
| 2023-2024 | 2025 | trail4_pyr_r1 | 38 | 0.82 | -863 | 1,769 |
| 2024-2025 | 2026 | trail4_r1 | 32 | 2.40 | +5,170 | 1,638 |

Out of sample over the 5 test years: +15,863 USDT, 4 of 5 years positive.
2025 lost -863 USDT (PF 0.82). The chosen variant changes between years, so
the walk-forward does not prove that one fixed setting wins every year.

## 9. Monte Carlo (balanced run, 2,000 draws, 31 trades per year)

| Measure | Value |
|---|---:|
| Return p5 | -6.90% |
| Return p25 | +2.72% |
| Return median | +12.29% |
| Return p75 | +27.80% |
| Return p95 | +58.02% |
| Max drawdown median | 5.38% |
| Max drawdown p95 | 10.38% |
| Chance of a losing year | 19% |
| Chance of a drawdown over 20% | 0% |
| Chance of ruin (equity <= 50% of start) | 0% |

The actual backtest average year is +16.41% (CAGR 15.45%). The median
bootstrap year is +12.29%, a little lower because resampling with
replacement has a small negative skew. One year in five loses money in the
bootstrap.

## What raises the annual profit, and by how much

All numbers are on the same window (2020-01-01 to 2026-12-01), same costs,
25,000 USDT start, real OKX contract sizes, real BTC funding.

| Change | Net USDT | Avg year | CAGR % | Max DD % | Change against the default |
|---|---:|---:|---:|---:|---|
| Default (0.5% risk, fixed 6R) | +8,748 | +1,250 | 4.4 | 4.4 | - |
| 4 ATR trailing stop, same 0.5% risk | +11,593 | +1,656 | 5.6 | 3.5 | +2,845 (+32.5%), drawdown -0.9 points |
| 1% risk, base rules | +20,924 | +2,989 | 9.1 | 11.7 | +12,176 (+139.2%) |
| 1% risk + trailing 4 ATR + one pyramid add at 1R | +43,331 | +6,190 | 15.4 | 13.1 | +34,583 (+395.3%) |
| 1.5% risk + trailing 4 ATR + pyramid | +81,075 | +11,582 | 22.9 | 28.9 | +72,327 (+826.8%) |
| 2% risk + trailing 4 ATR + pyramid | +98,063 | +14,009 | 25.6 | 44.0 | +89,315 (+1,020.9%) |
| Compounding instead of fixed $250 risk (1% run) | +43,331 | +6,190 | 15.4 | 13.1 | +16,031 over fixed $250 (+58.7%) |
| Funding filter 3 bps instead of paying all funding (1% run) | +43,331 | +6,190 | 15.4 | 13.1 | +3,541 over paying all |
| ETH with the balanced rules | +30,998 | +4,428 | 12.2 | 13.6 | +22,250 over BTC default (+254.3%) |
| SOL with the balanced rules | +13,178 | +1,883 | 6.2 | 11.2 | +4,430 over BTC default (+50.6%) |
| XRP with the balanced rules | +17,114 | +2,445 | 7.7 | 20.7 | +8,366 over BTC default (+95.6%) |

The 200-day filter, the R-based trailing rules, grid and DCA do not raise the
annual profit. The biggest honest lever is risk size plus the trailing stop
plus the pyramid add; the price is a deeper drawdown (13.1% at 1% risk, 28.9%
at 1.5%, 44.0% at 2%).

## Capital for 24,000 USDT a year

At the measured average year, the capital needed to make 24,000 USDT a year
is `24,000 / avg_year x 25,000`:

| Preset | Avg year at 25,000 | Capital for 24,000 a year |
|---|---:|---:|
| Conservative | +1,250 | 480,092 |
| Trailing | +1,656 | 362,295 |
| Balanced | +6,190 | 96,929 |
| Aggressive | +11,582 | 51,804 |
| ETH balanced | +4,428 | 135,494 |
| SOL balanced | +1,883 | 318,718 |
| XRP balanced | +2,445 | 245,408 |
| DCA | +389 | 1,544,203 |

With 25,000 USDT the average year is 1,250 to 14,009 USDT, not 24,000. The
table is a linear estimate from one historical window, not a promise.

## Limits

- One historical window (2020-2026), one engine, one set of costs. The
  results are in-sample research, not a live forward record.
- The alt runs charge no funding; only BTC has a real funding file.
- 2025 is a losing year for the balanced rules (-1,724 USDT) and for the
  walk-forward test (-863 USDT).
- The 2% risk run has a 44.0% max drawdown; 1.5% has 28.9%. More risk is not
  free.
- The Monte Carlo is a bootstrap of the sample, not a forecast.
- The sealed holdout 2026-12-01..2027-05-31 is still untouched.
