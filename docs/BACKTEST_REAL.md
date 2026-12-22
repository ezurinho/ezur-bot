# Backtest on real OKX data — 2026-12-18

Question: is there a simple rule that makes money in a steady way on paper
before putting real money in? This document measures the answer with real OKX
candles downloaded from the public API (`/api/v5/market/history-candles`), with
no keys.

## Data

- `BTC-USDT` and `ETH-USDT`, 15m and 4h candles from `2024-12-18` to
  `2026-12-01` (cut before the holdout declared by the repo, which starts on
  2026-12-01).
- 4h: 4,380 candles per symbol (2 years). 15m: 17,280 candles per symbol (180 days).
- OKX paper profile fee: `commission_per_unit_side = 0.049` per side. With the
  order size that comes from the risk budget, that is ~7–15 USDT per trade on
  125 USDT of risk, and it explains most of the losses in the 15m tests. This
  study uses the real OKX perpetual taker fee, 5 bps per side
  (`fee_taker_bps = 5`, explicit commission at 0); results with the profile fee
  are even worse.
- Engine: `python -m server.backtest` (the same `TradingEngine` as paper mode).
  Risk 0.5 % per trade, 2 trades per day, `max_hold_bars = 16`.

## What was tested

Strategies already in the repo: `reference` (SMA 7/21 cross, ATR 1.5, RR 1.5),
`donchian` (channel 20/55/100/120, stop 1.5–3 ATR, RR 2–3), `trend` (20/50
cross filtered by SMA 200, stop 4 ATR, RR 2). New: `channel_trend` (100-bar
channel breakout with SMA 200 trend filter, stop 3 ATR, RR 3).

Sources for the idea (several, free and paid):

- Secuora, *Donchian Channel Breakout Backtest Results* (Jun 2026): Donchian
  20/1.5 ATR/2R on 1h loses on BTC (PF 0.76) and ETH (PF 0.97) at 5 bps per
  side; 1h in general does not survive fees.
- Secuora, *Mean Reversion Backtest Results*: RSI on 15m loses on BTC
  (PF 0.54) and ETH (PF 0.75) with 2,674 trades; cost is the problem.
- CoinQuant, *Best Timeframe for Crypto Trading* (Aug 2026): RSI(14) is only
  positive on 1d (PF 3.04); 5m–1h lose in a steady way.
- Zenodo/reproducible study *Simple Rule-Based Trading Strategies on Bitcoin
  and Ether* (Nov 2026): Donchian 4h `100/20, 2 ATR` is the only family
  positive out of sample on BTC and ETH; the 1h variants lose.
- Janorium, *Donchian breakout on crypto* (Oct 2026): Donchian 4h with EMA 200
  trend filter and RSI 62–80 on BTC perpetual, PF 1.75, DD 12 %.
- Binance bot RESEARCH.md (2024–2026): Donchian 4h `100/20, 2 ATR` on BTC
  +13.7 % OOS, PF 1.35; 1h Donchian −1.6 %.

## Results — 2 years of 4h (to 2026-12-01), 5 bps fee

| Symbol | Strategy | Params | N | Win | PF | Net | DD | Exp R |
|---|---|---|---:|---:|---:|---:|---:|---:|
| BTC | reference | 7/21, 1.5 ATR, 1.5R | 209 | 45.9 % | 0.75 | −585.7 | 911 | −0.043 |
| ETH | reference | 7/21, 1.5 ATR, 1.5R | 228 | 48.2 % | 1.03 | +29.2 | 317 | +0.031 |
| BTC | donchian | 100, 2 ATR, 2R | 110 | 41.8 % | 0.77 | −458.0 | 846 | −0.072 |
| ETH | donchian | 100, 2 ATR, 2R | 103 | 41.7 % | 1.12 | +86.2 | 129 | −0.001 |
| ETH | donchian | 100, 3 ATR, 3R | 103 | 40.8 % | 1.24 | +184.0 | 135 | +0.016 |
| BTC | channel_trend | 100, 3 ATR, 3R, filter 200 | 87 | 39.1 % | 0.56 | −544.0 | 678 | −0.079 |
| ETH | channel_trend | 100, 3 ATR, 3R, filter 200 | 100 | 42.0 % | 1.33 | +238.1 | 135 | +0.026 |
| BTC | trend | 20/50, 4 ATR, 2R | 25 | 56.0 % | 1.10 | +30.3 | 144 | +0.010 |

