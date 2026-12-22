# Research note - round 0.2.65 (2026-12-22)

Question: does any candidate beat the shipped 4h `channel_trend` paper profile out of sample:
break-even at 1R as a separate paper profile, the user's plan (4R target, skip Monday, ATR stop,
fixed USDT 2,500 risk, 40-unit cap, 856 sessions), Binance Vision 1h/4h/1d candles, partial exits,
pyramiding, re-entries, double fees and walk-forward?

## Method

- **Rules unchanged**: fit/selection 2020-01-01..2023-12-31 (or the clean start of a dataset),
  validation 2024-01-01..2026-12-01; the sealed holdout from 2026-12-01 is never opened.
- **Canonical out-of-sample numbers**: `split.out_of_sample` of each split run (trades closed from
  2024-01-01, indicators warmed from the fit window). `fee x2` repeats each candidate fresh on
  2024-01-01..2026-12-01 at 10 bps per side (`oos_fee2`); compare fee-x2 rows with each other.
- **Robustness**: `drop top 5` is `pnl_without_top5` from the same out-of-sample object. Positive
  years count 2024, 2025 and 2026 closes.
- **Costs**: 5 bps taker per side, explicit commission 0, one tick slippage, next-open fills,
  25,000 USDT start. The 1R break-even run is profit in R of the initial stop.
- **Data**: OKX 4h committed CSVs (BTC, ETH, SOL) plus Binance Vision public candles fetched with
  `tools/fetch_binance_history.py` (3-second request timeout, resumable pages, SHA-256 manifests).
  Binance data is independent from OKX prices. Some Binance files have real intraday holes from
  exchange outages (BTC/ETH 4h last on 2020-02-19; BTC/ETH/SOL 1h last on 2023-03-24). Those files
  are cut to start the day after the last hole: 4h starts 2020-02-20 (SOL 4h 2020-08-11), 1d starts
  2020-01-01, 1h starts 2023-03-25. No row is repaired or invented. 2h data exists in the repo ignore
  area but was not part of the matrix.
- **Script**: `tools/run_round265_experiments.py`; raw rows: `docs/research/round-0.2.65-report.json`
  (schema `ezur-bot.round265.v1`, 146 runs, 0 errors).
- **New engine config fields used**: `risk.fixed_risk_amount` (fixed dollar budget per trade),
  `risk.max_units_per_trade`, `risk.partial_exit_at_r`, `risk.partial_exit_fraction`,
  `risk.pyramid_at_r`, `risk.pyramid_add_fraction`, `risk.max_pyramid_adds`,
  `risk.reentry_after_stop`, `risk.reentry_window_bars`. Stop ATR stays the shipped 3 ATR;
  "stop ATR" in the plan is that existing stop, not a new value.

## Plan semantics

- `tp_rr4`: strategy `rr = 4.0` (the existing "take profit at 4R" option).
- `skip_monday`: strategy `excluded_weekdays = [0]` (no Monday entries).
- `fixed_risk_2500_cap40`: `fixed_risk_amount = 2500`, `max_units_per_trade = 40`.
- `plan_user`: the three above together; `plan_user_breakeven`: the same plus `breakeven_at_r = 1.0`.
- **856 sessions**: the crypto calendar has no exchange sessions, so this is 856 UTC days ending
  2026-11-30, i.e. 2024-07-29..2026-12-01, run fresh at 5 and 10 bps. The normal validation window
  (1,065 days) is also reported.

## 1. Break-even 1R and the shipped baseline (4h)

