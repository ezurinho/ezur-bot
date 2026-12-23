# Research note - round 0.2.76 (2026-12-23)

Question: can the 4h trend profile make more money per year on the same
capital, with the same or a lower drawdown, and how much capital does 24,000
USDT a year need? The ideas come from the papers and posts read for this
round: AdaptiveTrend (arXiv 2602.11708), Johansson and Boyd (arXiv
2412.02654), Janorium Donchian breakout (2026), Grobys et al. (Springer
2025), Risk Parity with Trend-Following (JAI 2025).

Pre-registration: `docs/research/round-0.2.76-preregistration.md`, SHA-256
`559b3a6c40e303e6dcacbd6d016118ef2c2a1ff63b2124047f798b57292ab3ae`, written
before the first run. Script: `tools/run_round276_research.py`, SHA-256
`56febfd3c6e88c1db53e1b389089ee91e70b76ac177816948899e83ba7f6adb7`, 178 runs,
0 errors. Raw report: `docs/research/round-0.2.76-report.json`, SHA-256
`2d9e0f1aba84ae5d982cfdcf6a99f8b44ca7d51cc76710ba7a771bdbc7f7c2f8`.
Funding files: BTC `0cb0e8f8…`, ETH `c5d8e24a…`, SOL `84f37586…`, XRP
`93516b65…` (Binance Vision monthly fundingRate archives). Contract specs:
`data/okx/contract_specs.json`, SHA-256 `1a545f05…`, 28 symbols. Paper
research only: no account, no key, no order.

## What is forward and what is historical

- **Live forward paper trades: 0.** Nothing here is a live forward result.
- **Historical**: OKX public 4h candles for 28 symbols in
  `data/okx/{SYMBOL}_4h.csv`, 2020-01-01 to 2026-12-01 UTC. The 11 symbols of
  round 0.2.75 are unchanged; the 17 new ones (TRX, XLM, ETC, ATOM, NEAR, FIL,
  AAVE, UNI, ALGO, HBAR, ICP, SHIB, APT, OP, LDO, ARB, SUI) were fetched with
  `tools/fetch_okx_history.py` and each has a manifest with its SHA-256. Some
  new coins listed after 2022 (APT 2022-10, OP 2022-05, LDO 2022-09, ARB
  2023-03, SUI 2023-05), so their window is shorter.
- **Sealed holdout 2026-12-01..2027-05-31**: never opened. Every run ends at
  2026-12-01.
- **Costs**: 5 bps taker fee per side, explicit commission 0, one tick of
  slippage, next-open fills, 25,000 USDT start, real OKX contract sizes
  (ct_val, tick, lot) from `data/okx/contract_specs.json`.
- **Funding**: real Binance funding payments for BTC, ETH, SOL and XRP. The
  other coins have no funding file and charge no funding; the report says so.
- **Base profile**: `channel_trend` channel 30, stop 3 ATR, target 6R, filter
  200 bars, ADX 14/25, break-even 1R, 0.5% risk, funding CSV with a 3 bps
  filter. The balanced candidate is the 0.2.75 winner: trailing 4 ATR, one
  pyramid add at 1R, 1% risk, funding filter 3 bps (BTC and ETH; SOL and XRP
  without the filter, see section 8).

## Deviations from pre-registration

- **Correction of round 0.2.75**: the alt runs of that round copied the base
  profile's `funding_csv` (BTC) and `funding_instrument` (BTC), so the alt
  trades were charged BTC funding rates. The 0.2.75 note said the alt runs
  charged no funding; that was wrong. This round gives each coin its own
  funding file (or none) and the alt numbers here replace the old ones.