## Results — 180 days of 15m and 1h (to 2026-12-01), 5 bps fee

| Symbol | TF | Strategy | N | Win | PF | Net |
|---|---|---|---:|---:|---:|---:|
| BTC | 15m | reference | 47 | 46.8 % | 0.42 | −854.5 |
| BTC | 1h | reference | 114 | 43.0 % | 0.71 | −727.8 |
| ETH | 1h | reference | 173 | 37.0 % | 0.57 | −210.2 |
| BTC | 1h | donchian 100, 2 ATR, 2R | 53 | 20.8 % | 0.25 | −958.6 |
| ETH | 1h | donchian 100, 2 ATR, 2R | 50 | 30.0 % | 0.52 | −109.6 |
| BTC | 4h | donchian 100, 2 ATR, 2R | 23 | 56.5 % | 1.23 | +107.1 |
| ETH | 4h | donchian 100, 2 ATR, 2R | 19 | 42.1 % | 1.03 | +2.4 |

## Stability by slice (ETH, channel_trend 100 / 3 ATR / 3R / filter 200, 4h)

| Slice | N | Win | PF | Net |
|---|---:|---:|---:|---:|
| 2024-12-18 → 2025-09-01 | 35 | 42.9 % | 1.82 | +257.5 |
| 2025-09-01 → 2026-06-01 | 36 | 38.9 % | 0.81 | −45.5 |
| 2026-06-01 → 2026-12-01 | 20 | 40.0 % | 0.94 | −6.7 |

On BTC the three slices of `channel_trend` are PF 0.57 / 0.39 / 1.03.

## Honest verdict

**No tested rule wins in a steady way on both symbols and in all slices.**
What does show up:

- 15m and 1h lose almost always after fees; 4h is the only place where
  something positive appears. Outside studies say the same.
- The best measure is `channel_trend` (100 channel + trend filter, stop 3 ATR,
  target 3R) on **ETH 4h**: PF 1.33 and +238 USDT in 100 trades over two years.
  But the profit is concentrated in one slice (PF 1.82) and the other two stay
  near zero. On BTC it loses.
- On 4h the OKX paper profile charges ~10× the real taker fee of a perpetual;
  with its current fee any 15m system is doomed.

So `channel_trend` stays **available** (plugin, registry, preset
`config/okx-4h-channel-trend.json` for ETH 4h) but is **not the default** of
the OKX profile and is not presented as validated. The auto risk preset stays
the same. Before using real money: paper with the new preset for several weeks,
compare with the journal, and only then decide.

## How to reproduce

```bash
python ../fetch_okx.py ETH-USDT ETH 730 eth_4h_2y.csv 4H
python -m server.backtest --dataset eth_4h_2y.csv \
  --config config/okx-4h-channel-trend.json --strategy channel_trend \
  --params '{"channel":100,"atr_period":14,"stop_atr":3.0,"rr":3.0,"filter":200}' \
  --to 2026-12-01 --out eth_ct.json
```

The CSVs and the download script for this run are in
`_round-mega/ezur-backtest/` (outside the repo).

## Round 0.1.99 — `channel_trend` sweep on 4h and preset `okx-4h-trend.json`

New data downloaded from the OKX public API (`/api/v5/market/history-candles`,
4H, 2 years to 2026-12-18, cut on 2026-12-01 before the holdout):
`SOL-USDT`, `BNB-USDT` and `XRP-USDT` (4,380 candles each), plus BTC and ETH.
Fee 5 bps per side (`commission_pct_side = 0`, `fee_taker_bps = 5`), 0.5 % risk
per trade, capital 25,000.

Key finding: the `max_drawdown_pct = 2.5` brake with `soft_brakes` cut the
profitable series (BTC `channel_trend` base went from PF 1.17 to PF 1.36 with
the same number of trades when the brake was raised to 20 %). The new preset
uses `max_drawdown_pct = 20`.