| Data / coin | Candidate | IS PF (n) | OOS PF | OOS trades | OOS net | OOS max DD | OOS positive years | OOS drop top 5 | Fee x2 PF / net / drop top 5 |
|---|---|---:|---:|---:|---:|---:|---|---:|---|
| OKX BTC | baseline | 2.21 (50) | 1.67 | 44 | +3708 | 1283 | 3/3 | -1827 | 1.76 / +2816 / -1687 |
| OKX BTC | break-even 1R | 1.90 (74) | **2.30** | 60 | **+6395** | 1414 | 3/3 | **+600** | **2.11 / +4369 / -394** |
| OKX ETH | baseline | 1.01 (49) | 1.06 | 35 | +106 | 1025 | 2/3 | -1499 | 1.19 / +299 / -1306 |
| OKX ETH | break-even 1R | 0.89 (78) | 1.38 | 57 | +555 | 498 | 2/3 | -851 | 1.52 / +694 / -713 |
| OKX SOL | baseline | 1.58 (43) | 1.55 | 42 | +63 | 32 | 2/3 | -59 | 1.51 / +58 / -64 |
| OKX SOL | break-even 1R | 1.52 (64) | 1.11 | 63 | +13 | 40 | 2/3 | -87 | 1.18 / +21 / -79 |
| Binance BTC | baseline | 1.95 (50) | 1.58 | 46 | +3195 | 1526 | 3/3 | -2070 | 1.70 / +2675 / -1814 |
| Binance BTC | break-even 1R | 1.79 (70) | **2.22** | 62 | **+6117** | 1548 | 3/3 | **+421** | **2.04 / +4210 / -541** |
| Binance ETH | baseline | 0.82 (50) | 1.27 | 31 | +430 | 1014 | 2/3 | -1283 | 1.15 / +246 / -1348 |
| Binance ETH | break-even 1R | 1.02 (71) | 1.52 | 53 | +703 | 503 | 3/3 | -721 | 1.36 / +516 / -794 |
| Binance SOL | baseline | 1.56 (41) | 1.53 | 43 | +62 | 32 | 2/3 | -61 | 1.49 / +57 / -66 |
| Binance SOL | break-even 1R | 1.38 (57) | 1.05 | 65 | +7 | 43 | 2/3 | -93 | 1.12 / +14 / -86 |

- The lead repeats on independent Binance prices: BTC PF 2.22, +6,117, drop-top-5 +421 (warmed)
  and fee-x2 PF 2.04, +4,210. The warmed drop-top-5 survives; the fresh 10 bps drop-top-5 is still
  negative (-541 on Binance, -394 on OKX). ETH improves; SOL falls.
- The new committed paper profile is `profiles/okx-breakeven/config.json` (BTC 4h, paper only,
  `breakeven_at_r: 1.0`). `profiles/okx/config.json` keeps its strategy and risk values.

## 2. The user's plan

| Data / coin | Candidate | OOS PF | OOS trades | OOS net | OOS max DD | OOS positive years | OOS drop top 5 | Fee x2 PF / net / drop top 5 |
|---|---|---:|---:|---:|---:|---|---:|---|
| OKX BTC | baseline | 1.67 | 44 | +3708 | 1283 | 3/3 | -1827 | 1.76 / +2816 / -1687 |
| OKX BTC | tp_rr4 | 1.28 | 65 | +1847 | 1266 | 3/3 | -1745 | 1.36 / +2063 / -1328 |
| OKX BTC | skip_monday | 1.59 | 38 | +2946 | 1353 | 3/3 | -2687 | 1.49 / +1814 / -2572 |
| OKX BTC | fixed_risk_2500_cap40 | 1.45 | 44 | +1899 | 1263 | 3/3 | -2555 | 1.51 / +1861 / -2368 |
| OKX BTC | plan_user | 1.39 | 52 | +1857 | 842 | 3/3 | -1647 | 1.42 / +1974 / -1531 |
| OKX BTC | plan_user_breakeven | 1.63 | 62 | +2179 | 774 | 3/3 | -1531 | 1.66 / +2236 / -1474 |
| OKX ETH | plan_user | 2.07 | 45 | +225 | 73 | 2/3 | +52 | 2.33 / +248 / +76 |
| OKX ETH | plan_user_breakeven | 1.70 | 68 | +157 | 55 | 2/3 | -4 | 1.90 / +181 / +20 |
| OKX SOL | plan_user | 1.26 | 49 | +4 | 4 | 2/3 | -8 | 1.31 / +5 / -7 |
| OKX SOL | plan_user_breakeven | 1.00 | 69 | -0 | 5 | 2/3 | -11 | 1.00 / -0 / -11 |
| Binance BTC | baseline | 1.58 | 46 | +3195 | 1526 | 3/3 | -2070 | 1.70 / +2675 / -1814 |
| Binance BTC | tp_rr4 | 1.33 | 67 | +2132 | 1460 | 3/3 | -1328 | 1.44 / +2541 / -851 |
| Binance BTC | skip_monday | 1.50 | 40 | +2597 | 1324 | 3/3 | -2963 | 1.38 / +1498 / -2806 |
| Binance BTC | fixed_risk_2500_cap40 | 1.37 | 46 | +1653 | 1472 | 3/3 | -2770 | 1.47 / +1731 / -2470 |
| Binance BTC | plan_user | 1.37 | 52 | +1768 | 966 | 3/3 | -1716 | 1.40 / +1884 / -1600 |
| Binance BTC | plan_user_breakeven | 1.63 | 63 | +2170 | 769 | 3/3 | -1522 | 1.66 / +2228 / -1464 |
| Binance ETH | plan_user | 2.06 | 48 | +233 | 72 | 2/3 | +64 | 2.11 / +228 / +59 |
| Binance SOL | plan_user | 1.24 | 42 | +4 | 4 | 2/3 | -9 | 1.30 / +5 / -9 |

