# Decisiones pendientes (Fase 0)

Gate **P0**: without these ADR closed, Phase 4 does not begin. A holdout
evaluated with criteria that later change is not a holdout.

Each ADR needs: decision, discarded alternative, reason and date. While
say `PENDIENTE`, the system can operate in simulation but cannot produce
valid evidence.

## ADR 0.1 — Market and instruments

| Field | Value |
|---|---|
| Estado | PENDIENTE |
| Instrumento primario | — |
| Instrumentos de contexto | — |
| Alternativa descartada | — |
| Motivo | — |
| Minimum criteria | ≥ 12 months of history with real volume |

## ADR 0.2 — Data source

| Field | Value |
|---|---|
| Estado | CERRADO (2026-11-27) |
| Supplier | Binance Vision (`data.binance.vision`) for historical; OKX Public API for Paper and Confirmation |
| Granularity | 1 minute; tick is postponed to the execution phase |
| Cost | 0: public data, without key or quota; storage and download time only |
| Documented contracts and expirations | Spot `BTCUSDT` (no expiration); `BTCUSDT` perpetual CU (no expiration, funding 8 h); quarterly `BTCUSDT_YYMMDD` (last Friday of Mar/Jun/Sep/Dec, 08:00 UTC) |
| Discarded alternative | OKX as the sole historical source; Binance API for vivo; payment vendors (Kaiko, Tardis, Amberdata, Crypto Lake); immediate tick |
| Reason | It is the only free source, verifiable by checksum and with sufficient history for 2020-2026; unlocks G1/G3/G14 and allows you to verify rolls with real contracts |
| Minimum criteria | ≥ 12 months of history with real volume (ADR 0.1); the canonical window is 2020-01-01 → present |

**Context.** The data grade is 3/10: the bot measures on synthetic candles and CSV, and the README itself says so. The OKX public API delivers hundreds of candles per call, enough for the chart and 4h backfill, but not enough to validate a daily trend. `api.binance.com` answers 451/403 from this region; `data.binance.vision` does respond and publishes monthly ZIPs with its `.CHECKSUM`. It has already been measured: 3,591,915 1 m candles of `BTCUSDT` between 2020-01-01 and 2026-10-31, 2,496 candles per day and no days absent. G1/G3/G14 remain "not measurable" because the synthetic dataset cannot pass the validator with real data or verify rolls.

**Decision.**

1. **Two venues, one dataset.** The long history is downloaded from **Binance Vision**; the paper feed is still **OKX**. The reason is not preference: Binance doesn't let you use its API from here, and OKX doesn't deliver 1m years without tens of thousands of requests. Vision is used only to build the dataset; OKX is used for live and to confirm that the history has not drifted.
2. **Coverage.** Spot `BTCUSDT`, perpetual UM `BTCUSDT` and quarterly `BTCUSDT_YYMMDD`. 1 minute base; 15 m, 1 h, 4 h and 1 D are obtained with the deterministic `resample` that already exists. Canonical window: **2020-01-01 → present**; 2017-08 to 2019-12 remains as optional context and is not used for doors or holdout.
3. **Normalized symbol.** In the bot's CSV the symbol is `BTC-USDT` for spot and perpetual; the exact vendor symbol (`BTCUSDT`, `BTCUSDT_YYMMDD`) lives in the manifest. This way the engine does not learn exchange names and the same dataset works for OKX and Binance.
4. **Manifest and hash.** Each dataset carries a `manifest.json` with vendor, URLs, checksums, market, symbols, interval, range, rows, gaps, rolls, funding coverage, construction date and code version. `dataset_id` is still the SHA-256 of the CSV (ledger support); the manifest adds its own `manifest_sha256`. A dataset without a manifest is not valid for a verdict.
5. **Rolls with real contracts, not a synthetic series.** For quarterly contracts, each contract is downloaded separately and a continuous series is built with an explicit roll ledger**: the expiring contract is closed and the next one is opened on the same bar, with commission and slippage on both sides; The event is in the manifest with symbols, prices and cost. The series that the signals see is **unadjusted**; the adjusted one, if used, is for the graph only. So G3 can verify continuity against actual contracts instead of answering "no rolls to verify."
6. **Roll policy.** Expiration on the last Friday of March, June, September and December at 08:00 UTC. Roll **T-3 days at 08:00 UTC**. If the incoming contract has no bars in the window, the roll is rejected and documented; it is not filled.
7. **Funding and mark price.** `fundingRate` and `markPriceKlines` are downloaded from the UM. The dataset includes them; Whether the engine charges them or not is ADR 0.6, not this one.
8. **Basis between venues.** The history is from Binance and the paper from OKX; the price difference is measured (see quality) and the **final holdout is confirmed with data from OKX**, not just Binance. A research backtest is not evidence of execution in another venue.