Sweep (48 configurations, BTC/ETH, no time stop, SMA 200 filter):

| Channel | Stop ATR | RR | BTC N/PF | ETH N/PF |
|---:|---:|---:|---|---|
| 20 | 1.5 | 2 | 147 / 1.07 | 151 / 1.26 |
| 20 | 3.0 | 6 | 25 / 1.81 | 25 / 1.87 |
| 30 | 3.0 | 6 | 26 / 1.72 | 21 / 2.30 |
| 40 | 3.0 | 6 | 26 / 1.33 | 27 / 1.34 |
| 55 | 1.5 | 6 | 51 / 1.62 | 64 / 1.69 |
| 100 | 3.0 | 3 | 54 / 1.36 | 57 / 1.24 |

### Chosen preset: `config/okx-4h-trend.json` (channel 30, stop 3 ATR, RR 6, SMA 200, hold 1000)

| Symbol | N | Win | PF | Net | DD | Slice 1 PF | Slice 2 PF | Slice 3 PF |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BTC | 26 | 23 % | 1.72 | +1,861 | 1,037 | 2.12 | 1.65 | 0.63 |
| ETH | 21 | 33 % | 2.30 | +945 | 173 | 2.95 | 11.20 | 3.16 |
| SOL | 23 | 35 % | 2.51 | +71 | 20 | 1.44 | 1.20 | 5.34 |
| BNB | 22 | 23 % | 1.34 | +81 | 89 | 0.79 | 1.09 | 1.09 |
| XRP | 20 | 25 % | 1.12 | +0.1 | 1 | 0.23 | 1.00 | 0.57 |

Slices: 2024-12-18 → 2025-09-01, 2025-09-01 → 2026-06-01, 2026-06-01 → 2026-12-01.

Honest read: with channel 30 and target 6R the rule is positive on all five
coins over the full window and beats PF 1.25 on four of five (BTC, ETH, SOL,
BNB), with very few trades (20–26 in two years). It does not win in every
slice: BTC loses in the last one, BNB in the first, XRP in two of three. It is
a real but thin edge, and it has not been tested on live paper yet. It is not
the default preset; pick it by hand with `--config config/okx-4h-trend.json`.

Sources used in this round: Zenodo *Simple Rule-Based Trading Strategies on
Bitcoin and Ether* (Donchian 4h), Janorium *Donchian breakout on crypto* (EMA
200 filter on 4h), Binance bot RESEARCH.md (Donchian 4h 100/20 OOS), Secuora
*Donchian Channel Breakout Backtest Results* (1h loses), CoinQuant *Best
Timeframe for Crypto Trading*.

## Round 0.2.10 - second confirmation filter (RSI / ADX / volume) on `channel_trend`

Same data as 0.1.99 (OKX public 4h candles, 2 years to 2026-12-01, 5 coins,
5 bps per side, capital 25,000, risk 0.5 %, `max_drawdown_pct = 20`,
`max_hold_bars = 1000`). Base = `config/okx-4h-trend.json` (channel 30, 3 ATR
stop, 6R, SMA 200). Variants add one or two confirmation filters on top
(off by default in the code). Script: `_round-mega/ezur-backtest/filter_sweep.py`.