- On BTC each component alone is below the shipped baseline out of sample: `tp_rr4` 1.28/1.33,
  `skip_monday` 1.59/1.50, `fixed_risk_2500_cap40` 1.45/1.37 against 1.67/1.58. The combined plan
  lowers PF, net and drop-top-5 versus the shipped baseline on both data sources; it does lower
  drawdown (842 vs 1283 OKX; 966 vs 1526 Binance). ETH has a high PF but
  tiny net (+225/+233) because the 40-unit cap and the fixed 2,500 budget at a ~40-unit ETH size
  limit the notional; SOL stays near zero.
- **856-session window (2024-07-29..2026-12-01, fresh start)**:

| Coin | Candidate | 5 bps PF / net / DD / drop top 5 | 10 bps PF / net / DD / drop top 5 |
|---|---|---:|---:|
| BTC | baseline | 2.06 / +3115 / 687 / -1965 | 1.99 / +2882 / 684 / -1983 |
| BTC | plan_user | 1.54 / +2053 / 791 / -1568 | 1.48 / +1912 / 825 / -1690 |
| BTC | plan_user_breakeven | 1.60 / +1789 / 769 / -1904 | 1.52 / +1625 / 806 / -2049 |
| ETH | baseline | 2.06 / +1270 / 325 / -671 | 2.02 / +1243 / 330 / -693 |
| ETH | plan_user | 2.71 / +219 / 41 / +50 | 2.66 / +215 / 42 / +47 |
| SOL | baseline | 1.93 / +80 / 16 / -43 | 1.90 / +78 / 16 / -44 |
| SOL | plan_user | 1.78 / +8 / 3 / -5 | 1.75 / +8 / 3 / -5 |

- **Decision: the plan is not adopted.** It is worse than the shipped baseline out of sample on BTC
  at 5 and 10 bps, including the exact 856-day window, and only helps ETH with a tiny net.
  The default profile is unchanged.

## 3. Binance 1h and 1d (other candle source)

| Data | Candidate | IS PF (n) | OOS PF | OOS trades | OOS net | OOS max DD | OOS positive years | OOS drop top 5 | Fee x2 PF / net |
|---|---|---:|---:|---:|---:|---:|---|---:|---|
| Binance 1h BTC | baseline | 2.64 (6) | 1.72 | 50 | +3884 | 1255 | 3/3 | -1321 | 1.73 / +3709 |
| Binance 1h BTC | break-even 1R | 3.61 (9) | 1.63 | 71 | +3092 | 1119 | 3/3 | -1913 | 1.62 / +2826 |
| Binance 1h BTC | plan_user | 0.76 (11) | 1.01 | 50 | +68 | 1710 | 2/3 | -2741 | 1.04 / +207 |
| Binance 1h BTC | plan_user_breakeven | 0.50 (11) | 0.97 | 69 | -127 | 1405 | 2/3 | -2824 | 0.98 / -67 |
| Binance 1d BTC | baseline | 3.25 (6) | 3.33 | 3 | +611 | 263 | 1/3 | -263 | 0.00 / -124 |
| Binance 1d BTC | break-even 1R | 10.14 (7) | 6.57 | 3 | +762 | 137 | 1/3 | -137 | 0.00 / -124 |
| Binance 1d BTC | plan_user | 1.15 (6) | 4.88 | 2 | +534 | 138 | 1/3 | -138 | 0.00 / -138 |
| Binance 1d ETH | baseline | 2.75 (13) | 0.60 | 9 | -301 | 671 | 1/3 | -746 | 0.12 / -521 |
| Binance 1d ETH | plan_user_breakeven | 2.87 (17) | 1.47 | 12 | +46 | 66 | 3/3 | -99 | 1.16 / +10 |
| Binance 1d SOL | baseline | 17.13 (7) | 4.92 | 8 | +65 | 10 | 3/3 | -17 | 3.31 / +38 |
| Binance 1d SOL | break-even 1R | 20.21 (11) | 7.53 | 9 | +67 | 6 | 3/3 | -10 | 5.32 / +44 |

