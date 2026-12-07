# Informe de la noche · 22–23 de noviembre de 2026

Everything that follows are numbers measured on this machine, not projections.

`profiles/okx` Profile: BTC-USDT, real OKX feed, `paper` mode, commission
0.049 per side, `fill_model=intrabar`, risk 0.75% per trade, 12 ops/day,
45 min break after 3 losses in a row, 5% drawdown guardian.

## 1 · The live session (real OKX data)

| Dato | Valor |
|---|---|
| Operaciones cerradas | 7 |
| Aciertos | 0 |
| Todas cerradas por | `stop` |
| P&L of the day | −714.84 USD (−2.86% of capital) |
| Equity | 24 285,16 USD desde 25 000 |
| Streak | 7 losses in a row |
| Last candle | 06:30 UTC, 15s old |

The bot is not broken: it is losing exactly as the harness warns it is losing.
The streak break did its job twice. At 05:41 UTC resumed after 45
minutes, took a trade, lost it and went back to the break. Without that pause
configurable would have spent 18 hours stuck without looking at the market, or would have
seguido martillando stops sin descanso.

Daily Loss Limit: 3% = $750. With −714.84 the remaining margin is
35 USD: the next stop closes the day. That is the risk system at work,
not a breakdown.

## 2 · Comparison of strategies on the same real CSV

`data/BTC_1m.csv` (600 OKX 1m sails, two sessions), same engine, same
costes, ordenado por esperanza en R:

| Estrategia | Ops | Acierto | PF | Esperanza | DD | Veredicto |
|---|---|---|---|---|---|---|
| reference | 7 | 14 % | 0,05 | −1,94 R | 247,32 | RECHAZADA |
| donchian | 6 | 0 % | 0,00 | −2,80 R | 254,06 | RECHAZADA |
| fade | 6 | 0 % | 0,00 | −4,10 R | 143,37 | RECHAZADA |
| null | 0 | — | — | without operations | 0.00 | REJECTED |

Doors that fail in all three: G4 (less than 80 operations), G5 (PF < 1.25 and
hope < +0.10 R), G6 (drawdown), G9/G10 (concentration), G11 (range
confidence of hope below zero) and G8 (costs ×2).

That `null` is also REJECTED is proof that the harness does not approve
inertia: a strategy that does not operate does not pass the significance filter.

## 3 · Simulation: 20 synthetic sessions × 300 candles

| Estrategia | Fill | Ops | Acierto | PF | Esperanza | P&L | Puertas que fallan |
|---|---|---|---|---|---|---|---|
| reference | next_open | 60 | 30 % | 0,20 | −0,78 R | −771,92 | G4 G5 G6 G9/G10 G11 G8 |
| reference | intrabar | 60 | 30 % | 0,20 | −0,78 R | −771,92 | G4 G5 G6 G9/G10 G11 G8 |
| donchian | next_open | 60 | 28 % | 0,27 | −0,77 R | −649,31 | G4 G5 G6 G9/G10 G11 G8 |
| donchian | intrabar | 60 | 28 % | 0,27 | −0,77 R | −649,31 | G4 G5 G6 G9/G10 G11 G8 |
| fade | next_open | 60 | 20 % | 0,18 | −0,90 R | −573,67 | G4 G5 G6 G9/G10 G11 G8 |
| fade | intrabar | 60 | 20 % | 0,18 | −0,90 R | −573,67 | G4 G5 G6 G9/G10 G11 G8 |

Dos lecturas honestas:

1. **On synthetic data no strategy should approve**, and none does.
   If any had passed G5 here, the problem would be the generator, not the genie.
2. In this simulation `next_open` and `intrabar` coincide to the nearest cent. It is not a
   fill model bug: `signal_price` does change the entry in the actual CSV
   (tested in `tests/test_parity.py`), but with synthetic bars without gaps
   Both routes run at the same price. The day the generator produces gaps,
   the difference will appear; the test that requires the adjustment to change something already exists.

## 4 · What was arranged tonight (and how it was found out)

| Failure | How it looked | State |
|---|---|---|
| Activating alerts in the interface did not activate anything | the test against a local webhook said "disabled" with the config in `enabled: true` | notifier rebuilt on save |
| «Live» with candles from hours ago | chip review against `last_bar_ts` | chip with real age |
| “Wait a little” for a streak that lasted until the next session | invented phrase | phrase with the real mechanism |
| Streak Pause Did Not Survive Reboot | `last_exit_ts` in memory only: undated lock | persisted in `kv`, with test |
| The laboratory table highlighted the "best" loser | comparison of 4 strategies all in red | highlighting demands hope > 0 |
| `/api/health` said `ok` with the dead feed | did not distinguish living process from living motor | `status`, `feed`, `last_bar_age_s` |
| Two threads writing to the same SQLite connection | «cannot commit - no transaction is active» | `RLock` + concurrency test |

##5 Conclusion

The measuring instrument is better: traceability per run, comparison of
strategies with doors in sight, backtest↔live parity, readings that do not
they flatter The strategy remains without demonstrable advantage in BTC 1m, and this report
he says with the same emphasis with which he would say the opposite.

The next thing most likely to change the result is no more interface:
is 5 m/15 m (less noise, less brutal costs per operation) and a strategy
with own hypothesis, measured with the same harness.