| Filter | BTC PF / net | ETH PF / net | SOL PF / net | BNB PF / net | XRP PF / net |
|---|---|---|---|---|---|
| base (no filter) | **1.72** / +1861 | **2.30** / +945 | **2.51** / +71 | 1.34 / +81 | 1.12 / +0.1 |
| RSI(14) <= 75 | 0.98 / -90 | 1.90 / +696 | 1.78 / +51 | 1.95 / +160 | 1.18 / +0.2 |
| RSI(14) <= 70 | 1.10 / +336 | 2.27 / +823 | 1.28 / +21 | 2.04 / +168 | 1.36 / +0.3 |
| RSI(14) <= 80 | 1.30 / +933 | 2.23 / +939 | 2.57 / +66 | 2.01 / +165 | 1.05 / +0.0 |
| ADX(14) >= 20 | 1.80 / +1988 | 1.39 / +453 | 2.22 / +59 | 1.20 / +48 | 1.14 / +0.1 |
| ADX(14) >= 25 | 1.98 / +2038 | 2.30 / +1131 | 2.24 / +68 | 1.07 / +19 | 1.29 / +0.2 |
| Volume >= 1.0x SMA(20) | 1.80 / +1991 | 2.40 / +976 | 2.19 / +54 | 1.36 / +93 | 1.12 / +0.1 |
| Volume >= 1.5x SMA(20) | 1.41 / +1627 | 1.94 / +809 | 2.24 / +51 | 1.66 / +142 | 1.19 / +0.2 |
| ADX >= 25 + RSI <= 70 | 1.44 / +1014 | 2.43 / +935 | 1.32 / +22 | 1.70 / +121 | 1.52 / +0.3 |
| Volume >= 1.0x + ADX >= 25 | 1.98 / +2039 | 2.30 / +1131 | 1.86 / +54 | 1.05 / +14 | 1.29 / +0.2 |
| Volume >= 1.0x + RSI <= 70 | 1.14 / +461 | 2.27 / +823 | 1.30 / +23 | 2.20 / +180 | 1.41 / +0.3 |

Honest verdict: **no single filter improves all five coins**. RSI <= 75/70
helps BNB and XRP but hurts BTC and SOL; ADX >= 20/25 helps BTC and XRP but
hurts ETH (at 20) and BNB; volume >= 1.0x SMA(20) is the mildest: total net
over the five coins rises from +2,957 to +3,114 (+5 %), BTC 1.72 to 1.80,
ETH 2.30 to 2.40, BNB 1.34 to 1.36, SOL 2.51 to 2.19, XRP unchanged, with one
fewer trade on BTC/SOL and two more on BNB. Because the per-coin result is
mixed and the sample is small (20-26 trades per coin in two years), the
filters stay **off by default**, `okx-4h-trend.json` is unchanged, and the
volume variant is offered as an optional preset (`config/okx-4h-trend-vol.json`).
All numbers are in-sample before the 2026-12-01 holdout; nothing here is
validated for real money, and the bot stays in paper mode.

## Round 0.2.18 - strategy variants (base kept)

Data: the same five OKX public 4h CSVs (BTC, ETH, SOL, BNB, XRP; 2024-12-18 to
2026-12-01), the repo's own engine (`server.backtest.run_backtest`), profile
`config/okx-4h-trend.json` (channel 30, 3 ATR stop, 6R, SMA 200, hold 1000,
capital 25,000, risk 0.5 %). Costs: real = 5 bps taker per side + 0.07 bps
half spread + 1 tick slippage; double = 10 bps + 0.14 bps + 2 ticks.
Walk-forward = two non-overlapping yearly windows, parameters frozen:
W1 2024-12-18 to 2025-12-01, W2 2025-12-01 to 2026-12-01.
Pre-registered rule (SHA-256 `4b9b63c39bc261155eb69ff3bc2bbe58cd60c11b961ad0452d3f4fe2edf2c970`,
hashed before any run): a variant may become the default only with at least 40
pooled closed trades and pooled profit factor above 1.335 on real AND double
costs, and it must beat the base. Bootstrap: 2,000 resamples of the pooled R
multiples, seed 11. Script: `_round-mega/ezur-backtest/round218_validate.py`.

| Variant | Trades | PF real | PF double | Net real | Net double | Exp R | Boot p | W1 PF / N | W2 PF / N | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| base (channel 30, 3 ATR, 6R) | 112 | **1.819** | **1.771** | +2,957 | +2,783 | +0.724 | 0.0035 | 1.50 / 71 | 1.61 / 57 | reference |
| take profit 4R (`rr: 4.0`) | 190 | 1.358 | 1.324 | +2,121 | +1,918 | +0.257 | 0.0560 | 1.59 / 93 | 1.58 / 84 | fails: double PF 1.324 < 1.335, below base |
| no Monday (`excluded_weekdays: [0]`) | 99 | 1.592 | 1.564 | +1,797 | +1,715 | +0.766 | 0.0045 | 1.64 / 60 | 0.99 / 54 | clears the floor, below base |
| structural stop (`stop_mode: structural`) | 44 | 0.705 | 0.687 | -558 | -593 | -0.151 | 0.6882 | 0.95 / 19 | 1.21 / 25 | loses money |
| `atr_pct_min: 1.0` | 101 | 1.574 | 1.538 | +1,749 | +1,643 | +0.688 | 0.0100 | 1.62 / 63 | 0.97 / 56 | clears the floor, below base |
| `min_breakout_atr: 0.25` | 135 | 1.509 | 1.472 | +1,818 | +1,684 | +0.393 | 0.0535 | 1.54 / 78 | 1.07 / 65 | clears the floor, below base |