- **Portfolio R**: the engine's `r_multiple` divides the net P&L by the
  initial risk per unit times the total units, which is about twice the risk
  budget on a pyramid trade. The replay needs the P&L per 1R of the budget it
  sizes at entry, so each trade carries `r = pnl_net / budget` (the budget the
  single-symbol run used at that entry). With that, the replay of BTC alone
  matches its backtest: 212 trades, PF 2.14, +44,717 USDT, 13.4% drawdown
  against 214 trades, PF 2.10, +43,331 USDT, 13.1% (the two missing trades are
  the ones with zero duration or lot rounding).
- **Portfolio drawdown**: the headline drawdown is the closed-trade drawdown,
  the same measure the presets use. The report also carries a marked-to-market
  estimate that marks each open trade with the engine's own `open_pnl` formula
  (entry price times total units); it overstates the open P&L of a pyramid
  trade, so it is a conservative upper bound, not the headline.
- **Walk-forward coin selection** (section 2) is an extra check, not
  pre-registered: at each year the passing list uses only the trades closed
  before that year.
- **Funding filter per coin** (section 8): the pre-registered rule was "keep
  the 3 bps filter only if it does not cut net profit by more than 10% and it
  lowers the funding paid". It passes for BTC and ETH and fails for SOL and
  XRP, so SOL and XRP charge real funding without the filter.

## 1. More coins

The balanced candidate on the 28 coins (2020-01-01 to 2026-12-01, 1% risk,
funding where a file exists):

| Coin | Trades | Win % | PF | Net USDT | Max DD % | Avg year | CAGR % | Losing years |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| BTC | 214 | 31.8 | 2.10 | +43,331 | 13.1 | +6,190 | 15.5 | 2025 |
| ETH | 199 | 34.2 | 1.91 | +27,867 | 13.0 | +3,981 | 11.3 | none |
| XRP | 221 | 29.4 | 1.52 | +19,108 | 22.4 | +2,730 | 8.5 | 2025 |
| ETC | 225 | 28.0 | 1.39 | +13,493 | 23.4 | +1,928 | 6.4 | 2020, 2023, 2025 |
| SOL | 212 | 29.2 | 1.39 | +10,433 | 13.8 | +1,490 | 5.1 | 2020, 2024, 2025 |
| NEAR | 192 | 32.3 | 1.39 | +9,410 | 12.6 | +1,568 | 5.5 | 2024, 2025 |
| AVAX | 208 | 29.8 | 1.34 | +9,096 | 14.3 | +1,299 | 4.5 | 2020, 2022, 2024, 2026 |
| FIL | 187 | 29.9 | 2.92 | +6,042 | 2.5 | +1,007 | 3.7 | 2023, 2025, 2026 |

**Passing coins (PF >= 1.3, 100+ trades, positive net, DD <= 25%): AVAX,
BTC, ETC, ETH, FIL, NEAR, SOL, XRP.** The 17 new coins add three passing
coins (ETC, NEAR, FIL). The other 14 new coins fail:

| Coin | Trades | PF | Net USDT | Max DD % | Losing years |
|---|---:|---:|---:|---:|---|
| XLM | 228 | 1.28 | +5,836 | 22.6 | 2021, 2022, 2023, 2026 |
| UNI | 200 | 1.17 | +2,686 | 8.8 | 2020, 2023, 2025 |
| ALGO | 232 | 1.20 | +1,890 | 12.5 | 2025, 2026 |
| TRX | 243 | 1.08 | +1,876 | 19.8 | 2020, 2021, 2022, 2023 |
| HBAR | 238 | 1.11 | +1,841 | 17.5 | 2020, 2021, 2022, 2023, 2026 |
| DOT | 201 | 1.13 | +1,539 | 10.1 | 2020, 2022, 2024, 2025 |
| ADA | 221 | 1.13 | +3,331 | 16.3 | 2024, 2026 |
| APT | 143 | 1.14 | +1,201 | 8.9 | 2025, 2026 |
| ICP | 164 | 1.15 | +34 | 0.4 | 2021, 2025, 2026 |
| SHIB | 195 | 0.00 | -80 | 0.3 | all |
| OP | 142 | 0.86 | -320 | 3.6 | 2022, 2023, 2024 |
| LTC | 219 | 0.97 | -443 | 29.9 | 2022, 2023, 2024, 2025 |
| SUI | 119 | 0.79 | -681 | 5.8 | 2023, 2024, 2025 |
| LDO | 144 | 0.55 | -1,429 | 7.6 | 2022, 2023, 2024, 2025, 2026 |
| ARB | 113 | 0.79 | -1,494 | 11.7 | 2023, 2025 |
| AAVE | 204 | 0.84 | -2,822 | 19.7 | 2020, 2021, 2023, 2024, 2025, 2026 |
| LINK | 236 | 0.75 | -3,228 | 22.6 | 2020, 2021, 2022, 2023, 2024, 2025 |
| ATOM | 252 | 0.70 | -3,652 | 22.3 | all |