**Calidad del feed (G1/G3/G14).**

| Check | Threshold | If it fails |
|---|---|---|
| ZIP checksum against `.CHECKSUM` | 100% of the months | Re-download; if it persists, abort the month |
| Esquema, UTC, barras cerradas | exacto | Rechazar el fichero |
| Duplicates and monotonous timestamps | 0 | Reject |
| Invariantes OHLC (`low ≤ o,c ≤ high`, `v ≥ 0`) | 0 violaciones | Rechazar |
| Completeness 1 m | 1,440 bars/day; gaps > 5 bars/day are marked; > 1 day is rejected | Quarantine and review |
| Full daily days | 2,496/2,496 in 2020-2026 | Reject window |
| Binance vs OKX Price (90 Days Overlapping) | median ≤ 5 bp; p99 ≤ 25 bp | Research before use; do not adjust the threshold after seeing results |
| Funding UM | one rate every 8 hours, without gaps | Reject window |
| Live feed freshness | ≤ 150 s alive; ≤ 15 min delayed (ADR 0.12) | Show “delayed/stopped”, do not operate |
| Reproducibility | same CSV and same manifest ⇒ same hash twice | Reject (G1/G2) |
| Roll continuity | no gap in the seam, recorded cost, old contract without bars after expiration | Reject the roll |

A gap is never filled forward or a bar is invented: a gap is declared and, if it affects the validation window, it invalidates the dataset. Price reconciliation compares closings, not volume: the volume is from the venue and does not have to match.

**Plan to plug it in (without implementing the adapter yet).**

- **Phase 0 · Contract.** Add to the configuration diagram `data.provider` with `vision` and `data.market` (`spot`/`um`/`quarterly`), `data.symbol`, `data.history_start` and `data.manifest`; document the manifest. The engine is not touched. *Acceptance:* the configuration is valid, the tests remain green and the default value continues to be `simulated`.
- **Phase 1 · Historical builder.** Download ZIPs + `.CHECKSUM`, verify, convert to bot's CSV, resample and write the manifest; monthly incremental download. *Acceptance:* 2020-01 → 2026-10 with 3,591,915 rows of 1 m, 2,496 daily days, 100% checksums and reproducible hash; the canonical CSV falls below the loader's 250 MB limit.
- **Phase 2 · Reconciliation.** Binance/OKX 90-day overlapping report with median and p99 of the closing difference. *Acceptance:* within the table thresholds; If not, stop and investigate before knocking on doors.
- **Phase 3 · Validator and doors.** The real dataset enters through the same `Dataset.load`; G1/G3/G14 go from “not measurable” to measured; a frozen golden backtest demonstrates determinism. *Acceptance:* `--gates` with real data, without "non-measurable" rows in G1/G3/G14, same `dataset_id` in two runs.
- **Phase 4 · Futures and rolls.** If ADR 0.1 chooses perpetual or quarterly: contract files, maturity calendar, roll ledger and continuous series. *Acceptance:* a quarter with known expiration squares, the cost of the roll is recorded and G3 verifies the seam against the contracts.
- **Phase 5 · Holdout.** Freeze the manifest before opening the window; evaluate only once; confirm with OKX. *Acceptance:* hashes recorded before evaluation and a single read of the holdout.

**Consequences.** G1/G3/G14 are no longer a limit and the data score should rise from 3 to 8–9 without touching the motor. In exchange, an operational dependency appears: monthly download, verification of checksums and reconciliation; If Vision changes a path or stops publishing, the dataset is frozen and documented, not populated. The space is on the order of 1 GB of ZIPs and 160 MB of CSV; ZIPs go to `data/vision` (ignored by git) and only small manifests are versioned. The data is public; raw vendor files are not redistributed.

**What this ADR does not decide.** The primary instrument and the context instruments (ADR 0.1), the execution (0.3), the timing of the decision (0.5) and whether the funding is charged in the P&L (0.6). It also does not implement the adapter: until it exists, `data.provider=simulated` remains the only complete path and the default value of the code does not change.

## ADR 0.3 — Execution