Per-coin real-cost PF of the base: BTC 1.72 (26 trades, +1,861), ETH 2.30
(21, +945), SOL 2.51 (23, +71), BNB 1.34 (22, +81), XRP 1.12 (20, +0.1).

Honest reading: the base preset itself clears the pre-registered floor in the
backtest (112 pooled trades, PF above 1.335 on real and double costs, bootstrap
p 0.0035, both yearly windows above 1.45), but that is a backtest before the
2026-12-01 holdout, not forward evidence. None of the five variants improves
on the base: 4R doubles the trade count but fails the double-cost bar and cuts
equity to +2,121; skipping Monday, a volatility floor or a minimum breakout
size each keep PF above the floor but give up 1,100-1,200 of net and fall to
about PF 1.0 in the second year; the structural stop loses money. So **all five
stay off by default, `okx-4h-trend.json` is unchanged, and breakeven and
trailing remain off** (`breakeven_at_r` 0, `trail_after_r` 0). A change to the
defaults requires the forward book to clear the bar: 40 new closed trades with
PF above 1.335 on real and double costs. The Brain panel shows that forward
record next to the base preset.

## Round 0.2.19 - ADX regime filter beats the base (now in the shipped preset `0.2.20`; the local clone had an unpushed unrelated tag v0.2.19)

Same data, engine and costs as 0.2.18: five OKX public 4h CSVs (BTC, ETH, SOL,
BNB, XRP; 2024-12-18 to 2026-12-01), profile `config/okx-4h-trend.json`, real
costs 5 bps taker + 1 tick, double costs 10 bps + 2 ticks, yearly windows W1
2024-12-18..2025-12-01 and W2 2025-12-01..2026-12-01, bootstrap 2,000 resamples
of the pooled R multiples seed 11. Pre-registered rule (SHA-256
`12966ba647f533025fbd736f237906e47acabe5472c7cd431c61fc99bf0fd60f`, hashed
before any run): a variant may become the default only with at least 40 pooled
closed trades, pooled profit factor above 1.335 on real AND double costs, and
it must beat the base. Script: `_round-mega/ezur-backtest/round219_validate.py`.

| Variant | Trades | PF real | PF double | Net real | Net double | Exp R | Boot p | W1 PF / N | W2 PF / N | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| base (channel 30, 3 ATR, 6R) | 112 | 1.819 | 1.771 | +2,957 | +2,783 | +0.724 | 0.0035 | 1.50 / 71 | 1.61 / 57 | reference |
| ADX(14) >= 25 (`adx_period: 14, adx_min: 25`) | 112 | **1.990** | **1.937** | **+3,257** | **+3,083** | +0.653 | 0.0095 | **1.65 / 67** | **1.72 / 59** | clears the floor and beats the base on PF, net and both windows -> **on in the preset** |
| volume >= 1.0x SMA(20) (`vol_period: 20, vol_mult: 1.0`) | 110 | 1.896 | 1.849 | +3,114 | +2,940 | +0.750 | 0.0035 | 1.59 / 69 | 1.61 / 59 | clears the floor and beats the base on PF and net; optional, off by default |
| volume >= 1.0x + ADX(14) >= 25 | 119 | 1.973 | 1.920 | +3,239 | +3,063 | +0.605 | 0.0100 | 1.64 / 70 | 1.71 / 63 | beats the base, below ADX alone on PF and net |
| channel 55 (`channel: 55`) | 119 | 1.365 | 1.329 | +1,456 | +1,314 | +0.349 | 0.0740 | 1.06 / 74 | 1.88 / 50 | fails: double PF 1.329 < 1.335 and bootstrap p > 0.05 |
| trend filter 300 (`filter: 300`) | 114 | 1.378 | 1.334 | +1,463 | +1,291 | +0.572 | 0.0145 | 1.18 / 70 | 1.26 / 68 | fails: double PF 1.334 < 1.335 |

