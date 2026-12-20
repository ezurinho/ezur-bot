# History lab — walk-forward on years of old candles

The paper engine only sees live data. The history lab gives the bot memory:
it downloads years of old hourly candles from the free Binance public data
archive, searches a small parameter grid on old years, tests the winner on
later years it never saw, and saves the result as `config/history-memory.json`.

```bash
python -m server.history_lab --symbols BTCUSDT,ETHUSDT,SOLUSDT,BNBUSDT,XRPUSDT --interval 1h --start 2021-01 --end 2025-12
```

- Offline: no live engine, no orders, no paper database.
- Data: `data.binance.vision` monthly spot klines (cached in `data/history/binance/`).
- Costs: taker fee 5 bps per side + 2 bps slippage per side, 1% risk per trade.
- Rule: channel breakout of the previous N bars, stop 1.5–2.5 ATR, target 2R or 3R. Stop first when a bar touches stop and target.
- Grid: channel 20/55/100 x stop 1.5/2.5 x RR 2/3 (12 sets per split).
- Splits: train 2019..Y, test year Y, for Y = 2022, 2023, 2024, 2025 (expanding window).
- Preset: the winner of the last split is only enabled when the pooled out-of-sample result after fees is positive with at least 8 trades.

## Real result — run on 2026-12-20

BTCUSDT, ETHUSDT, SOLUSDT, BNBUSDT, XRPUSDT, 1h, 2021-01..2025-12
(43,810 candles each). Full output: `config/history-memory.json`.
API: `GET /api/history-lab`. Pre-registration hash of the decisions
(grid, splits, winner): `b0bb5593e7ee…`.

| Split | Trained on | Winner | BTC | ETH | SOL | BNB | XRP |
|---|---|---|---|---:|---:|---:|---:|---:|
| 2022 | 2019–2022 | ch 55, stop 2.5 ATR, RR 3 | +0.43% | +10.40% | +10.33% | +14.47% | +16.71% |
| 2023 | 2019–2023 | ch 55, stop 2.5 ATR, RR 3 | −1.43% | +3.58% | +30.29% | −28.69% | −22.20% |
| 2024 | 2019–2024 | ch 55, stop 2.5 ATR, RR 3 | +19.88% | +24.08% | −10.36% | +32.03% | −3.13% |
| 2025 | 2019–2025 | ch 100, stop 2.5 ATR, RR 3 | +8.79% | +22.36% | +40.32% | +5.82% | +1.16% |

Pooled out-of-sample: 2,438 trades, win rate 30.19%, profit factor 1.091,
net +174.85% (equity 1000 → 2748.52), max drawdown 33.73%, Sharpe 1.599.
Bootstrap test of the mean R (2,000 resamples): mean 0.0731R, p = 0.0195,
significant (edge above luck). 15 of 20 out-of-sample symbol-years are positive.

| Year | BTC | B&H | ETH | B&H | SOL | B&H | BNB | B&H | XRP | B&H |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2022 | +0.43% | −64.54% | +10.40% | −67.87% | +10.33% | −94.22% | +14.47% | −52.39% | +16.71% | −59.63% |
| 2023 | −1.43% | +155.80% | +3.58% | +91.10% | +30.29% | +918.22% | −28.69% | +26.90% | −22.20% | +81.86% |
| 2024 | +19.88% | +120.31% | +24.08% | +45.40% | −10.36% | +85.67% | +32.03% | +123.38% | −3.13% | +238.14% |
| 2025 | +8.79% | −7.15% | +22.36% | −11.66% | +40.32% | −35.26% | +5.82% | +21.88% | +1.16% | −12.71% |

Honest reading: the rule made money in 15 of 20 out-of-sample symbol-years
after fees with a low win rate (30%) and a 3R target. It lost to buy and hold
in the bull years and won in the down years. Max drawdown 33.7% is high for a
1% risk paper profile. The preset is enabled because the pooled out-of-sample
is positive and the bootstrap test is significant, but position risk stays at
the paper default; this is a research memory, not a promise.

## Files

- `server/history_lab.py` — download, indicators, backtest, walk-forward, bootstrap, memory, CLI.
- `config/history-memory.json` — memory written by the last run (winner params, rounds, curve, hash).
- `GET /api/history-lab` — read-only API for the dashboard card.
- `tests/test_history_lab.py`, `tests/test_round212.py` — parser, costs, grid, gate, bootstrap, real memory.