| Field | Value |
|---|---|
| Estado | PENDIENTE |
| Broker or mock execution | — |
| Adaptador implementado | no |
| Consequence | without adapter, LIVE is blocked by design |

## ADR 0.4 — Capital y tolerancia

| Field | Value |
|---|---|
| Estado | PENDIENTE |
| Capital de referencia | — |
| Maximum accepted drawdown | — |
| Maximum daily loss | — |

Numbers, not adjectives.

## ADR 0.5 — Temporalidades

| Field | Value |
|---|---|
| Estado | PENDIENTE |
| Decision timing | — |
| Temporalidad de contexto | — |
| Velas de calentamiento requeridas | — |

## ADR 0.6 — Costes

| Field | Value |
|---|---|
| Estado | PENDIENTE |
| Commission per unit and side | — |
| Slippage esperado | — |
| Funding aplicable | — |
| Fuente del dato | — |

The values ​​must come from the broker, not from your own estimate.

## ADR 0.7 — Calendario

| Field | Value |
|---|---|
| Estado | PENDIENTE |
| Session time zone | — |
| Horario operativo | — |
| Feriados aplicados | — |
| Cierres anticipados | — |

## ADR 0.8 — Alertas fuera de banda

**Decision.** An optional webhook, turned off by default, receives the
`warn` and `error` level as JSON. The delivery goes in a separate thread with a queue
bounded, 60s deduplication and counted retries.

**Why.** An emergency stop that is only seen on the screen that you are not
looking is not a stop. Freqtrade and Hummingbot solve it with Telegram; a
Generic webhook works for Telegram, Slack, Discord or your own endpoint without
depender de ninguna API concreta.

**Why it doesn't block.** A `POST` inside the tick loop converts a webhook
slow in lost sails. The bounded queue prefers to discard and count rather than
accumulate memory without limit.

**Why the counter and not the log.** A webhook dropped for one hour generates hundreds of
identical failures. (`failed`, `dropped`) are counted and one event is displayed, not one
por intento.

**Alternativa descartada.** Escribir a un archivo y dejar que un tercero lo lea:
less code, but no one looks at that file at 3 in the morning.

## ADR 0.9 — Drawdown Keeper and Chained Ledger

**Decision.** Two new controls, both turned off by default:
`risk.max_drawdown_pct` (drawdown on the peak realized capital) and a
cadena SHA-256 en el ledger de experimentos (`prev_hash` / `chain_hash`).

**Why the drawdown.** We had maximum daily loss, losing streak and
cooldown, but no measure of accumulated damage from maximum. Freqtrade
documents the same problem and advises that its `ratios` mode is **not** the
capital curve drawdown; here it is measured on equity, not on the sum of R.

**Why the string.** "Append-only" was a code promise, not something a
reader could check. With the chain, changing a verdict in the middle is
detects and the index is signaled. It is the idea of ​​`ai-hedge-fund`, applied to a
JSONL en vez de a un NAV.

**Cost.** Two columns per line and one SHA-256 per record: negligible.

## ADR 0.10 — Two interface modes and automatic boot

**Decision.** `ui` is no longer a single layout: the terminal has **Basic** and
**Advanced**, and the engine starts by itself (`auto_start: true`).

**Why two modes.** Snapshot v1 is deliberately rich: phases, metrics,
zones, markers, doors, funnel. That's what an operator wants when
audits a strategy and exactly what makes the screen useless for
someone who just wants to know if the bot is winning or losing. Teach everything to
all is not transparency, it is noise: information that cannot be interpreted
se ignora igual que la que no existe.

**Why the mode doesn't go to the server.** It's a reading preference, like the
zoom. Goes to `localStorage`; the snapshot does not gain a field and the v1 contract is not
moves. Changing modes doesn't reset anything or touch the engine.

**Why auto start.** A bot that needs a human to press
"start" at 3 in the morning does not operate at 3 in the morning. `auto_start` is
`true` by default and the profile repeats it so that it is seen; with `false` motor
`idle` remains up to `POST /api/bot/start`, which is what the tests want and
quien prefiere revisar antes de exponer capital.

**Tradeoff accepted.** Basic mode hides things that do matter in a
audit (R, drawdown, doors). That's why each basic view links to the advanced and
Complete setup is just one click away; hiding with no way out would have been another
decision, worse.

## ADR 0.11 — Laboratorio, trazabilidad y escrituras serializadas

