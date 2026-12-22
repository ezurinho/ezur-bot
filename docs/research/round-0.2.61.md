# Round 0.2.61 — 4h / 1d trend as the paper default (multi-year OKX data)

> Update 0.2.63: the dataset hashes printed in this note were computed over the
> Windows CRLF working copy; the manifests and git blobs are now canonical LF
> on every OS, so the short hashes here differ from the current manifests.
> Rows, dates and every metric below are unchanged. See
> `docs/research/round-0.2.63.md` and `docs/research/okx-datasets-manifest.json`.

Question: the 15m `reference` strategy lost after fees (PF 0.42 in 180 days,
`docs/BACKTEST_REAL.md`). The 4h channel breakout was the only family that
looked positive. Is that edge still there across seven years, on five coins,
with a real taker fee, and on years the strategy never saw?

Paper research only: public market data, the engine's own CLI, no account, no
order, nothing touching the sealed holdout.

## Data (real OKX public candles)

`tools/fetch_okx_history.py` pages through `/api/v5/market/history-candles`
with the `after` cursor, checkpoints every 100-candle page and is resumable
after a network drop. Ten datasets, 2020-01-01 to 2026-12-20 (UTC), zero gaps:

| Dataset | Rows | First candle | Last candle | SHA-256 (short) |
|---|---:|---|---|---|
| BTC 4h | 15,276 | 2020-01-01 00:00 | 2026-12-20 20:00 | `9ba3a22a4eb2d923` |
| ETH 4h | 15,276 | 2020-01-01 00:00 | 2026-12-20 20:00 | `cd3c65f0eba5837c` |
| SOL 4h | 13,636 | 2020-09-14 04:00 | 2026-12-20 20:00 | `42cb34d239f2861f` |
| BNB 4h | 8,766 | 2022-08-11 12:00 | 2026-12-20 20:00 | `cca4ba98e67a030f` |
| XRP 4h | 15,276 | 2020-01-01 00:00 | 2026-12-20 20:00 | `c550da4445d54abe` |
| BTC / ETH / XRP 1d | 2,546 | 2020-01-01 | 2026-12-20 | manifest |
| SOL 1d | 2,274 | 2020-09-14 | 2026-12-20 | manifest |
| BNB 1d | 1,462 | 2022-08-11 | 2026-12-20 | manifest |

Full hashes, byte counts and ranges: `docs/research/okx-datasets-manifest.json`.
The CSVs are committed under `data/okx/`; parts and checkpoints are not.

## Method

- Engine: `python -m server.backtest` (the same `TradingEngine` the paper mode
  runs), config derived from the shipped `profiles/okx/config.json`.
- Costs: OKX taker fee `fee_taker_bps = 5` per side, explicit commission at 0,
  1 tick of slippage, next-open fills. No funding (the profile runs
  `funding: none`); spot-style research profile, no leverage.
- Risk: 0.5% per trade, 2% daily loss cap, 6 trades/day, `max_hold_bars = 1000`,
  `max_drawdown_pct = 20`, initial capital 25,000 USDT.
- 4h: `channel_trend` — 30-bar channel, SMA 200 filter, ADX(14) >= 25,
  3 ATR stop, 6R target (the shipped `config/okx-4h-trend.json` preset).
- 1d: `donchian` — 40-bar channel, 1.5 ATR stop, 2R target (the shipped
  `config/okx-daily.json` parameters) with the same risk and costs.
- Window: 2020-01-01 to 2026-12-01. Split at **2024-01-01**: in-sample
  2020-2023, out-of-sample 2024-01 to 2026-11. The sealed holdout
  (2026-12-01 onward) was never opened.
- Command: `python tools/run_okx_research.py` (10 runs, outputs in
  `docs/research/backtests/<SYM>_<tf>.json|txt`, compact summary in
  `docs/research/okx-round-report.json`).

## Results — 4h `channel_trend` (7 years, 5 bps per side)