- **1h BTC**: the Binance clean window starts in March 2023, so the fit side has only 6-11
  trades and cannot select anything. Baseline out-of-sample is PF 1.72 and survives 10 bps
  (1.73, +3,709, 3/3 positive years), but drop-top-5 is negative (-1,321). Break-even does not beat
  it on 1h (1.63 vs 1.72) and the plan is flat (1.01). Not adopted; needs a longer clean 1h history.
- **1d**: the validation window has only 2-12 trades per coin; PF values are noise. At 10 bps the
  1d BTC rows are all negative (PF 0.00, -124), and ETH is negative or barely positive. Not adopted.
- **2h** was not tested; no candidate is adopted from 1h or 1d.

## 4. Partial exits, pyramiding and re-entries

| Data | Candidate | OOS PF | OOS trades | OOS net | OOS max DD | OOS drop top 5 | Fee x2 PF / net |
|---|---|---:|---:|---:|---:|---:|---|
| OKX 4h BTC | partial 1R (half) | 0.52 | 44 | -1283 | 1708 | -1700 | 0.72 / -591 |
| OKX 4h BTC | pyramid 1R (+50%, once) | 1.60 | 44 | +4752 | 2827 | -3525 | 1.67 / +3586 |
| OKX 4h BTC | re-entry after stop | 1.67 | 44 | +3708 | 1283 | -1828 | 1.76 / +2816 |
| Binance 4h BTC | partial 1R (half) | 0.56 | 46 | -1146 | 1549 | -1556 | 0.76 / -510 |
| Binance 4h BTC | partial 2R (half) | 0.68 | 46 | -1031 | 1656 | -1700 | 0.96 / -93 |
| Binance 4h BTC | pyramid 1R (+50%, once) | 1.51 | 46 | +4180 | 3008 | -3705 | 1.58 / +3236 |
| Binance 4h BTC | re-entry after stop | 1.58 | 46 | +3369 | 1600 | -2162 | 1.70 / +2675 |
| Binance 4h BTC | break-even + partial 1R | 0.58 | 62 | -1321 | 1584 | -1733 | 0.62 / -1389 |
| Binance 4h BTC | break-even + re-entry | 2.26 | 61 | +5888 | 1393 | +229 | 2.07 / +4050 |
| Binance 1h BTC | partial 1R | 0.54 | 50 | -1364 | 1803 | -1773 | 0.57 / -1229 |
| Binance 1h BTC | pyramid 1R | 1.72 | 50 | +5495 | 1825 | -1982 | 1.67 / +4865 |
| Binance 1h BTC | re-entry after stop | 1.68 | 51 | +3720 | 1244 | -1438 | 1.68 / +3553 |

- **Partial exits hurt every dataset and coin** (OKX ETH 0.46, OKX SOL 0.47, Binance 1h 0.54):
  cutting half at 1R removes the large winners that carry this rule. Rejected.
- **Pyramiding raises net** on BTC (OKX +4,752, Binance +4,180, 1h +5,495) but roughly doubles
  max drawdown (2,827 vs 1,283 on OKX) and makes drop-top-5 much worse (-3,525 vs -1,827). Lower
  PF than break-even 1R and worse risk-adjusted result. Not adopted.
- **Re-entry after a stop**: nearly neutral on OKX 4h BTC (same PF/net), slightly more net on
  Binance 4h (+3,369 vs +3,195) with worse drop-top-5; on 1h it is below baseline (1.68 vs 1.72).
  Break-even + re-entry on Binance 4h has PF 2.26 vs 2.22 for break-even alone, but lower net
  (+5,888 vs +6,117) and fee-x2 net (+4,050 vs +4,210): no clear gain for the extra complexity.
  Not a strong lead; kept as an off-by-default option, not enabled in any profile.

## 5. Walk-forward