**Decision.** The backtest is no longer just CLI: there is a **Lab** view
(advanced) that runs a strategy or compares several on the same dataset, and
each execution obtains its own identity (`run_id`), configuration hash and,
cuando compara, `run_group`.

**Why.** Jesse documents *Benchmark* as “run batch backtests, compare
across timeframes, symbols, and strategies»; vectorbt existe entero para eso.
ezur had the engine and the doors, but comparing three strategies forced
open a terminal and remember routes. The function that these tools
They consider central it should not be a script.

**Why `run_id` is unique.** It used to be the dataset hash prefix: two
strategies on the same CSV shared an identifier and “run
it meant nothing. `dataset_id` is still the content; `run_id` is the act.

**Rank order.** Non-trading strategies go last. `0.00 R`
with zero trades it is absence of data, not the best result; top the table
with that it would be a guaranteed reading error.

**Serialized writes.** Engine writes from event loop and API
from the request thread. However, two overlapping `with conn:` launch
«cannot commit - no transaction is active». Added a re-entrant `RLock`
around the connection (`_LockedConnection`), with 4-wire test × 25
escrituras. Las lecturas no se bloquean.

**Immediate publication.** `POST /api/bot/{action}` publishes the snapshot before
answer (and captures state before yielding): a button that answers
"running" while the screen says "stopped" is read as a broken terminal.

**Cost.** A new view, two endpoints and a write lock. None
door changed criteria.

## Record

| Date | ADR | Decision | Author |
|---|---|---|---|
| 2026-11-27 | 0.2 | Binance Vision for historical and OKX for paper; 1 m with checksums, funding and rolls per contract | Ezuryseth |

## Code default values

As long as an ADR follows `PENDIENTE`, the system uses these values. Closing an ADR is
confirm or replace them: each row indicates the exact configuration key.
None of these values ​​are a product decision, they are inherited assumptions.

| ADR | Field | Current value | Key |
|---|---|---|---|
| 0.1 | Instrumento primario | `PRIMARY` (perfil demo) | `instruments.items[].symbol` |
| 0.1 | Instrumentos de contexto | `CTX_A` (perfil demo) | `instruments.items[].role` |
| 0.2 | Proveedor | `simulated`; `csv` y `live` sin adaptador | `data.provider` |
| 0.2 | Granularidad | velas de 1 minuto | `data.timeframe` |
| 0.3 | Execution | simulated, without broker adapter | `execution.model` |
| 0.4 | Capital de referencia | 25.000 USD | `risk.initial_capital` |
| 0.4 | Maximum accepted drawdown | 3% daily (gate G6 asks for ≤ 2% in backtest) | `risk.max_daily_loss_pct` |
| 0.4 | Maximum daily loss | 3% | `risk.max_daily_loss_pct` |
| 0.5 | Decision timing | 1m | `data.timeframe` |
| 0.5 | Temporalidad de contexto | 1 m (misma serie) | — |
| 0.5 | Warming candles | those declared by the plugin (`Warmup`) | `server/strategy/base.py` |
| 0.6 | Commission per unit and side | $0.62 | `execution.commission_per_unit_side` |
| 0.6 | Slippage esperado | 1 tick, tope de 3 ticks | `execution.slippage_ticks`, `max_slippage_ticks` |
| 0.6 | Funding | no aplica al instrumento demo | — |
| 0.7 | Session time zone | `America/New_York` | `instruments.session.timezone` |
| 0.7 | Horario operativo | 09:30–16:00, cierre de posiciones 15:55 | `session.open/close`, `risk.session_close_time` |
| 0.7 | Holidays and early closures | gaps in the code; are injected as data | `Calendar(holidays=..., early_closes=...)` |

ADR 0.2 was closed on 2026-11-27 with Binance Vision for historical and OKX for paper. The table still shows `simulated` because the adapter does not yet exist: the decision sets the destination, it does not advance the code state.

The ADR 0.6 cost values ​​are a working assumption, not data from the
broker: the ADR itself requires that they come from the broker. Until then they count as
`not_measured` en la puerta G8.

## ADR 0.12 · The interface tells the age of the data and the exit of the lock

**Context.** The graphics chip always said "live", and the engine lock
It was displayed as a code with a counter. Both cases produce the same reading
falsa: «esto se arregla solo».

**Decision.**
- Freshness is calculated with the last candle (`≤150 s` live, `≤15 min` lagged,
  plus `parado hace N`, without candle `sin datos`). It is the same measurement as
  `staleness_ms` from the snapshot, applied to the clock wall.