| Coin | Trades | Win | PF | Net USDT | Max DD | IS PF (n) | OOS PF (n) | OOS net |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BTC | 94 | 28% | **1.92** | **+9,255** | 1,372 | 2.21 (50) | **1.67** (44) | +3,708 |
| ETH | 84 | 23% | 1.04 | +127 | 1,636 | 1.01 (49) | 1.06 (35) | +106 |
| SOL | 85 | 27% | 1.56 | +117 | 49 | 1.58 (43) | 1.55 (42) | +63 |
| BNB | 43 | 19% | 1.04 | +17 | 122 | 0.00 (7) | 1.14 (36) | +52 |
| XRP | 83 | 16% | 0.70 | -1 | 2 | 0.27 (45) | 1.12 (38) | 0 |

BTC, year by year (trades · PF · net USDT), from the CLI `--years` table:

| 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 (to Dec 1) |
|---|---|---|---|---|---|---|
| 18 · 2.70 · +2,179 | 15 · 2.14 · +1,756 | 8 · 2.09 · +941 | 9 · 1.75 · +670 | 20 · 1.65 · +1,565 | 13 · 1.31 · +556 | 11 · 2.18 · +1,587 |

Every one of the seven years is positive on BTC, and the fee bill is small
(324 USDT over 94 trades) because the strategy trades about one to twenty times
a year. SOL is positive in-sample and out-of-sample. ETH is flat (PF 1.04,
one bad 2024 of -796). BNB has only seven in-sample trades since its 4h history
starts in August 2022.

## Results — 1d `donchian` (channel 40, 1.5 ATR, 2R)

| Coin | Trades | Win | PF | Net USDT | Max DD | IS PF (n) | OOS PF (n) | OOS net |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BTC | 76 | 37% | 1.26 | +1,608 | 1,502 | 1.51 (43) | 1.02 (33) | +71 |
| ETH | 91 | 44% | 1.35 | +877 | 547 | 1.62 (54) | 1.09 (37) | +122 |
| SOL | 84 | 38% | 0.76 | -44 | 83 | 0.75 (51) | 0.77 (33) | -24 |
| BNB | 42 | 52% | 1.46 | +107 | 90 | 1.14 (9) | 1.49 (33) | +104 |
| XRP | 67 | 48% | 1.04 | 0 | 0 | 0.59 (39) | 1.37 (28) | 0 |

BTC daily: 2020 +1,526, 2021 +776, 2022 -244, 2023 -521, 2024 +36, 2025 -326,
2026 +361. Daily saved the account in the bad years of the 4h rule but gave
back most of it later; out-of-sample it is only break-even on BTC.

## Honest verdict

- **BTC 4h `channel_trend` is the one rule that held across the whole window**:
  positive in every calendar year, PF 1.67 out-of-sample after 5 bps per side
  and +3,708 USDT on a 25,000 account. That is why it is now the shipped paper
  default (`profiles/okx/config.json`, primary instrument BTC), with the 4h
  preset parameters, 5 bps taker fee, explicit commission at zero and the 15m
  promotion gate off (it would have cut the risk of a 4h profile to 25%).
- **It is a low-win-rate, fat-tail rule**: 28% wins, 6R target, average hold
  about 19 days, an 8-loss streak in-sample and out-of-sample, and the five
  best trades made 60% of the out-of-sample PnL. A bad year looks like a long
  row of small losses. Position sizing is 0.5% risk per trade, not more.
- **Not every coin works**: ETH flat, BNB too little in-sample history, XRP
  negative. The research config copies the BTC contract (`tick_value 1e-5`)
  to every coin, so for cheap coins like XRP the risk budget is not reached
  (average win 0.1 USDT) and their absolute PnL is not comparable; their PF is
  still informative. Do not read XRP's 0.70 as a verdict on the rule.
- **The daily version is a diversifier, not an upgrade**: BTC and ETH only
  break even out-of-sample; BNB and SOL history is short or negative. It stays
  available as `config/okx-daily.json`, not as the default.