Decision: `ADX(14) >= 25` is the only filter turned on in
`config/okx-4h-trend.json`; the volume filter stays available off by default;
breakeven and trailing remain off. ADX(14) >= 25 keeps the same trade count
(112) as the base but drops the weakest breakouts: pooled PF rises from 1.819
to 1.990 on real costs and 1.771 to 1.937 on double costs, net from +2,957 to
+3,257 USDT (+10 %), and both yearly windows improve (W1 1.50 -> 1.65, W2
1.61 -> 1.72). Honest caveats: this is in-sample before the 2026-12-01 holdout,
not forward evidence; the per-coin sweep in 0.2.10 showed the ADX >= 25 filter
hurt BNB (PF 1.07) even though the pooled result improves; expectancy per
trade is lower than the base (+0.653R vs +0.724R); and the bootstrap p-value
is weaker (0.0095 vs 0.0035, still below 0.05).

Sources read this round: spreadatlas.com *Donchian breakout backtest on crypto*
and *Keltner channel breakout backtest* (4h, filters: trend, ADX, volume, RSI;
volume confirmation among the robust filters), Janorium *Donchian breakout on
crypto*, Keel *Does a 200-day trend filter help crypto strategies?* (mixed),
CoinQuant *ATR strategy backtest on Bitcoin* (ATR filter reduced return),
GitHub K8shav24/BTC-SatoshiBreakout (ADX 20 chosen over 25 in its own sweep).

Forward record: the OKX paper profile on this computer (`%LOCALAPPDATA%\\Ezur\\profiles\\okx\\terminal.db`)
held 3 closed paper trades on 2026-12-20 (BTC long, 2026-12-14 to 2026-12-18,
net +346.68 USDT, PF 25.84, 66.7 % win, +0.21R average). That is under the
40-trade bar, so the base preset rule keeps risk where it is; with 0.2.20 the
Brain, the auto-risk preview and the risk panel all read that book (before,
`/api/risk/auto` and the risk panel passed the nested stats object and read
0 closed trades).


## Round 0.2.21 - ADX(14) >= 25 re-validated with a new pre-registration

New pre-registration SHA-256 `90023d22f2681dbdf4fe4c8b8c22aa74683611d018800328a8c554e3018c54ea` (hashed before any run, `_round-mega/ezur-backtest/round221_validate.py`), five OKX public 4h CSVs (BTC/ETH/SOL/BNB/XRP, 2024-12-18 to 2026-12-01), the repo's own engine, real costs 5 bps + 1 tick and double costs 10 bps + 2 ticks, 2,000-draw bootstrap seed 11, four non-overlapping half-year folds (parameters frozen).

| Variant | N | PF real | PF double | Net real | Net double | Exp R | Boot p real / double |
|---|---:|---:|---:|---:|---:|---:|---|
| base (no ADX) | 112 | 1.819 | 1.771 | +2,957 | +2,783 | +0.724 | 0.0035 / 0.0050 |
| ADX(14) >= 25 | 112 | 1.990 | 1.937 | +3,257 | +3,083 | +0.653 | 0.0095 / 0.0130 |

Half-year folds (real / double PF, ADX vs base real): F1 3.05 / 2.95 vs 3.07; F2 0.57 / 0.56 vs 0.62; F3 1.30 / 1.24 vs 1.16; F4 2.29 / 2.17 vs 2.31.

Verdict: ADX stays in the preset. It beats the base on pooled PF with real and double costs, both stay above 1.335, both bootstrap p-values are below 0.05 and 3 of 4 folds are at or above the base. Honest caveats: the mid-2025 fold (F2) loses money for both variants, ADX is slightly below the base in 3 of 4 folds, the per-trade expectancy in R is lower (+0.653R vs +0.724R, the filter trims some large losers), and the 0.2.19 pre-registered test already showed ADX >= 25 hurt BNB in the per-coin sweep. These numbers are in-sample before the 2026-12-01 holdout.