The base profile on the new coins is also weak: only ETC (+1,755), FIL
(+2,912), NEAR (+956), TRX (+4,496), XLM (+3,056) and APT (+3,720, 53
trades) are positive; AAVE, ALGO, LDO, LTC, SUI are negative. The balanced
rules are better than the base on every passing coin.

## 2. Portfolio replay

One shared 25,000 USDT account, each trade risks 1% of the shared equity at
its open, P&L = R x budget, closes before opens at the same timestamp. The
trades come from the balanced candidate of each coin (section 1). `DD %` is
the closed-trade drawdown over the starting capital (the same measure the
presets use); `peak DD %` is the worst fall from the peak at that moment.

| Variant | Trades | PF | Net USDT | Avg year | CAGR % | DD % | Peak DD % | Losing years | Capital for 24k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| BTC alone | 212 | 2.14 | +44,717 | +6,388 | 15.8 | 13.4 | 7.3 | 2025 | 93,925 |
| 11 coins of 0.2.75, 3 slots | 1,130 | 1.18 | +43,295 | +6,185 | 15.4 | 96.4 | 31.0 | 2022, 2023, 2026 | 97,008 |
| passing, 3 slots | 1,009 | 1.45 | +295,317 | +42,188 | 44.0 | 352.4 | 26.9 | none | 14,222 |
| passing, 5 slots | 1,391 | 1.33 | +412,368 | +58,910 | 50.5 | 595.5 | 32.3 | 2025 | 10,185 |
| passing, 8 slots | 1,616 | 1.38 | +738,251 | +105,464 | 63.0 | 789.7 | 30.1 | 2025 | 5,689 |
| passing, no cap | 1,650 | 1.39 | +808,163 | +115,452 | 65.0 | 858.1 | 31.2 | 2025 | 5,197 |
| passing, 5 slots, shorts 70% | 1,391 | 1.41 | +396,579 | +56,654 | 49.7 | 519.3 | 30.3 | 2025 | 10,591 |
| passing, 5 slots, top 5 momentum | 422 | 1.60 | +59,218 | +8,460 | 18.9 | 30.5 | 11.8 | 2024 | 70,925 |
| passing, 5 slots, top 8 momentum | 603 | 1.55 | +131,724 | +18,818 | 30.0 | 82.8 | 14.6 | 2024 | 31,885 |
| passing, 5 slots, vol target 20% | 1,391 | 1.77 | +87,664 | +12,523 | 24.0 | 47.7 | 11.5 | none | 47,910 |
| passing, 5 slots, vol target 30% | 1,391 | 1.74 | +178,103 | +25,443 | 34.9 | 119.2 | 16.4 | none | 23,582 |
| passing, 5 slots, shorts 70% + vol 20% | 1,391 | 1.89 | +83,176 | +11,882 | 23.3 | 42.2 | 10.8 | none | 50,495 |
| passing, 5 slots, extra 5 bps/side | 1,391 | 1.29 | +325,319 | +46,474 | 45.8 | 533.5 | 34.5 | 2025 | 12,910 |
| passing, 5 slots, extra 10 bps/side | 1,391 | 1.26 | +255,538 | +36,505 | 41.3 | 508.2 | 38.3 | 2025 | 16,436 |
| passing, 5 slots, 0.5% risk | 1,391 | 1.46 | +99,199 | +14,171 | 25.7 | 86.5 | 17.3 | 2025 | 42,339 |
| passing, 5 slots, 2% risk | 1,391 | 1.19 | +2,500,497 | +357,214 | 93.3 | 7,126.7 | 55.9 | 2025 | 1,680 |