- **What is not proven**: no funding costs (profile `funding: none`), no live
  forward book on 4h yet, and the sealed holdout stays sealed. This is paper
  evidence, not a promise of profit. The auto preset still waits for 10 closed
  trades before it steps the risk up (0.2.60 fix) and never changes the
  strategy.

## External sources checked

- Zenodo, *Simple Rule-Based Trading Strategies on Bitcoin and Ether* (2026-11-30):
  4h Donchian was the only family positive out-of-sample on both coins; 1h
  variants mostly lost after costs. https://zenodo.org/records/24689183
- AlphaProve, *Best timeframe for crypto day trading: 1m to 1d tested* (2026-12-19):
  15m/5m/1m rules lost every run after fees; only 4h and 1d runs were positive
  in the tested year. https://alphaprove.com/blog/best-timeframe-crypto-day-trading
- AlphaProve, *Does ADX help? A trend filter tested on Bitcoin* (2026-12-19):
  ADX(14) filter improved 4h trend rules on BTC; mixed on other coins and
  timeframes. https://alphaprove.com/blog/adx-strategy-bitcoin-backtest
- SpreadAtlas, *Best timeframe for crypto trading: 31,407 backtests* (2026-10-13):
  81% of 4h setups stayed above water with fee and one tick of slippage, against
  34% of 15m setups and 5% of 1m setups. https://spreadatlas.com/timeframes
- PerpRoom, *Donchian Breakout Made 22% on ETH. After Fees, -3%* (2026-11-17):
  1h versions paid 22-26% of capital in fees; 4h paid 6%. One year, negative
  after fees on BTC/ETH/SOL. https://perproom.com/posts/donchian-channel-breakout-strategy-backtest
- CoinQuant, *Best Timeframe for Crypto Trading* (2026-08-17): the fee column
  grows as the timeframe drops; only the daily version was positive.
  https://www.coinquant.ai/blog/best-timeframe-for-crypto-trading-strategies-1-minute-to-1-month-backtested
- Keel, *4-hour or daily signals for an ADX trend strategy* (2026-10-05): daily
  beat 4h on Sharpe in 6 of 8 matched sets, both positive after fees and
  funding. https://usekeel.io/strategies/questions/4-hour-or-daily-adx-trend-strategy-crypto
- MeritFunded, *Donchian breakout on Bitcoin: 2021-2026*: 4h Donchian +23.3%
  vs buy-and-hold +107.3%, PF 1.18, win rate 34%. Breakouts beat holding in
  drawdown, not in return. https://meritfunded.com/strategy-library/donchian-breakout-btc-usd

Free / paid tools compared while choosing the workflow:

| Tool | Model | Strength | Gap this repo covers |
|---|---|---|---|
| TradingView | freemium | fast chart research, big community | closed engine, no reproducible cost/holdout protocol |
| Keel | free plan (20 runs / 30 days), paid from $49/mo | Hyperliquid data, fees + funding included | none for OKX public data, no offline reproducibility |
| CoinQuant | paid | large strategy library, fee-aware reports | closed, no raw engine or data hashes |
| fxbacktest.app | free tier (limited history) | browser replay, no install | short history on free plan, manual execution |
| SpreadAtlas | public studies | 31,407 setups across timeframes | no custom strategy upload |
| ezur-bot (this repo) | free, local | own deterministic engine, resumable OKX fetch, hashed CSVs, sealed holdout, paper only | no funding cost model, no tick data |

## How to reproduce

```bash
python tools/fetch_okx_history.py --inst BTC-USDT --symbol BTC --bar 4H \
  --start 2020-01-01 --end 2026-12-21 --out data/okx/BTC_4h.csv --pause 0.25
python tools/run_okx_research.py
python -m server.backtest --dataset data/okx/BTC_4h.csv \
  --config profiles/okx/config.json --to 2026-12-01 --split 2024-01-01 --years
```

The live profile of the running app (`%LOCALAPPDATA%\ezur\profiles\okx`) is
not modified by any of this: new installs and fresh profiles read the shipped
`profiles/okx/config.json`; an existing profile keeps its own config until the
operator changes it.
