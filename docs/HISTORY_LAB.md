# History lab — walk-forward on years of old candles

The paper engine only sees live data. The history lab gives the bot memory:
it downloads years of old hourly candles from the free Binance public data
archive, searches a small parameter grid on old years, tests the winner on
later years it never saw, and saves the result as `config/history-memory.json`.

```bash
python -m server.history_lab --symbols BTCUSDT,ETHUSDT --interval 1h --start 2019-01 --end 2025-12
```

- Offline: no live engine, no orders, no paper database.
- Data: `data.binance.vision` monthly spot klines (cached in `data/history/binance/`).
- Costs: taker fee 5 bps per side + 2 bps slippage per side, 1% risk per trade.
- Rule: channel breakout of the previous N bars, stop 1.5–2.5 ATR, target 2R or 3R. Stop first when a bar touches stop and target.
- Grid: channel 20/55/100 x stop 1.5/2.5 x RR 2/3 (12 sets per split).
- Splits: train 2019..Y, test year Y, for Y = 2022, 2023, 2024, 2025 (expanding window).
- Preset: the winner of the last split is only enabled when the pooled out-of-sample result after fees is positive with at least 8 trades.

## Real result — run on 2026-12-19

BTCUSDT + ETHUSDT, 1h, 2019-01..2025-12 (61,309 candles each, 168 monthly files, 0 missing).
Runtime: 37 s on this PC. Full output: `config/history-memory.json`. API: `GET /api/history-lab`.

| Split | Trained on | Winner | BTCUSDT | ETHUSDT |
|---|---|---|---|---:|---:|
| 2022 | 2019–2022 | ch 20, stop 2.5 ATR, RR 3 | +11.05% (147 trades, DD 11.2%) | +0.57% (164, DD 26.7%) |
| 2023 | 2019–2023 | ch 55, stop 2.5 ATR, RR 3 | −1.43% (125, DD 18.4%) | +3.58% (118, DD 17.9%) |
| 2024 | 2019–2024 | ch 55, stop 2.5 ATR, RR 3 | +19.88% (142, DD 11.0%) | +24.08% (130, DD 17.6%) |
| 2025 | 2019–2025 | ch 100, stop 2.5 ATR, RR 3 | +8.79% (108, DD 10.2%) | +22.36% (101, DD 10.4%) |

Pooled out-of-sample: 1,035 trades, win rate 30.9%, profit factor 1.11,
net +88.89% (equity 1000 → 1888.9), max drawdown 28.4%, Sharpe 1.01.

Year by year vs buy and hold (out-of-sample only):

| Year | BTCUSDT | Buy & hold | ETHUSDT | Buy & hold |
|---|---:|---:|---:|---:|
| 2022 | +11.05% | −64.54% | +0.57% | −67.87% |
| 2023 | −1.43% | +155.80% | +3.58% | +91.10% |
| 2024 | +19.88% | +120.31% | +24.08% | +45.40% |
| 2025 | +8.79% | −7.15% | +22.36% | −11.66% |

Honest reading: the rule made money in 7 of 8 out-of-sample symbol-years
after fees, with low win rate (31%) and a 3R target; it lost to buy and hold
in the two bull years (2023, 2024) and beat it in the down years (2022, 2025).
Max drawdown 28.4% is high for a 1% risk paper profile. The preset is enabled
because the pooled out-of-sample is positive, but position risk stays at the
paper default; this is a research memory, not a promise.

## Files

- `server/history_lab.py` — download, indicators, backtest, walk-forward, memory, CLI.
- `config/history-memory.json` — memory written by the last run (winner params, rounds, curve).
- `GET /api/history-lab` — read-only API for the dashboard.
- `tests/test_history_lab.py` — parser, costs, grid, preset gate, real memory check.