Per-year net USDT of the headline variants:

| Year | BTC alone | passing 5 slots | passing vol 20% | passing top 5 | 11 coins 3 slots |
|---|---:|---:|---:|---:|---:|
| 2020 | +7,173 | +17,873 | +8,367 | +11,728 | +18,918 |
| 2021 | +904 | +56,153 | +9,029 | +13,690 | +27,498 |
| 2022 | +478 | +53,063 | +5,081 | +7,960 | -12,131 |
| 2023 | +13,990 | +97,880 | +23,836 | +12,117 | -539 |
| 2024 | +9,114 | +178,558 | +24,938 | -6,495 | +7,562 |
| 2025 | -1,759 | -35,511 | +380 | +11,963 | +5,079 |
| 2026 | +14,817 | +44,352 | +16,032 | +8,256 | -3,091 |

**Walk-forward coin selection** (pass bar on the trades closed before each
year only; no lookahead in the list):

| Year | Passing coins | Trades | Net USDT | PF |
|---|---|---:|---:|---:|
| 2021 | none (no coin had 100 prior trades) | 0 | 0 | — |
| 2022 | none | 0 | 0 | — |
| 2023 | none | 0 | 0 | — |
| 2024 | ALGO, AVAX, BTC, ETC, ETH, SOL, XRP | 203 | +17,009 | 1.81 |
| 2025 | AVAX, BTC, ETC, ETH, FIL, NEAR, SOL, UNI, XLM, XRP | 243 | +3,451 | 1.14 |
| 2026 | AVAX, BTC, ETC, ETH, FIL, NEAR, SOL, XLM, XRP | 218 | +2,211 | 1.11 |

Compounded on one account: 25,000 -> 42,009 -> 45,460 -> 47,671, +90.7% over
three years (24.0% a year). The first three years have no trades because the
bar asks for 100 closed trades and no coin had them yet.

**What the replay says and what it does not say.** The passing list is chosen
with the full 2020-2026 window, so the "passing, 5 slots" line is an in-sample
selection: it shows what the coins that worked would have done, not what a
reader could have known in 2020. The honest checks are the walk-forward coin
selection (+90.7% over 2024-2026, 24.0% a year, with weak 2025 and 2026) and
the 11-coin line with no selection (+43,295, the same as BTC alone with a
deeper drawdown). The volatility target is the part that holds without
selection: it cuts the drawdown of the same trades from 32.3% to 11.5% of the
peak and removes the losing year, at the cost of a lower average year.

## 3. Volatility targeting (`sizing="vol_target"`, `target_vol_annual`)

The risk budget is equity x risk percent x clamp(target / realized, 0.25,
2.0), where realized is the annualized standard deviation of the last 30 days
of 4h close-to-close log returns. BTC, balanced params, 1% risk:

| Candidate | Trades | Win % | PF | Net USDT | Max DD % | Avg year | CAGR % | Calmar | Losing years |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| fixed 1% | 214 | 31.8 | 2.10 | +43,331 | 13.1 | +6,190 | 15.5 | 1.18 | 2025 |
| vol 15% | 214 | 31.3 | 2.98 | +18,774 | 3.3 | +2,682 | 8.3 | 2.52 | 2022, 2025 |
| vol 20% | 214 | 31.8 | 3.01 | +27,781 | 5.3 | +3,969 | 11.3 | 2.14 | 2022 |
| vol 25% | 214 | 31.8 | 2.95 | +37,710 | 7.8 | +5,387 | 14.0 | 1.81 | 2022 |
| **vol 30%** | 214 | 32.2 | 2.88 | **+48,527** | **10.6** | **+6,932** | **16.7** | **1.57** | 2022, 2025 |
| vol 40% | 213 | 32.4 | 2.84 | +78,234 | 19.1 | +11,176 | 22.5 | 1.18 | 2022, 2025 |

Vol 15, 20, 25 and 30 pass the rule (higher Calmar, drawdown not deeper). Vol
30 raises the net by 12% and cuts the drawdown from 13.1% to 10.6%; vol 20
cuts the drawdown to 5.3% with PF 3.01. Vol 40 is the same Calmar as fixed.

## 4. Kelly sizing (`sizing="kelly"`, `kelly_fraction`)

The risk budget is equity x kelly_fraction x f*, where f* is the Kelly
fraction of the closed book's R multiples (same formula as the risk sizing
lab); before 20 closes it uses the fixed percent. BTC, balanced params:

| Candidate | Trades | Win % | PF | Net USDT | Max DD % | Avg year | CAGR % | Calmar | Losing years |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| fixed 1% | 214 | 31.8 | 2.10 | +43,331 | 13.1 | +6,190 | 15.5 | 1.18 | 2025 |
| 1/8 Kelly | 68 | 35.3 | 1.88 | +7,089 | 10.6 | +2,363 | 8.7 | 0.82 | 2021, 2022 |
| 1/4 Kelly | 66 | 36.4 | 1.70 | +9,283 | 23.3 | +3,094 | 11.1 | 0.48 | 2021, 2022 |
| 1/2 Kelly | 66 | 36.4 | 1.78 | +15,119 | 42.7 | +5,040 | 17.1 | 0.40 | 2021, 2022 |

Kelly fails: the closed-book fraction is too big for a small sample, the
drawdown brake stops the engine (66-68 trades instead of 214), and the net is
far below the fixed percent. It is implemented and available, not recommended.

## 5. Short risk factor (`short_risk_factor`)

Shorts get a share of the long risk budget. BTC, balanced params, 1% risk:

| Candidate | Trades | Win % | PF | Net USDT | Max DD % | Avg year | CAGR % | Calmar | Losing years |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| fixed 1% | 214 | 31.8 | 2.10 | +43,331 | 13.1 | +6,190 | 15.5 | 1.18 | 2025 |
| shorts 50% | 214 | 32.2 | 2.35 | +38,063 | 12.5 | +5,438 | 14.1 | 1.13 | 2022, 2025 |
| shorts 70% | 214 | 31.8 | 2.22 | +39,672 | 12.0 | +5,667 | 14.5 | 1.21 | 2022, 2025 |
| shorts 85% | 214 | 31.8 | 2.16 | +41,779 | 12.0 | +5,968 | 15.1 | 1.26 | 2025 |

Shorts 70% and 85% pass the rule by a small margin: Calmar 1.21 and 1.26
against 1.18, drawdown 12.0% against 13.1%, net 4-8% lower. In the portfolio
with vol target 20% the 70% short factor raises PF from 1.77 to 1.89 and cuts
the peak drawdown from 11.5% to 10.8%, with a lower net (+83,176 against
+87,664). It is a small, honest improvement in risk, not in profit.

## 6. Exits

BTC, balanced params, 1% risk, one change each:

| Candidate | Trades | Win % | PF | Net USDT | Max DD % | Avg year | CAGR % | Losing years |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| balanced | 214 | 31.8 | 2.10 | +43,331 | 13.1 | +6,190 | 15.5 | 2025 |
| channel 20 | 242 | 31.8 | 2.12 | +51,209 | 15.2 | +7,316 | 17.3 | none |
| channel 40 | 194 | 34.5 | 2.10 | +40,439 | 18.6 | +5,777 | 14.7 | 2025 |
| channel 50 | 183 | 33.9 | 1.97 | +33,410 | 19.9 | +4,773 | 12.9 | 2025 |
| stop 2.5 ATR | 216 | 31.0 | 2.12 | +60,749 | 21.4 | +8,678 | 19.3 | 2025 |
| stop 3.5 ATR | 211 | 33.7 | 2.14 | +34,730 | 10.3 | +4,961 | 13.3 | 2025 |
| stop 4 ATR | 209 | 34.0 | 2.18 | +27,834 | 7.5 | +3,976 | 11.3 | 2025 |
| trail 3 ATR | 236 | 35.6 | 1.97 | +27,501 | 12.7 | +3,929 | 11.2 | 2021 |
| trail 5 ATR | 202 | 31.7 | 2.04 | +50,020 | 16.1 | +7,146 | 17.0 | 2022, 2025 |
| no pyramid | 214 | 35.5 | 1.92 | +27,471 | 10.0 | +3,924 | 11.2 | none |
| partial 2R 50% | 240 | 39.2 | 1.79 | +27,064 | 10.3 | +3,866 | 11.1 | 2025 |
| partial 3R 50% | 231 | 36.8 | 1.90 | +32,429 | 11.5 | +4,633 | 12.6 | 2025 |
| time stop 30 | 248 | 37.9 | 1.69 | +24,914 | 11.7 | +3,559 | 10.4 | 2021, 2022 |
| time stop 60 | 221 | 31.7 | 1.98 | +36,324 | 11.6 | +5,189 | 13.7 | 2025 |
| time stop 120 | 215 | 31.6 | 2.08 | +43,520 | 13.1 | +6,217 | 15.5 | 2025 |
| re-entry 3 bars | 232 | 29.7 | 1.89 | +38,809 | 21.6 | +5,544 | 14.3 | 2022, 2025 |
| re-entry 6 bars | 243 | 29.6 | 1.76 | +35,526 | 26.9 | +5,075 | 13.5 | 2022, 2025 |
| exit on opposite | 214 | 31.8 | 2.10 | +43,331 | 13.1 | +6,190 | 15.5 | 2025 |
| break-even 0.5R | 225 | 25.3 | 2.00 | +33,152 | 11.3 | +4,736 | 12.8 | 2022 |
| break-even 1.5R | 212 | 32.6 | 2.02 | +41,582 | 17.3 | +5,940 | 15.0 | 2025 |
| rr 4 (trailing) | 214 | 31.8 | 2.10 | +43,331 | 13.1 | +6,190 | 15.5 | 2025 |
| rr 8 (trailing) | 214 | 31.8 | 2.10 | +43,331 | 13.1 | +6,190 | 15.5 | 2025 |
| no ADX | 252 | 29.8 | 1.83 | +40,328 | 20.6 | +5,761 | 14.7 | 2025 |
| ADX 30 | 188 | 33.0 | 2.22 | +44,053 | 20.2 | +6,293 | 15.6 | 2025 |
| no 200-bar filter | 264 | 29.2 | 1.79 | +35,638 | 15.2 | +5,091 | 13.5 | 2025 |

No exit change passes the rule. Channel 20 raises the net by 18% with no
losing year, but its drawdown is 2.1 points deeper (15.2% against 13.1%),
just over the 2-point limit, and its Calmar is lower (1.14 against 1.18).
Stop 2.5 ATR raises the net by 40% with a drawdown 8.3 points deeper. The
pyramid add is worth keeping: without it the net falls from +43,331 to
+27,471. The `rr` target does nothing in trailing mode, as expected.

## 7. Channel / stop / trail grid with walk-forward