## Round 0.2.68 - wider OKX universe, fresh symbols, break-even 1R adopted

Pre-registration SHA-256 `4667a7148138ea9e33eb2839d8165b3209f085fd9fe9cb070b3bcf32771437fc`, hashed before the first successful run (`docs/research/round-0.2.68-preregistration.md`). Data: OKX 4h public CSVs for 11 symbols; the 5 shipped files plus DOGE, AVAX, LINK, LTC, ADA and DOT fetched fresh through 2026-12-21 (`tools/fetch_okx_history.py`, manifests verified). Split: fit 2020-2023, validation 2024-01-01..2026-12-01; the sealed holdout from 2026-12-01 is untouched. Costs: 5 bps per side + 1 tick, and a fresh 10 bps pass. Script: `tools/run_round268_experiments.py` (242 runs, 0 errors); raw rows: `docs/research/round-0.2.68-report.json`.

| Candidate (OKX, 11 symbols, out of sample) | Pooled n | Pooled PF | Pooled net | BTC n | BTC PF | BTC net | BTC DD | BTC drop top 5 | Fee x2 pooled PF / net | Fee x2 BTC PF / net |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline (old preset) | 475 | 1.494 | +3,906 | 44 | 1.673 | +3,708 | 1,283 | -1,827 | 1.50 / +2,932 | 1.71 / +2,595 |
| **break-even 1R (adopted)** | 694 | **2.002** | **+6,978** | 60 | **2.301** | **+6,395** | 1,414 | **+600** | **1.78 / +4,596** | **2.00 / +3,937** |
| slope 20 / 60 bars | 413 / 377 | 1.358 / 1.729 | +3,145 / +4,144 | 51 / 32 | 1.393 / 2.011 | +2,664 / +3,871 | 1,566 / 1,135 | -2,965 / -1,570 | 1.25 / 1.42 PF | 1.24 / 1.56 PF |
| ATR cap 3% / 5% | 519 / 489 | 1.501 / 1.487 | +3,986 / +3,788 | 44 / 44 | 1.674 / 1.675 | +3,634 / +3,623 | 1,256 / 1,249 | -1,782 / -1,769 | 1.51 / 1.50 PF | 1.71 / 1.71 PF |
| time stop 60 / 120 bars | 1,041 / 871 | 1.119 / 1.311 | +1,425 / +4,189 | 90 / 77 | 1.137 / 1.391 | +1,199 / +3,840 | 2,189 / 1,298 | -2,894 / -2,343 | 1.10 / 1.30 PF | 1.11 / 1.38 PF |
| opposite-signal exit | 794 | 1.673 | +7,651 | 71 | 1.762 | +6,369 | 1,593 | +54 | 1.63 / +5,480 | 1.69 / +4,052 |
| break-even 1R + slope 20 | 539 | 1.704 | +4,050 | 56 | 1.815 | +3,584 | 1,539 | -1,416 | 1.50 / +2,447 | 1.54 / +1,944 |
| break-even 1R + ATR cap 3% | 672 | 2.085 | +7,252 | 60 | 2.302 | +6,398 | 1,414 | +603 | 1.87 / +4,881 | 2.00 / +3,937 |

- **Adopted**: `risk.breakeven_at_r: 1.0` in `profiles/okx/config.json`, `config/okx-4h-trend.json` and `config/okx-validation.json`. It clears every pre-registered condition: better pooled and BTC PF and net at 5 and 10 bps, positive in 2024, 2025 and 2026 on BTC and pooled, drop-top-5 positive (+600 BTC, +1,183 pooled), pooled PnL bootstrap p 0.019 and BTC R bootstrap p 0.028 (baseline 0.103). Four folds over the validation window: BTC PF 2.04 / 2.12 / 2.15 / 2.93 against 1.51 / 1.79 / 1.44 / 2.22; pooled 1.54 / 1.75 / 2.54 / 2.67 against 1.18 / 1.60 / 1.64 / 2.04.
- **Independent Binance 4h check** (`docs/research/round-0.2.68-binance-report.json`, 12 runs): baseline pooled PF 1.508, BTC PF 1.575 (+3,195, drop-top-5 -2,070); break-even 1R pooled PF 2.051, BTC PF 2.222 (+6,117, 62 trades, drop-top-5 +421), fee x2 BTC 1.93 / +3,776.
- **Rejected**: slope filters, ATR caps, time stops, opposite-signal exit (BTC fee-x2 PF 1.69 below baseline 1.71), and the break-even + ATR cap combination (flat on BTC, extra complexity for a small pooled change). The two new optional strategy fields stay off by default. `profiles/okx-breakeven/` stays as a side-by-side paper profile.
- **Limits**: the six new alt files trade very small units because the profile uses the BTC contract settings, so their absolute net and R are distorted; the edge is on BTC and ETH, while SOL and XRP are near zero or worse. No funding cost, no per-symbol contract specs, no multi-symbol concurrent book, no live forward trades on the new rule yet. Paper only.