- `/api/health` incluye `engine.status`, `engine.feed` y `last_bar_age_s`: un 200
  from FastAPI does not prove that the engine is watching the market.
- The lock is taught with three pieces of information in addition to the code: what it means, how many
  signals were rejected and since when, and what unlocks it.

**Consequence.** Activating alerts from the UI rebuilds the notifier on the spot;
Without that, "saved" was a promise without delivery (the end-to-end test found it).
punta contra un webhook local).

## ADR 0.13 · Temporary barrier after a restart and unique index of closed operations

**Context.** OKX feed does 4h backfill and engine restores position
open when starting. With both things at the same time, the engine received candles
*prior* to the entry of that position and processed them: the operation was closed
"in the past", with `closed_ts` prior to `opened_ts`, and the same closure is
inserted again, so the day's P&L was counted twice. A restart does not
he can change what happened before him.

**Decision.**
- `TradingEngine._restore()` fija `_replay_barrier` con `position.opened_ts`.
  `_process()` discards any ticks before that mark (it only updates
  `last_bar_ts`) and raises the barrier with the first tick that reaches it, leaving
  a `info` event “the market reached the restored position”. The barrier is not
  persists: it is rebuilt from the saved position, and `_restore()` is the only one
  restore path (called only from `__init__`).
- Migration v2: unique index `idx_trades_unique` on
  `(mode, symbol, side, opened_ts, closed_ts, entry_price, exit_price, units)`.
  Before creating it, the table is deduplicated — the index cannot be created on rows
  repeated—and it records how many rows were deleted as event `warn` of
  category `maintenance`.
- `insert_trade()` uses `ON CONFLICT DO NOTHING` and returns the `id` of the row
  existing instead of failing. `OR IGNORE` is not used: that would also swallow a
  violation of `NOT NULL` or `CHECK` and would turn a bug into a silent `0`.

**Consequence.** A restart with backfill cannot produce a previous exit
upon entry or duplicate the P&L. Cost: while the backfill lasts, the motor does not
publishes new state (`last_bar_ts` only), and the identity of an operation depends
of exact floating point prices: two fills with different prices are two
rows, with identical prices are one.

**Known Pending.** `apply_migrations()` does not wrap the v2 migration in a
explicit transaction: if `CREATE UNIQUE INDEX` were to fail, the `DELETE` of
deduplication would remain in the implicit transaction of the connection and a `commit`
later I would consolidate it without an index.

## ADR 0.14 · The stop and the target have to be on the correct side

**Contexto.** `RiskManager` comprobaba que el stop existiera y que no estuviera en
the price of admission, but not which side it fell on. A plugin with the sign changed
—or a hand-built payload—opened an operation whose “stop” was
above the entry (long) or whose “target” was below: the first candle
touched the level and the closing was recorded as a market loss or gain that
never existed. It was seen when measuring: by rejecting these signals, `fade` goes from 34 to 35
profits, because one of them was a target behind the entrance.

**Decision.** Before sizing, `RiskManager.evaluate` rejects with code
propio:
- `invalid_stop_side`: long with stop ≥ entry, short with stop ≤ entry.
- `invalid_target_side`: long with target ≤ entry, short with target ≥
  entrada. Un objetivo nulo sigue permitido.

The two codes are in `frontend/src/reasons.ts`, so that the screen says "it is
a strategy failure” and do not teach crude code.

**Consequence.** A broken plugin stops producing ghost operations: the signal
It is rejected and the reason is left in the snapshot. `reference` and `donchian` do not change
not a figure (60 d × 390 candles, same `pnl_net`); `fade` does change (34 → 35
profits, −1,931.70 → −1,914.91 USD net) and remains REJECTED: the correction
It removes a gain that did not exist, it does not create edge.

**Resolved in `fade` 0.2.0.** The cause was in `fade`, which could issue a
target behind the entry when the candle closed above the average.
Now requires that the close be below the average for the long and above
for the short, and the discarded shot is noted in the phase as "end without
journey to the middle. Measured at 60 d × 390 candles, comparing the two outputs
section by section: `closed`, `equity`, the five breakdowns and `validation` are
identical (180 operations, −1,914.91 USD net, PF 0.1236), because the engine is already
I rejected those signs; only `strategy_version` and event count change
(3,272 → 3,203: the 69 signs that stop being born and their rejection with it).

## ADR 0.15 · Un cierre repetido no se contabiliza dos veces