Rule: each year from 2021 to 2026 picks the candidate with the highest mean PF over all prior
years on Binance BTC 4h (candidates: baseline, break-even 1R, partial 1R, pyramid 1R, re-entry,
plan_user, plan_user_breakeven, tp_rr4, skip_monday, fixed_risk_2500_cap40).

| Year | Picked from prior years | PF that year | Net that year |
|---|---|---:|---:|
| 2021 | skip_monday | 1.73 | +1119 |
| 2022 | skip_monday | 2.07 | +915 |
| 2023 | fixed_risk_2500_cap40 | 8.90 | +682 |
| 2024 | fixed_risk_2500_cap40 | 1.13 | +271 |
| 2025 | fixed_risk_2500_cap40 | 1.04 | +51 |
| 2026 | fixed_risk_2500_cap40 | 2.40 | +1331 |

Total +4,368 with 6 of 6 years positive, but the selection changes with the candidate grid, the
prior-year PF is unstable and it picks small samples (6-22 trades a year); it is a sanity check,
not a recommendation. The fixed rule break-even 1R has 3/3 positive years and the strongest
2024-2026 out-of-sample on both data sources, so it stays the only candidate promoted (as a
separate paper profile).

## 6. Comparison with open-source and paid bots

| Tool | License / model | Good practices worth copying | Weakness / trap |
|---|---|---|---|
| Freqtrade | GPL-3.0, Python, active | Dry-run default with simulated wallet, persisted state, local backtesting, protections (stoploss guard, cooldown, max drawdown), Simple/Advanced UI, localhost REST API | Protections are off in backtests unless explicitly enabled; GPL |
| Hummingbot | Apache-2.0, Python | Paper connectors on live data, many exchanges | Backtester misses queue position, partial fills, funding, liquidation, slippage; old dashboard unmaintained ([review](https://cryptomarkets.tools/tools/hummingbot)) |
| Jesse | MIT core, live/paper paid plugin | Strong backtest, optimization, Monte Carlo, significance testing | Live and paper trading behind a paid licence ($899-999) ([pricing](https://jesse.trade/pricing)) |
| NautilusTrader | LGPL-3.0, Rust + Python | One code path for backtest, sandbox and live; explicit fill/fee/latency models | No open-source UI, single-node, v2 still RC; live diverges from simulation |
| QuantConnect LEAN | Apache-2.0, C#/Python | Same algorithm code for backtest and paper; local CLI | CLI needs a paid organisation tier; polished UI is hosted |
| 3Commas | Paid SaaS | DCA/grid templates, demo accounts, trailing | Paid tiers for risk limits; cloud keys and subscription |
| Cryptohopper | Paid SaaS ($29-129/mo) | Paper needs no API keys, real data | Optimistic simulated fills (unlimited volume, no wick realism) ([paper docs](https://docs.cryptohopper.com/docs/fundamentals/paper-trading)) |

Applied in this round: (1) every candidate is paper-only and state is persisted; (2) the
Auto Trading page shows the last candle clock and age, and stale data blocks new entries, a
practice Freqtrade/community bots treat as essential; (3) every research table states its
execution model and shows fee x2, drop-top-5 and the 10 bps fresh run instead of hiding them;
(4) Simple is the default view and Advanced holds the full detail, as FreqUI does; (5) API stays
on `127.0.0.1`, no exchange secrets. Avoided: protections that silently do not apply in
backtests (all candidates are explicit in the report), optimistic paper fills, and paid locks.

## What was not tested

- **2h** Binance timeframe and Binance 1h for ETH/SOL were not in the matrix.
- **1h fit side** is short (2023-03-25..2023-12-31) because of real Binance data holes; no clean
  longer 1h history was available from the free source in this round.
- **Funding cost** for perpetuals and **contract-size conversion** for non-BTC symbols: the same
  copied BTC instrument contract is used for ETH/SOL as in earlier rounds; absolute ETH/SOL nets
  are not directly comparable to BTC.
- **Quarter of live forward paper**: the break-even profile is ready but has zero forward trades
  so far; a quarter of unseen paper data is the next test.
- **Walk-forward with per-year re-fitting** beyond ranking the fixed candidates; the table above
  re-selects the candidate, not strategy parameters.

## Next action

Run `profiles/okx-breakeven/config.json` on paper for a full quarter with fresh public data and
compare its forward book with the default profile; keep the default profile unchanged until that
forward sample exists. Do not enable partial exits or the user's plan, and do not put real money on
any result here.