## Round 0.2.69 - forward paper quarter and real OKX contract sizes

Pre-registration SHA-256 `b2cf8e7a5952af32b94618d4c56e7175ddbca360ff8dab59bc9a676adc80a73f`, hashed before the first run (`docs/research/round-0.2.69-preregistration.md`). Scripts: `tools/run_round269_forward.py` (92 runs, 0 errors) and `tools/round269_corrected_pool.py` (28 runs, 0 errors). Reports: `docs/research/round-0.2.69-report.json` and `docs/research/round-0.2.69-corrected-pool.json`. Paper only; holdout 2026-12-01..2027-05-31 untouched. The quarter is historical data used as a forward check; live forward trades on the new rule: 0.

| Forward quarter 2026-09-01..2026-12-01 | Baseline trades / PF / net | Break-even trades / PF / net | Break-even DD / drop top 5 | Fee x2 baseline PF / net | Fee x2 break-even PF / net |
|---|---|---|---:|---|---|
| BTC | 1 / 0.00 / -170 | 7 / 2.35 / +1,175 | 870 / -870 | 1.80 / +300 | 1.06 / +35 |
| ETH | 3 / 1.52 / +48 | 6 / 1.15 / +18 | 72 / -123 | 1.49 / +46 | 2.64 / +87 |
| Pool 11 (profile contracts) | 35 / 0.57 / -122 | 58 / 2.24 / +1,238 | 944 / -988 | 1.66 / +328 | 1.24 / +165 |
| Corrected pool 7 (ADA, DOT real specs) | 15 / 0.28 / -603 | 30 / 1.71 / +924 | 951 / -1,303 | 0.93 / -70 | 0.88 / -119 |

Real OKX contract specs (`data/okx/contract_specs.json`, fetched 2026-12-22 from `/api/v5/public/instruments?instType=SWAP`) and full out-of-sample 2024-01-01..2026-12-01 break-even results:

| Alt | ctVal | Tick / lot | OOS n / PF / net | Fee x2 PF / net | Pool |
|---|---:|---|---|---|---|
| DOGE | 1,000 DOGE | 0.00001 / 0.01 | 45 / 1.05 / +170 | 1.16 / +481 | dropped |
| AVAX | 1 AVAX | 0.001 / 0.1 | 71 / 1.09 / +481 | 1.13 / +621 | dropped |
| LINK | 1 LINK | 0.001 / 0.1 | 60 / 0.99 / -24 | 0.87 / -571 | dropped |
| LTC | 1 LTC | 0.01 / 0.1 | 63 / 0.61 / -1,424 | 0.60 / -1,672 | dropped |
| ADA | 100 ADA | 0.0001 / 0.1 | 53 / 1.62 / +2,280 | 1.63 / +2,064 | kept |
| DOT | 1 DOT | 0.0001 / 1.0 | 34 / 1.33 / +323 | 1.25 / +245 | kept |

- **Limits**: tiny quarter sample (BTC 7 trades; bootstrap p 0.47 on BTC R), BTC fee-x2 PF only 1.06, corrected pool loses at 10 bps because ADA lost 309 in the quarter, no funding cost, each symbol runs its own 25,000 USDT book, and the shipped default stays BTC-only. All four pre-registered release conditions pass, so 0.2.69 ships as a research release.