13 combos: channel {20, 30, 40} x stop {2.5, 3.5} x trail {3, 5}, plus the
balanced center (30, 3, 4). All with one pyramid add at 1R, 1% risk, filter
200, ADX 25, funding filter 3 bps. On each 2-year fit window the combo with
the highest net profit is chosen; the next year of that same combo is the
out-of-sample answer.

| Fit | Test | Chosen | Test net USDT | Test PF | Test trades |
|---|---|---|---:|---:|---:|
| 2020-2021 | 2022 | c40_s2.5_t5 | +869 | 1.12 | 28 |
| 2021-2022 | 2023 | c40_s2.5_t3 | +6,557 | 2.91 | 30 |
| 2022-2023 | 2024 | c40_s2.5_t5 | +4,151 | 1.79 | 28 |
| 2023-2024 | 2025 | c20_s2.5_t3 | +3,552 | 1.59 | 44 |
| 2024-2025 | 2026 | c20_s2.5_t3 | +6,664 | 1.99 | 42 |

Walk-forward total +21,793 USDT, 5 of 5 test years positive: it passes the
pre-registered bar. It does not beat keeping the balanced parameters: the
balanced candidate's own 2022-2026 sum is +35,254 USDT. The chosen combos
change every window, which is the usual sign that the grid is fitting noise.
Keep the balanced parameters.

## 8. Funding for alts

Balanced params, 1% risk, 2020-01-01 to 2026-12-01:

| Coin | Funding | Trades | PF | Net USDT | Max DD % | Funding paid | Losing years |
|---|---|---:|---:|---:|---:|---:|---|
| ETH | none | 213 | 1.93 | +32,577 | 13.7 | 0 | none |
| ETH | CSV, no filter | 213 | 1.83 | +27,810 | 13.1 | -2,953 | none |
| ETH | CSV, filter 3 bps | 199 | 1.91 | +27,867 | 13.0 | -1,952 | none |
| SOL | none | 212 | 1.46 | +12,692 | 12.8 | 0 | 2020, 2024, 2025 |
| SOL | CSV, no filter | 212 | 1.39 | +10,433 | 13.8 | -1,771 | 2020, 2024, 2025 |
| SOL | CSV, filter 3 bps | 202 | 1.35 | +8,476 | 10.6 | -697 | 2020, 2024, 2025 |
| XRP | none | 221 | 1.58 | +21,728 | 23.1 | 0 | 2025 |
| XRP | CSV, no filter | 221 | 1.52 | +19,108 | 22.4 | -1,506 | 2025 |
| XRP | CSV, filter 3 bps | 201 | 1.49 | +13,509 | 18.9 | -668 | 2025 |

Real funding costs 14% of the ETH net, 18% of SOL and 12% of XRP. The 3 bps
filter is neutral on ETH (+57 against the no-filter run) and cuts SOL by 19%
and XRP by 29%, so it fails the rule there. Decision: BTC and ETH keep the
filter, SOL and XRP charge real funding without the filter.

## 9. Timeframe: 1-day against 4-hour

Balanced params (and the base) on the 1-day CSVs:

| Candidate | Coin | Trades | Win % | PF | Net USDT | Max DD % | Avg year | CAGR % | Losing years |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| balanced 1d | BTC | 27 | 33.3 | 3.37 | +7,275 | 4.6 | +1,213 | 4.3 | 2022, 2023, 2025 |
| balanced 1d | ETH | 27 | 48.1 | 2.93 | +4,044 | 3.7 | +578 | 2.2 | 2023, 2024 |
| balanced 1d | SOL | 28 | 32.1 | 3.70 | +9,504 | 7.0 | +1,584 | 5.5 | 2023, 2025 |
| base 1d | BTC | 10 | 50.0 | 6.60 | +2,397 | 1.0 | +400 | 1.5 | 2022, 2023, 2025 |
| base 1d | ETH | 16 | 25.0 | 0.91 | -74 | 3.0 | -12 | -0.1 | 2021, 2022, 2024, 2025, 2026 |
| base 1d | SOL | 14 | 7.1 | 0.71 | -281 | 3.9 | -56 | -0.2 | 2022, 2023, 2024, 2025 |

