# Research note - round 0.2.63 (2026-12-22)

Scope: audit the 0.2.61 OKX evidence, close the gaps in the resumable backfill
and the out-of-sample report, and add a local same-risk 15m comparison on a
year no parameter was fitted on. Paper data and paper engine only; no account,
no API key, no order.

## 1. What was checked from 0.2.61

`python tools/run_okx_research.py` was run again from the committed CSVs and
reproduced the 0.2.61 numbers to the decimal (BTC 4h 94 trades, PF 1.92,
+9,255 USDT, in-sample PF 2.21 on 50 trades, out-of-sample PF 1.67 on 44
trades, +3,708). The 11 committed datasets (ten 4h/1d plus the new 15m slice)
pass SHA-256, byte count, row count and first/last timestamp against their
manifests.

The 0.2.61 work was real, with three gaps fixed here:

1. The resume test stopped at a page boundary and never checked that a lost
   or truncated parts file could make a resumed run write an incomplete CSV.
2. `config/okx-daily.json` was a stale 15m-era file (commission 25.2279 per
   unit, no `timeframe: "1d"`, 1,000,000 USDT capital and 1% risk), so the
   doc's "available as `config/okx-daily.json`" was not usable.
3. The report had per-year rows only in the CLI text and no local 15m run
   with the real OKX taker fee.

## 2. Backfill hardening (`tools/fetch_okx_history.py`)

- `15m` is now a valid `--bar` (OKX `history-candles` supports 15m; limit kept
  at 100 per page, 20 requests / 2 s per IP per OKX docs, pause 0.12 s used).
- A checkpoint whose parts file is missing or shorter than `state["rows"]`, or
  whose cursor is outside the requested window, restarts from `end_ms` instead
  of resuming mid-history. Rows already present are kept by timestamp, so no
  downloaded candle is fetched or written twice.
- New verify mode: `tools/fetch_okx_history.py --verify <csv>` checks the CSV
  against its `.manifest.json` (SHA-256, bytes, header, rows, first/last
  timestamp, strictly increasing timestamps) and exits 1 on any mismatch.
- Tests (`tests/test_round262.py`): crash mid-page keeps the last checkpoint
  and the resume never requests a completed page again; lost and truncated
  parts files restart from the newest candle and still end with all rows; the
  verify mode passes all real datasets and rejects a tampered copy.

## 3. Split and unseen years (`tools/run_okx_research.py`)

- Chronological split unchanged: fit/select window 2020-01-03..2023-12-31
  (in-sample), validation 2024-01-01..2026-11-30 (out-of-sample, three unseen
  calendar years: 2024, 2025, 2026), sealed holdout from 2026-12-01 never
  opened. No parameter was re-fitted for this round.
- Costs unchanged: 5 bps taker fee per side, explicit commission 0, one tick
  slippage, next-open fills, 0.5% risk, 25,000 USDT start. Report schema v2
  adds per-year fees and an explicit `out_of_sample_years` block per run.
- 5 bps per side is the OKX regular taker fee for perpetual futures (0.05%).
  OKX regular spot taker is 0.10% (10 bps), so a spot reading would double the
  fee bill: BTC 4h would go from +9,255 to about +8,931 net (out-of-sample
  from +3,708 to about +3,514). The rule stays positive; the 15m result gets
  worse, not better.

### 4h `channel_trend` - 10 runs, split at 2024-01-01

| Coin | IS PF (n) | OOS PF (n) | OOS net | 2024 PF / net | 2025 PF / net | 2026 PF / net |
|---|---:|---:|---:|---:|---:|---:|
| BTC | 2.21 (50) | **1.67** (44) | **+3,708** | 1.65 / +1,565 | 1.31 / +556 | 2.18 / +1,587 |
| ETH | 1.01 (49) | 1.06 (35) | +106 | 0.33 / -796 | 1.52 / +253 | 6.02 / +649 |
| SOL | 1.58 (43) | 1.55 (42) | +63 | 0.75 / -9 | 2.19 / +66 | 1.27 / +6 |
| BNB | 0.00 (7) | 1.14 (36) | +52 | 1.55 / +45 | 0.75 / -54 | 1.81 / +61 |
| XRP | 0.27 (45) | 1.12 (38) | 0 | 1.31 / 0 | 0.68 / 0 | 4.46 / 0 |

### 1d `donchian` - same risk and costs

| Coin | IS PF (n) | OOS PF (n) | OOS net | 2024 PF / net | 2025 PF / net | 2026 PF / net |
|---|---:|---:|---:|---:|---:|---:|
| BTC | 1.51 (43) | 1.02 (33) | +71 | 1.02 / +36 | 0.50 / -326 | 1.34 / +361 |
| ETH | 1.62 (54) | 1.09 (37) | +122 | 0.57 / -254 | 1.09 / +46 | 2.96 / +329 |
| SOL | 0.75 (51) | 0.77 (33) | -24 | 0.59 / -17 | 0.54 / -23 | 2.22 / +16 |
| BNB | 1.14 (9) | 1.49 (33) | +104 | 0.89 / -8 | 1.81 / +68 | 1.74 / +44 |
| XRP | 0.59 (39) | 1.37 (28) | 0 | 2.71 / 0 | 0.72 / 0 | 2.97 / 0 |

BTC 4h per calendar year with fees: 2020 +2,179 (fees 42) · 2021 +1,756 (33) ·
2022 +941 (28) · 2023 +670 (27) · 2024 +1,565 (78) · 2025 +556 (65) ·
2026 +1,587 (51). Positive in all seven years, but out-of-sample the five
best trades still make 60% of the PnL and the 80% expectancy CI is slightly
below zero in 2025 (-1.03 R to the lower bound) despite the positive total.
The daily BTC rule lost in 2025 (-326, PF 0.50) and only breaks even across the
three unseen years (+71): diversifier, not an upgrade. SOL 1d is negative
out-of-sample; BNB's in-sample window has only 7-9 trades, so its out-of-sample
numbers are the first real test of that rule.