**Context.** The v2 migration's unique index and temporary barrier close the
door to duplicate row, but not to duplicate sum: `_on_trade_closed`
I always inserted and then added the P&L to the equity, the day and the curve.
`insert_trade` already knew when the operation existed - it returned its id - and the engine
tiraba ese dato.

**Decision.**
- `Store.insert_trade_once()` devuelve `(id, era_nueva)`. `insert_trade()` se queda
  as a wrapper that returns only the id, so as not to break callers.
- `_on_trade_closed` only counts when the operation is new; If not, leave a
  `warning` with the id and does not touch equity, day, streak or curve.
- Migrations are applied within a `SAVEPOINT` with `ROLLBACK TO` on failure.
  Measured in this driver: `BEGIN` and `SAVEPOINT` make the DDL transactional; without
  neither, a `CREATE TABLE` self-confirms and a subsequent failure leaves
  half migration applied.

**Consecuencia.** Un cierre que llegue dos veces (reinicio con backfill, reintento,
replay) leaves one row and one sum, not two. Cost: an extra consultation in the case
raro de la fila duplicada.

## ADR 0.16 · Trading fee is charged once

**Context.** `_fees` added the explicit profile commission
(`commission_per_unit_side` or `commission_pct_side`) and the model in points
basics of `strategy_spec` (`fee_taker_bps + half_spread_bps`). In the profile of
OKX the explicit commission — 0.049 USD per unit, with unit of 0.001 BTC — are
the same 5 bp of stock that the bp model charged again: each side paid
~10 bp. Evidence became more expensive by measuring it, not by executing it.

**Decision.**
- The explicit commission (percentage of the notional or per unit) replaces the
  model in bp; The pb model is only applied when there is no explicit commission.
- The average spread and the impact are always added: they are not the stock market commission.
- `stressed_settings` also duplicates `fee_maker_bps`, `fee_taker_bps` and
  `half_spread_bps`, so that the ×2 cost remains the same even if the profile uses the
  modelo en pb.

**Consequence.** The cost measured per side is again the one declared (5 bp +
half spread). The above measurements with the OKX profile are
overloaded by ~5 bp per side and must be repeated before citing them.

## ADR 0.17 · The brake ladder cuts, not closes; and the streak break only exists without soft brakes

**Context.** With `soft_brakes: true`, `risk.py` multiplies the size instead of
reject: drawdown, daily loss and streak cut units, and only the cap
hard (`soft_brake_halt_multiple` times the drawdown limit) closes the door.
The streak branch has a consequence that is not seen by reading the profile: the
`elif cfg.loss_streak_cooldown_min` is only evaluated when `soft_brakes` is
false, so with soft brakes the minute pause is never applied. The 23rd
November, with 240 min configured and a streak of 5, the engine continued operating at
half machine: −$615.68 in one day, 90% of the accumulated red.

**Decision.** The staircase remains as it is: cutting before closing is
the contract that sets `test_risk_ladder.py`, and a brake that cuts the session
whole for three losses in a row is a product decision, not a detail of
implementation. What is fixed in writing is the real semantics: with
`soft_brakes` activo, `loss_streak_cooldown_min` no pausa nada y quien quiera
Hard break has to turn off the soft brakes.

**Consequence.** The profile may declare a pause that does not occur, and that
value also enters the hash of the config: change it to stop lying
would invalidate the evidence of promotion. As long as the hash signs the block
`risk` entire, the 240 min pause remains as is and is documented here in
lugar de tocarse a ciegas.

## ADR 0.18 · Streak pause pauses again

**Context.** ADR 0.17 wrote that, with `soft_brakes` active, the
`loss_streak_cooldown_min` was never applied: the streak only trimmed the
size. The profile announced 240 minutes of pause and they did not happen. with the footprint
separate research profile, hitting the brakes no longer invalidates the
evidence, so complying with what was declared no longer costs a re-measurement.

**Decision.** If the profile declares `loss_streak_cooldown_min > 0`, the streak
Rejects input until the pause passes, with or without soft brakes. He
Half-machine trimming is only for profiles that reach the streak without
declare minutes. No risk limit is touched nor is any relaxed
door: it's the same streak, now waiting for what the file says.

**Consequence.** After three consecutive losses the motor stops opening for
240 minutes on OKX profile. The resulting `block_reason` expires by time
and the engine already knew how to expire it (`engine._expire_blocks`), so there is no need
otro estado.