The 1-day timeframe fails: BTC makes +7,275 against +43,331 on 4h, ETH
+4,044 against +27,867, SOL +9,504 against +10,433 (about the same, with a
lower drawdown). Too few trades. Keep 4h.

## 10. Costs stress

| Candidate | Trades | Win % | PF | Net USDT | Max DD % | Avg year | CAGR % | Losing years |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| balanced, 5 bps, 1 tick | 214 | 31.8 | 2.10 | +43,331 | 13.1 | +6,190 | 15.5 | 2025 |
| balanced, 10 bps, 2 ticks | 214 | 31.3 | 1.95 | +36,139 | 14.8 | +5,163 | 13.6 | 2025 |
| balanced, 15 bps, 3 ticks | 214 | 30.8 | 1.82 | +29,978 | 17.2 | +4,283 | 11.9 | 2025 |

The balanced candidate stays positive at 10 and 15 bps per side. The 5-slot
portfolio stays positive too: +325,319 with an extra 5 bps per side (PF 1.29)
and +255,538 with an extra 10 bps (PF 1.26).

## 11. Monte Carlo

2,000 draws of one year of trades from the per-trade return on equity (same
method as round 0.2.75). Ruin means equity at or below 50% of the start.

| Book | Trades/year | Median year | p5 | p95 | Chance losing year | Median DD | p95 DD | Chance DD > 20% | Chance ruin |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BTC balanced | 31 | +12.29% | -6.90% | +58.02% | 19.0% | 5.38% | 10.38% | 0% | 0% |
| passing, 5 slots | 199 | +54.85% | -2.99% | +173.13% | 6.5% | 13.01% | 23.04% | 10.3% | 0% |
| passing, 5 slots, vol 20% | 199 | +21.70% | +0.61% | +68.47% | 4.2% | 4.29% | 7.87% | 0% | 0% |

## What ships in 0.2.76

- **Volatility targeting** (`sizing="vol_target"`, `target_vol_annual`) in the
  risk manager, with the realized volatility read from the strategy bars.
  New preset **BTC vol target 30%**: 214 trades, PF 2.88, +48,527 USDT, max
  drawdown 10.6%, average year +6,932, CAGR 16.7%, losing 2022 and 2025,
  capital for 24k/year 86,556 USDT (against 96,929 for the balanced preset).
- **Kelly sizing** (`sizing="kelly"`, `kelly_fraction`) and the **short risk
  factor** (`short_risk_factor`) in the risk manager, plus the **gross
  leverage cap** (`max_gross_leverage`). Kelly fails the research and is not
  in a preset; the short factor is an option.
- **Portfolio replay** (`server/portfolio.py`) and a **Portfolio card** in the
  Lab with the measured variants, the passing coins and the caveats.
- **New coin presets** for the three new passing coins: ETC, NEAR and FIL
  (balanced rules, no funding file). ETH, SOL and XRP presets updated with
  their own funding files (SOL and XRP without the filter).
- **Sizing form** in Config -> Risk: mode, target volatility, Kelly fraction,
  short risk factor, max gross leverage.
- **Annual card label**: the card now names the bundled swap file and says
  the presets and the research note use OKX spot 4h files.

## What does not ship

- Kelly sizing as a preset (fails).
- The grid combos (walk-forward passes but loses to the balanced parameters).
- 1-day timeframe (fails).
- Channel 20, stop 2.5 ATR, trail 5 ATR, partial exits, time stops, re-entry,
  break-even changes (fail the drawdown rule or lower the net).
- The passing-coin portfolio as a live engine: the engine still trades one
  symbol at a time; the portfolio is a replay of the closed books, and the
  passing list is in-sample. The card says so.