## 4. 15m check on an unseen year (2025 BTC)

Dataset: `data/okx/BTC_15m.csv`, 35,040 candles, 2025-01-01 00:00 to
2025-12-31 23:45 UTC, zero gaps, 2,525,085 bytes (canonical LF), SHA-256
`4102478a971e5e39...` (full hash in the manifest). Same risk brakes and 5 bps
taker fee + one tick slippage; strategy `reference` from the 15m preset
(fast 7 / slow 21, 6 ATR stop, 1.2R). Results (`docs/research/backtests/BTC_15m.*`):

| Rule, 2025 BTC | Trades | Win | PF | Gross | Fees | Net | Max DD |
|---|---:|---:|---:|---:|---:|---:|---:|
| 15m `reference` | 211 | 49% | 1.04 | +1,879 | **1,312** | +567 | **2,887** |
| 4h `channel_trend` | 13 | - | 1.31 | +622 | 65 | +556 | - |
| 1d `donchian` | 6 | - | 0.50 | -295 | 31 | -326 | - |

The 15m rule does not lose outright in this one year with the same brakes, but
70% of its gross profit is paid in fees, its net is one fifth of its own
drawdown (2,887 vs +567), it without the five best trades is -870, and the
earlier 180-day 15m `reference` run in `docs/BACKTEST_REAL.md` (to 2026-12-01,
5 bps) was PF 0.42 and -854.5. The 4h rule produced the same net with 16x
fewer trades and 20x less in fees. That is the case for keeping 4h/1d as the
paper default and 15m out of it.

## 5. Choosing 1d instead of 4h

`config/okx-daily.json` is now a current-schema paper profile: same risk as the
shipped profile (0.5% risk, 20% drawdown cap, 1000-bar max hold), 5 bps taker
fee, commission 0, promotion gate off, paper only (`live_enabled = false`),
`donchian` on `timeframe: "1d"` (40-bar channel, 1.5 ATR stop, 2R) and one
trade per day. `config/okx-daily-validation.json` is its validation mirror
with the brakes off. To use it on a **new** paper profile:

```bash
mkdir -p profiles/daily-1d && cp config/okx-daily.json profiles/daily-1d/config.json
python run.py --profile profiles/daily-1d
```

The shipped default (`profiles/okx/config.json`) remains 4h `channel_trend`;
existing profiles, the running app and `%LOCALAPPDATA%\ezur\profiles\okx` are
not touched.

## 6. Free and paid tools compared (kept from 0.2.61, re-checked)

| Tool | Model | Strength | Gap this repo covers |
|---|---|---|---|
| TradingView | freemium | fast chart research, big community | closed engine, no reproducible cost/holdout protocol |
| Keel | free plan (20 runs / 30 days), paid from $49/mo | Hyperliquid data, fees + funding included | no OKX public data, no offline reproducibility |
| CoinQuant | paid | large strategy library, fee-aware reports | closed, no raw engine or data hashes |
| fxbacktest.app | free tier (limited history) | browser replay, no install | short history on free tier, manual execution |
| SpreadAtlas | public studies | 31,407 setups across timeframes | no custom strategy upload |
| ezur-bot (this repo) | free, local | deterministic engine, resumable OKX fetch, verified hashed CSVs, sealed holdout, paper only | no funding cost model, no tick data, no live execution |

What was adopted from the research: 4h/1d instead of 15m for the default, real
taker fee in every preset, chronological out-of-sample split, fee-aware
per-year reporting, and resumable data fetching (needed for multi-year 4h and
15m histories). Not adopted: a funding model, tick data, a paid data plan, or
any live trading path.

## 7. Sources

- OKX API v5, Candlesticks history (`GET /api/v5/market/history-candles`,
  `after` cursor, 100 default / 300 max limit, 20 requests per 2 s per IP):
  https://www.okx.com/docs-v5/en/ - checked 2026-12-22.
- OKX trading fee schedule (regular user: spot maker 0.08% / taker 0.10%;
  perpetual futures maker 0.02% / taker 0.05%):
  https://www.okx.com/fees - checked 2026-12-22.
- Zenodo, *Simple Rule-Based Trading Strategies on Bitcoin and Ether* (2026-11-30):
  https://zenodo.org/records/24689183
- AlphaProve, *Best timeframe for crypto day trading: 1m to 1d tested* (2026-12-19):
  https://alphaprove.com/blog/best-timeframe-crypto-day-trading
- SpreadAtlas, *Best timeframe for crypto trading: 31,407 backtests* (2026-10-13):
  https://spreadatlas.com/timeframes
- PerpRoom, *Donchian Breakout Made 22% on ETH. After Fees, -3%* (2026-11-17):
  https://perproom.com/posts/donchian-channel-breakout-strategy-backtest
- Local 180-day 15m/4h study: `docs/BACKTEST_REAL.md` (15m `reference`: PF 0.42,
  -854.5 USDT after 5 bps).

## 8. Still not proven

- No funding cost (`funding: none`), no borrow/spot fee model beyond the taker
  fee, and 5 bps is the perpetual taker tier, not the 10 bps spot tier.
- No live 4h forward book yet; the sealed holdout stays sealed.
- The 15m comparison is one symbol and one unseen year; it shows a fee and
  drawdown problem, not a guarantee about every 15m strategy.
- The running app (0.2.26) and the shared `%LOCALAPPDATA%\ezur` profile were
  not touched; this release is verified offline, not against a live OKX feed.
