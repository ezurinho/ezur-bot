# Deep Research: Ezur — review, rating and comparison

> Generado 2026-11-24 | Profundidad: deep | Fuentes: 73 | Corte: 19:15 UTC

## TL;DR

Ezur is a local paper trading terminal with an unusual data honesty discipline: it does not convert absences into zeros, declares truncation and aging, separates loading from empty and explains each veto with traceable data. The independent review found four bugs capable of falsifying results—execution gaps, look-ahead sizing, mixing of accounting modes, and fail-open configuration—and all four were reproduced, corrected, and covered by regressions.

The engineering rating is **8.4/10**, but the **unattended live** aptitude is only **2.5/10** and the **demonstrated advantage** **3.0/10**. The product is ready to continue operating as a supervised demo paper; not ready for real money. The current strategy has 13 paper closings, negative net P&L and REJECTED validation verdict. No interface improvement turns that history into evidence of edge.

The expanded comparison to **27 additional platforms** confirms the same pattern: Jesse and QuantRocket are the most serious technical peers; 3Commas, Cryptohopper and HaasOnline gain operational breadth; MetaTrader 5 and NinjaTrader in tester/execution maturity; Trade Ideas, Composer and Capitalize in expressive automation. Ezur does not win in markets or ecosystem: it wins in **data honesty, local traceability and explicit evidence gates**.

## Resumen ejecutivo

Ezur's architecture combines FastAPI, SQLite WAL, a proprietary runtime, React, and a separate research engine with pandas. The strong point is not the number of functions, but the coherence between engine, API and screen: the snapshot is the contract, the ledger is the source of equity, the metrics are derived from the ledger and the UI avoids presenting invented states. The backtests drive the same `TradingEngine` as the paper mode, which reduces the divergence between signal, risk and fills.

The code review was deliberately skeptical. Two independent agents read the entire working tree, including `research_engine`, without modifying files. The first focused on engine, risk, execution, backtest, persistence and testing; the second in API, security, concurrency, recovery and operation. Both identified real strengths and concrete problems with `file:line`. Critical findings were verified before implementation, following the principle that an external review can also be wrong.

The most serious flaw was in `server/execution.py`: a long entry whose open already crossed the stop could be filled below the stop and closed “at the stop”, above the entry, producing an artificial profit. The `signal_price` model could also use a minimum or maximum of the candle that occurred before the fill. The correction rejects entries already crossed by the stop in all models, executes gapped stops at the opening plus adverse slippage and degrades `signal_price` when OHLC cannot establish the post-fill order.

The second bug was in `research_engine/runner/run_strategy.py`: the volatility used for sizing included the return of the entry candle, which uses its future close. A perturbation test changed the factor from 1.536 to 0.5 before fixing. Now the window ends at the return before the input and the test demands invariance.

The third bug was accounting: `realized_pnl`, statistics and daily reconstruction did not filter by mode. A backtest row of +100 could raise a new paper account. `Store` now accepts filters by mode and engine, snapshot and API apply them. The fourth bug was a configuration one: future versions, NaN, negative commissions and invalid tick metadata could reach the engine; now the model is fail-closed and an absent or corrupt profile does not start by itself.

The correction pass did not stop there. Session admission, lock expiration, exit slippage, partial fills, migrations, atomic reconfiguration, capital limits, reset, stop semantics, command serialization, daily statistics reconstruction, notifier, Host/Origin, webhook writing, resource limits, online backups, contract scaling, lossless profit factor, warmup and instrument metadata were tightened. Also fixed the research runner to not accept old or other spec artifacts.

The result is still paper-only by design. There is no broker adapter, venue reconciliation or validated promotion path. Freqtrade, NautilusTrader and Lean are stronger in live execution; Ezur is stronger in local transparency, explicit validation, and UI that doesn't make up for missing data. The correct comparison is not “which one has more features?”, but “what layer does Ezur still need so that its numbers are independently defensible?”

## 1. Current state and method

### 1.1 Alcance

The review covered:

- Engine, tick cycle, sessions, monotonic order and replay.
- Riesgo, dimensionado, stops, objetivos, slippage, comisiones y fills.
- Persistence, migrations, equity, deduplication and reconstruction.
- Backtest, simulation, stress, gates, holdout and research artifacts.
- REST/WebSocket API, configuration, alerts and update.
- Frontend: snapshots, loading status, stale data, tables, history, statistics and laboratory.
- Local operation: loopback, Host/Origin, backups, recovery and stop.

A strategy was not evaluated as an investment, no real money was traded and the live book was not modified. During the audit, an external quarantine artifact appeared for operations #3/#5 (`profiles/okx/backups/quarantine-trades-3-5-20261124T171737Z.json` and a previous base). Nothing related was restored, deleted or rewritten; grading uses the current state of the book.

### 1.2 Evidencia ejecutada

- Backend: **746 tests passed**.
- Frontend: TypeScript limpio, **220 tests passed**, build Vite correcto.
- Research engine: **79 unittests passed**.
- API viva: `health` OK, motor `running`, modo `paper`, feed OKX, WebSocket abierto.
- Live equity reconciled with the ledger paper of the cut: **24,280.12**.
- Ledger paper del corte: **13 cierres**, P&L neto **−719,88**.
- Online backup restored on a disposable base: `PRAGMA integrity_check = ok`; the copy contained 12 closures and −644.96, consistent with being prior to the last closure.
- Guardia Host/Origin probada en vivo: origen cruzado 403, mismo origen 200.

### 1.3 Rubric

The engineering grade weights: integrity and accounting 20; risk and execution 20; backtest and research 20; reliability and recovery 15; UI and truth 10; security 10; testing and maintainability 5. The product note is separated from that of readiness live and that of edge because mixing them would be misleading.

## 2. Qualification

| Dimension | Points | Note | Justification |
|---|---:|---:|---|
| Data integrity and accounting | 18/20 | 9.0 | Ledger as a source, separate modes, migrations with archive and daily reconciliation from the book. Immutable journal commands missing. |
| Risk and execution | 17/20 | 8.5 | Gates, gaps, slippage, session, kill switch and deduplication corrected. There is no adapter or live reconciliation. |
| Backtest and research | 15/20 | 7.5 | Gates, DSR/PBO, holdout and hashing artifacts. Lack of independent validator and complete trial ledger. |
| Reliability and recovery | 13/15 | 8.7 | WAL, serialization, online backups, restore drill and cancelable tasks. Lack of automatic retention/verification of backups. |
| UI and truth | 10/10 | 10.0 | Separate loading/stale/empty; `—` for absences; declared truncation, UTC and final exposure. |
| Security | 7/10 | 7.0 | Loopback, Host/Origin, body cap and writing. Missing session token and allowlist from dataset roots. |
| Pruebas y mantenibilidad | 4/5 | 8,0 | 1045 tests verdes y contratos amplios. CI y dependencias no reflejan Python 3.14. |
| **Total engineering** | **84/100** | **8.4/10** | Solid for supervised paper; It is not a production certificate. |
| Unattended live fitness | 25/100 | 2.5/10 | Paper-only, without venue, without reconciliation and without pilot. |
| Demonstrated advantage | 30/100 | 3.0/10 | Short sample, negative P&L and validation rejected. |

## 3. Backtest and execution integrity

### 3.1 Lo que estaba mal

A backtest is not a reproduction of the past: it is a simulation of decisions with information available at all times. The DSR and PBO literature shows that a broad parameter search can produce excellent in-sample results and negative out-of-sample results; The problem is not just “cheating”, but not counting how many strategies were tested [1][2]. The protocol of Arnott, Harvey and Markowitz requires recording all attempted models and variables, including failed ones, and warns that reusing a holdout after fitting makes it in-sample [23].

Ezur already had valuable elements: versioned gates, UNFINISHED verdict when measurements are missing, dataset hashes, fixed seeds, stop-first on ambiguous bars and an experiment ledger. But the runtime had two bugs that invalidated those checks. A gap could create artificial positive P&L and volatility sizing used the closing of the entry candle. Correcting the UI alone would not have been enough: the book and the verdicts depended on those calculations.

### 3.2 Correcciones aplicadas

**Entry and exit gaps.** `ExecutionEngine._fill_plan` now calculates fill with slippage and rejects any model whose open is already on the other side of the stop. `_bracket_hit` first detects a stop gap and exits to `bar.open` with adverse slippage; not at the stop price already exceeded. A favorable target gap comes out to the best open. This eliminates the long entry 97.25 / stop 99.50 / profit +22.50 case that the review reproduced.

**Post-fill order.** In `signal_price`, if the OHLC range hits the stop but does not allow us to know if it occurred before or after an intrabar fill, the engine degrades to `next_open` and registers `fill_fallback=pre_entry_stop_unknown`. It does not assert an order that the data does not contain. Backtrader's documentation also distinguishes market, limit and stop orders and shows that slippage settings may not alter certain fills; An option that does not change behavior is an option that lies [3].

**Look-ahead sizing.** `vol_factors` now uses `ret[lo:entry_i]`, excluding the return that incorporates the close of the entry candle. Regression only disturbs that closure and requires the same factor. The SciPy bootstrap documentation reminds that its intervals assume random samples; applying it without preserving dependency can give intervals that are too narrow [4]. Ezur should continue to use blocks or stationary bootstrap for drawdown and path-dependent metrics [24].

**Exposure at the end of the backtest.** The result includes `open_position`, `pending_orders` and `marked_to_market=false`. The lab displays a note when the run ends with exposure: that operation is not included in the curve or metrics. Previously, the last closure could be read as the complete end of the simulation.

### 3.3 Later extension: freshness, oracle and synthetic scale

A second independent review found four additional gaps and they were closed with TDD. The engine now authorizes entries also using the wall clock when the provider is OKX/live: a recovery backfill with candles from 19 minutes ago cannot fill a pending order even if the gap between candles is one minute. Open positions continue to manage stops and objectives. The snapshot reports the same wall age in `quality` and `staleness_ms`, avoiding the contradiction “stale · last data 1 min ago”.

Added an execution oracle with 13 hand-calculated cases: longs and shorts, stop and target gaps, slippage, commissions, manual close, ambiguous bar, `signal_price`, `intrabar`, target before entry and exit on the same candle. Does not reuse engine P&L helpers. The `signal_price` model degrades when OHLC cannot set the stop or target post-fill order, and all models reject an entry whose open has already passed through the stop or reached the target.

Synthetic simulation was also fixed. `reference_price` is an optional and instrument-validated field; Volatility and wicks scale with the price when declared, while the legacy series retains exactly its two independent draws. Rounding is tick dependent and no longer generates zeros with small ticks. With the OKX profile and reference 60,000, a five-day simulation went from an absurd expectation of −506 R to **−0.17 R**, with 18 trades. It is still synthetic and does not demonstrate edge, but its metrics are internally consistent.

The synthetic dataset identity now hash generated timestamps and OHLCV, not the strategy. Two strategies on the same candles share `dataset_id`; changing reference, tick, calendar or symbols changes it. The runtime reconfiguration synchronizes `state.provider`, so switching from simulated to OKX activates wall freshness and switching to CSV does not mark the history replay as obsolete.

The final review confirmed closure of significant findings and maintained the engineering grade at **8.4/10**. A watchdog that cancels pending orders during a total feed silence remains as a minor operational improvement; today they cannot be filled without a tick and the first tick stale cancels them before executing.

### 3.4 Lo que falta

The most important validation missing is an **independent validator**. Today backtest and paper share the same engine; that parity detects configuration divergence, but not a common error of semantics. The implement risk literature compares engines and recommends diversity of validators because precisely popular engines can diverge in costs, fill order, and scaling [21]. Ezur needs small fixtures with expected results calculated by hand or by a different engine: entry gap, stop and target in the same candle, target gap, slippage, commissions, manual close, session close and various accounting modes.

There is also no complete trial ledger that automatically records every parameter, dataset, seed, and abandoned configuration. The current experiment ledger is a good basis, but it does not demonstrate that the entire search is accounted for. TimeSeriesSplit provides a chronological basis with `gap`, but does not purge overlapping information or replace a financial protocol [22][25].

### 3.5 Watchdog de frescura y ciclo de vida

The last review found that a completely silent feed left pending orders and `ok` quality until the next tick. Exchange documentation distinguishes three controls that should not be confused: transport liveness, data freshness, and sequence continuity. OKX requires ping if there are no messages for 30 seconds and reconnect if there is no pong [62]; Binance sends ping every 20 seconds and disconnects after one minute without pong [63]. These rules do not define the maximum age of a candle. NautilusTrader documents separate `on_quote()`/`on_bar()` timers and distinguishes `CONNECTED` from ready adapter [64]. Freqtrade separates `/pause`/`stopentry`, order cancellation and `/forceexit` [65].

Ezur now implements a watchdog every 30 seconds that runs outside the candle callback. Your `stale` threshold remains the one already configured by the engine—15 minutes from the last candle, degraded from 3—and is considered a design decision, not a universal exchange rule. The watchdog:

- Update `quality` and `staleness_ms` with the wall clock.
- Cancel pending entry orders without inventing an exit price.
- Mantiene stops y objetivos de posiciones abiertas.
- Publish the snapshot even if no ticks arrive.
- Contiene excepciones para no morir silenciosamente.
- Does not affect backtests or historical replays.

The lifecycle was serialized with `_lifecycle_lock`. `start_task`, `refresh_task` and `stop_task` check the status before and after teardown, always under lock. A direct restart clears the sails so as not to duplicate history. Forced regression injects `stop()` during teardown and requires that the consumer counter not increase. The focused review rated this layer at **9.5/10**, with no critical or important findings in scope; The overall grade remains at **8.4/10** due to the audit, authentication and live debts that remain outside this layer.

Pending for a next iteration: incorporate transport heartbeat and sequence continuity when the OKX adapter exposes those events. The current watchdog protects candle freshness, not order book integrity.

### 3.6 Expiration of old orders and signals

The freshness watchdog was not enough: if the feed returned with a current candle, an order created 16 minutes ago could be filled because the new data was already fresh. The operational literature separates **signal validity**, **order validity** and **reconciliation**. Freqtrade exposes `ignore_buying_expired_candle_after` and `unfilledtimeout.entry` [33]; Binance documents IOC/FOK as execution rules, not fresh signal guarantee [66]; NautilusTrader distinguishes `SUBMITTED`, `PENDING_CANCEL` and unknown outcomes [67][7].

Ezur added a TTL of **120 seconds** for live pending orders. `ExecutionEngine.expire_pending` cancels before `on_bar`; the watchdog also checks it during silence. The clock uses a separate `armed_at` runtime from `created_ts`, because the OKX candle is already about a minute old when processing. Thus the TTL starts when arming, not when opening the sail. Backtests and replays are outside this policy.

`stale_data` takes priority: if the feed is stale, the order is canceled by data, not by age. If the data is fresh but the order is old, the lock is `stale_order`, presented as a neutral hold and not as a risk alarm. A duplicate signal preserves the notice; a single and approved signal cleans it and creates a new order. The focused review rated this layer at **9.3/10**, with no critical or important findings.

It remains a minor debt that the TTL is checked by polling - every tick and every 30 seconds - not by an exact deadline. It is safe for fills because every sail is double-checked before running. The event persistence already records the cancellation, but the order ID details and the immutable journal are still pending.

### 3.7 Declared expiration of the signal

`Signal.valid_until` existed in the contract, but the engine was unaware of it. Freqtrade separates `ignore_buying_expired_candle_after` from `unfilledtimeout.entry` and from the order time-in-force [33]; NautilusTrader defines TIF as order validity, not signal validity [67]; Jesse documents fixes to avoid trading unfinished candles or late fill updates [68].

Ezur now evaluates the risk hard state and then applies `valid_until` before `execution.arm`. Thus, an expired signal does not create an order, but it does not replace an active emergency block, daily loss or drawdown. The clock is `tick.ts` in backtest/replay and `now_utc()` in paper/live with OKX. The comparison is inclusive: at the exact instant of expiration the signal is still valid; a microsecond later it is rejected as `stale_signal`. Naïve timestamps are interpreted as UTC.

`stale_signal` is presented as a neutral hold, not as a risk alarm. The policy is deliberately **pre-arm**: a pre-armed command retains its own 120-second TTL; `valid_until` is not reinterpreted as an absolute fill deadline. The review further verified priority with emergency, daily loss and drawdown, and found no critical or important findings in this scope. The overall score remains at **8.4/10**.

### 3.8 Precision by instrument in the simulated feed

The simulated feed used the `tick_size` of the primary instrument for all symbols. That violates contract agnostic and can generate prices outside the grid of a context. OKX publishes `tickSz`, `lotSz`, and `minSz` per instrument [69]; Binance separates `PRICE_FILTER.tickSize` from `LOT_SIZE.stepSize` and `MARKET_LOT_SIZE` [70]; NautilusTrader separates decimal precision from executable increments [71]; Lean saves tick, lot and minimum by `SymbolProperties` [72].

`SimulatedFeed` now accepts `tick_sizes` per symbol and `build_feed` propagates the entire map from configuration. The global `tick_size` remains as a fallback for callers that do not declare a map. Validation occurs in the constructor: it rejects booleans, strings, NaN, infinities, negatives and values ​​less than `1e-12`. This documented minimum avoids synthetic prices that round to zero; the inclusive limiting case passes.

The tests cover propagation from `build_feed`, fallback, two different references, opens alignment, timestamps, determinism and exact parity of the legacy series. An independent probe found 11,700 candles at the limit and 36 full sessions of 390 candles unchanged from previous behavior. The focused review rated this layer at **9.5/10**, with no critical or important findings. The overall score remains at **8.4/10**.

The validation of quantity increases and notional minimums is left out of this pass. Ezur already sizes whole units, but does not declare `lot_size` or `min_notional`; those fields must be added before any adapter live.

### 3.9 Batches, minimum notional and cleanup of fill models

Batch investigation confirms that the correct order is **round down and then validate**. OKX requires multiples of `lotSz` and `sz ≥ minSz` [69]; Binance requires `quantity % stepSize == 0` and `price × quantity ≥ minNotional` [70]; Nautilus separates size increment, batch and notional [71]; Lean uses `AdjustByLotSize` and minimum validation by brokerage [72][73].

Ezur added integer `lot_size`—the internal motor units are integer—and optional `min_notional`. The risk applies budget, cap, soft brake, rounding by lot and finally notional. Never round up to redeem an order. `contract_size` is ​​explicit and required when `min_notional` is declared; The engine no longer infers a BTC multiplier from `tick_value / tick_size`. The operational profile does not declare that metadata because its unit semantics are still pending: the exposure report shows unknown instead of inventing a scale.

The notional is validated twice: with the last price at risk and with the **real fill** before opening exposure. This covers `next_open` and `signal_price`, long and short, including fallbacks. Rejections due to notional or gaps are counted only once per tick and are persisted with the fill model, candidate price, stop, target, notional, threshold, `contract_size`, order and signal. The execution block remains visible during that tick and is cleared on the next clear tick, even during warmup or no signal.

`intrabar` was also eliminated: after universalizing the gap rejection, the model had become an exact alias of `next_open`. Shipped profiles now use `next_open` and `load_settings` normalizes legacy profiles with `intrabar` without disabling boot. Direct validation remains strict.

The final review of this layer found no critical findings. The overall grade remains at **8.4/10**; The main debt is still authentication, immutable journal and live preparation.

## 4. Risk, execution and promotion

### 4.1 Controles actuales

The `RiskManager` applies a deterministic sequence: emergency, pending order, open position, daily high, streak, drawdown, price, stop/target geometry, stop width, hourly window, daily loss, daily profit, cooldown and sizing. Each rejection carries a code and message; the UI translates the code and the snapshot maintains totals by reason.

The review confirmed that the engine has no real broker route. `LiveFeed` is not implemented and `live_enabled=false`. `TradingEngine` rejects `mode="live"` if the adapter, confirmation and broker do not comply with `can_start()`. This is a strong mitigation: the product cannot confuse a simulated fill with a venue order by a simple label change.

### 4.2 Endurecimiento aplicado

- **Session:** a signal with `session.is_open=False` no longer creates an order, even if the risk clock allows the time.
- **Blocks:** a geometry or size veto stops appearing when there is no new signal; cooldown, window and drawdown expire when their condition is no longer met.
- **Outputs:** manual and session close apply adverse slippage when there is last price; an explicit bracket price does not slip again.
- **Partial fills:** enabling them returns validation error instead of silently ignoring them.
- **Commands:** close/cancel/emergency are now executed in the event loop; `on_bar` rechecks `status=="pending"` just before fill.
- **Stop:** in addition to changing the state, cancels and waits for the feed task. When restarting with position, the replay barrier avoids processing candles prior to their opening.
- **Reset:** requires engine stopped, without position or pending orders; rebuilds equity, peak, day, orders and statistics cache.
- **Reconfiguration:** feed and strategy are built before mutating state; the exposed instrument cannot be removed or the primary changed; The initial capital is not changed with registered operations.

### 4.3 Promotion and residual risk

FINRA recommends mechanisms to quickly deactivate algorithms, limited size pilots, enhanced monitoring, and subsequent reconciliation [8]. The SEC describes automatic pre-trade controls for all computer-generated orders and rejects “scrambling” or “chase and cancel” strategies as a substitute for pre-routing blocks [30]. Ezur has emergency stop and reduce/block promotion, but lacks an adapter and a live pilot. NautilusTrader documents that an unknown result must remain in-flight for stream, query or reconciliation, and that fills are deduplicated by `trade_id` [7]. OKX documents that `clOrdId` is unique only among pending orders and that an accepted cancellation does not equate to terminal status [6]; Binance also documents that the client order ID is not permanent historical idempotency [29].

That is why the correct verdict is: **keep paper-only**. Not activating live is not a UX deficiency; It is the control that prevents a simulation from becoming a real order without reconciliation.

The semantics of halt are also venue-specific. The EBS rules for FX Spot+ cancel Day Orders during a pause, reject new orders and allow cancellations [31]. A protective stop cannot be given as a survivor without modeling time-in-force and market status. Binance also requires depth buffer, REST snapshot and strict continuity of `pu`/`u`; if there is a sequence break, the client must restart from a new snapshot [32]. Quote freshness and clock skew remain separate controls. Freqtrade dry-run documents its own approaches – fills by volume, maximum slippage of 5%, limits that can be converted into market and open orders assumed without fill after reset – and therefore serves as a test, not as proof of real acknowledgments [33].

## 5. Reliability, recovery and security

### 5.1 Persistence and recovery

SQLite WAL provides crash recovery, but the WAL is transactional state used for recovery, not an immutable audit journal [10]. Ezur serializes writes with a lock, executes transactional migrations and rebuilds equity from the ledger. The review found that `day_stats` could be killed if the process died between shutdown and `_persist`; now it is always rebuilt from session operations and the cache is rewritten.

v2/v3 migrations previously deleted duplicates. Now they move them to `trade_archive` and create the unique indexes afterwards. The file does not participate in equity or statistics, but preserves evidence. This respects the principle that a historic operation does not disappear without a trace.

Added `Store.backup`, which uses the SQLite online API. The documentation indicates that it produces a consistent copy and that concurrent writes can restart the copy [26]. The application creates a backup at startup when the base already exists and another every 24 hours; also copies the configuration. The drill on a disposable base passed `integrity_check`. This drill needs to be automated in CI and definition of retention, failure alerts and hash verification.

### 5.2 Observabilidad

The event console is useful, but it is not complete telemetry or immutable evidence. OpenTelemetry recommends structured logs with stable schema and log–trace correlation [11]; NIST SP 800-92 recommends append-only access when possible, protected files with digests, and active testing of expected events [28]. Ezur retains 5,000 events and has no traces, latency metrics, or command journal. For local paper it is enough; for production no.

Incident response should also be rehearsed. Google SRE separates command, operations, communication, and planning roles, and recommends preserving evidence [12]. Ezur doesn't need a large computer, but it does need a three-step runbook: stop, preserve workbook/config/logs, and restore a verified copy.

### 5.3 Seguridad local

Loopback does not prevent a malicious website from calling `localhost`. FastAPI documents `TrustedHostMiddleware` as a defense against Host Header attacks [27]; Its documented scope is to validate Host, not authentication, CSRF or Origin. ASVS provides versioned requirements for designing, developing and testing applications and services [13]. Ezur added an ASGI guard that:

- Host accepts loopback only; `testserver` only from the synthetic test client.
- Requires that Origin, if it exists, has the same host as the request.
- Rechaza `Sec-Fetch-Site: cross-site`.
- Limita cuerpos HTTP a 1 MiB.
- Redacta `alerts.webhook_url` en snapshots WebSocket.

The API still has no session token. A malicious local process can call directly; a token also does not stop it if it can read memory, but it does prevent casual control and reinforces the mutation model. The pending recommendation is token per session plus journal append-only commands with ID, payload hash, status, result and timestamps.

### 5.4 Recursos

Pagination, export, events, history, experiments and laboratory runs were limited. Backtests and comparisons share a `asyncio.Lock`, so only one CPU-heavy run runs at a time. Datasets must be CSV and are limited to 250 MiB; The hash is calculated by chunks. An allowlist of authorized directories is missing: the size limit prevents exhaustion, but not path authorization.

## 6. UI: la fortaleza diferencial

The “UI never lies” rule applies consistently:

- Before the first snapshot, equity, P&L, status, mode and session show `—`; “stopped” or “paper” is not stated.
- A `NaN` or infinity is shown as missing data, not as a measured number.
- History and statistics show reading date and refresh when changing total closures, even when crossing midnight.
- “7 days” and “30 days” are anchored at midnight UTC and advance as the day changes.
- The 200-row table says that there **may** be priors, not that there definitely are.
- Breakdown by hour, day, week and month declares the session clock.
- A backtest with an open position at the end says it.
- A position or marker without a label is named by type; It does not disappear into an invisible hole.
- A normal position closure is presented as “no new entries for now”, not as a risk alarm.

React recommends that Effects that fetch cancel or ignore irrelevant results [14]. Ezur uses `cancelled/alive` flags and prevents an old response from overwriting a new one. The basic accessibility check on the eight advanced views found no unnamed buttons/links, duplicate IDs, unlabeled inputs, or horizontal overflow.

The debt is minor: there is a lack of automated WCAG contrast tests, visible focus in all overlays and an explicit `loading/current/stale/error/unavailable` model shared by all views. The current state already approximates it; formalizing it would reduce future regressions.

## 7. Comparison with other systems

### 7.1 NautilusTrader

NautilusTrader is stronger in execution: it shares strategy and algorithm between backtest/live, covers venue semantics, reconciliation, cache and execution states. Its documentation also recognizes limits: unbounded queues, monitoring is turned off by default, and the runner does not automatically limit the feed or stop trading when crossing a threshold [7][19]. Ezur is simpler, more transparent and honest in the UI; It does not have its state machine or adapters. It is a local research terminal, not a Nautilus replacement.

### 7.2 Freqtrade

Freqtrade is the closest trading peer: configurable strategies, persistence, stoploss/ROI, trading limits, hooks, freqUI, Telegram and API. Their own documentation warns that live callbacks occur approximately every five seconds while the backtest is candle by candle, which can produce divergences [15]. Ezur wins in deterministic reasoning, promotion gates and a UI that does not promise non-existent data; Freqtrade wins in ecosystem, exchanges and live experience.

### 7.3 QuantConnect Lean

Lean is a modular event-driven platform for backtesting and live across multiple markets, with local CLI and containers. Its README requires tests for contributions [18]. Ezur is narrower and easier to audit; its own engine needs a separate validator. Lean is not automatically “more realistic”: QuantConnect's default paper trading does not model slippage and does not preserve the state of the algorithm after restarts [9], just two risks that Ezur does address.

### 7.4 Backtrader y vectorbt

Backtrader and vectorbt are mainly research layers. Backtrader documents market fills, limits, stops and stop-limits, gaps and slippage; Their live guide with Interactive Brokers recommends testing on paper before production [3][16]. VectorBT community consumes mostly historical arrays; cross-validation, stop ladders and portfolio optimization are PRO features [17]. Ezur integrates engine, API, ledger and terminal, but this integration does not guarantee correctness: the diversity of engines is still necessary [21].

### 7.5 Hummingbot

Hummingbot is aimed at CLOB/AMM, market making and multi-bot remote control. Its documentation shows paper trading, dashboard/API/Telegram and a `make doctor`, but also warns that a previous version published port 8000 on all interfaces [20]. It's a different use case. Ezur should not imitate his breadth; It should retain its directional focus and validation discipline.

### 7.6 Comparative conclusion

Ezur competes well on **honesty, traceability and local validation**. Loses in **live execution, reconciliation, ecosystem and independent validation**. The correct strategy is to close the evidence gap before adding venues: first a reference engine, journal and trial ledger; then, if the edge resists, an adapter and a limited pilot.

## 8. Current strategy: what the data says

At the cut, the paper book has 13 closings and net P&L −719.88. UI validation shows REJECTED and several non-measurable gates. A sample of 13 operations does not allow concluding edge; the system says so and maintains the conservative verdict. The daily P&L can be positive while the historical total is negative, and the UI displays it without deleting one to favor the other.

The bootstrap and IC80 can reduce simulation noise, but do not create an independent sample [4]. More iterations do not turn 13 operations into 300. Nor does an infinite profit factor without losses prove an advantage: it means that the denominator does not yet exist. The G5 gate now treats that case as unlimited, but the rest of the gates and sample size still apply.

The strategy roadmap should be: register all trials, seal holdout, execute walk-forward with purge/seizure, test costs and determinism, and only then consider extended or live paper. The 2025 walk-forward preprint is a useful example: 140 operations and non-significant aggregate result is reported as inconclusive instead of being adjusted until significance is found [5].

## 9. Prioritized action plan

### P0 — before any promotion

- [ ] Build an independent execution validator with gap fixtures, intrabar ambiguity, slippage, commissions, manual closure, session close and final exposure.
- [ ] Automate the restoration drill: online backup, disposable restoration, `integrity_check`, counts, equity and hash comparison.
- [ ] Keep `live_enabled=false` and no adapter until P0 and P1 are complete.

### P1 — defensibility and operation

- [ ] Session token for mutations and WebSocket; keep Host/Origin as defense in depth.
- [ ] Journal append-only commands with ID, hash, actor, result, timestamps and correlation with order/fill.
- [ ] Allowlist of dataset directories and row limit in addition to byte limit.
- [ ] Complete trial ledger: parameters, datasets, seeds, features, abandoned runs and verdicts.
- [ ] Bind each verdict to hash of spec, config, dataset, code and dependencies; reject obsolete artifacts.
- [ ] Chronological walk-forward with purge/seizure and bootstrap of blocks for drawdown/exposure.
- [ ] Metrics and traces: tick latency, snapshots per second, WS queue depth, code rejections and failed backups.

### P2 — mantenimiento

- [ ] CI con Python 3.14 y frontend; fijar dependencias/lockfile.
- [ ] Tick size per instrument in multi-symbol simulated feeds.
- [ ] Automatic retention and verification of backups; failure alerts.
- [ ] Pruebas WCAG de contraste, foco y overlays.
- [ ] Runbook de incidente y ensayo de kill switch/restore.

## 10. Preguntas abiertas y caveats

1. **Who authorized the external quarantine of #3/#5?** It was not touched during this pass. The previous backup allows you to investigate it without modifying the current book.
2. **Which adapter live would be used?** Without a response, the system should remain paper-only.
3. **Which independent engine will validate fills and costs?** The parity of the engine itself is not enough.
4. **What is the acceptable RPO/RTO?** Daily backup/boot is a starting point; Manual drilling does not define an operational objective.
5. **Is the trial history complete?** The current ledger does not show that all failed searches are recorded.
6. **Are the dependencies reproducible?** There are lower bounds, not a full lock; CI does not cover Python 3.14.
7. **Will the edge survive out of sample?** Today there is no evidence; the REJECTED verdict is correct.

## 11. How to interpret the rating

There are three different questions behind any trading system and Ezur must answer them separately. The first is **does the code calculate what it says?** The second is **can it operate and recover without intervention?** The third is **does the strategy produce a net out-of-sample advantage?** A high score on the first does not answer the second, and neither answers the third. The 8.4/10 rating corresponds to the first with support from the second; the 2.5/10 of live and the 3.0/10 of edge prevent them from being confused.

The ladder of evidence must be climbed in order. Unit tests test local rules; Integration tests test the contract between engine, store and API; the backtest tests behavior on historical data; an independent validator proves that the semantics of fills and costs are not a shared error; the paper with live data tests operation and persistence; A limited live pilot tests acknowledgements, latency, partials and reconciliation. Ezur has made good progress in the first three steps and has a foundation for the fourth, but he should not skip the last ones.

Parity between backtest and paper is useful, but limited. If both use the same `ExecutionEngine`, a gap error appears identical in both and parity celebrates it. That's why the independent validator is not an academic luxury: it is the only way to detect semantic errors that live in the core. Fixtures should be small, readable and with expected results written before executing. A different engine doesn't have to be a complete platform; can be an event-driven reference for twenty canonical cases.

Recovery should also be measured, not presumed. A backup exists, but if no one has restored it, its RTO or coverage is not known. The manual drilling of this pass is a good sign: the restored base opens, passes `integrity_check` and preserves operations and P&L. It remains to be converted into an automatic test and hash verification, failure and retention alerts added. A copy that is not restored is a file, not a recovery strategy.

Local security has a different threat model than a public service. The main enemy is not just a remote attacker: it is a malicious website that calls `localhost`, a DNS rebinding, a curious local process or an operator who presses reset without understanding the scope. Host/Origin and loopback lock the first vector; token and journal harden the following; Reset with engine stopped and state reconstruction reduces human error. None of these controls turn the application into a multi-user service, and it should not be presented as such.

Complexity has a cost. Every configuration option that doesn't change behavior is a false promise; each adapter adds unknown states; every unsourced metric invites optimization for the wrong number. Ezur already showed that it can remove dead options or make them visible glitches. Future improvement should be measured by evidence it adds, not surface area it grows. A complete trial ledger is worth more than ten new indicators; an independent validator is worth more than another simulated broker; a failed backup alarm is worth more than another visual theme.

What would raise the grade? An independent validator and an automatic drill would bring engineering closer to 9/10. Token, journal, dataset allowlist, trial ledger and reproducible CI would bring reliability and security closer to laboratory production. The live rating would only rise with a real adapter, reconciliation, limited pilot and venue observability. The edge score would only go up with a sufficient sample, positive out-of-sample verdict after costs and stress, and results that do not depend on a few operations. Until then, the correct decision is to continue in paper, preserve the book and not promote the strategy.

## 12. Methodology

Deep research with two independent code reviewers, four recovery agents in the first wave, three gap widening agents, one citation verification agent, three focused post-fix reviews, five additional agents to compare 27 platforms, one watchdog/freshness research agent, one TTL/order validity research agent, and one signal expiration research agent and one precision research agent per instrument. Official documentation, papers and primary guides were prioritized; preprints are marked as such. Sources were accessed on 2026-11-24. The code findings were verified against the working tree and each fix was tested before the verdict was given. Eight high-impact claims from the extended comparison were re-checked against official sources and all were supported, with nuances of scope recorded in the extracts.

The rating is not a strategy note or an investment recommendation. It is a measure of technical maturity after the correction pass, explicitly separated from live readiness and evidence of advantage. No paper results guarantee future profitability, and no software rating replaces a risk decision by the trader.

## 13. Expanded comparison with 27 additional platforms

The sample includes commercial crypto bots, open source projects, retail platforms, quantitative services with APIs and AI/alerts platforms. Capabilities are marked **Verified** when official documentation confirms them; the relative comparison is **Inferred**. AI performance claims are **Unverified** with no public methodology. MultiCharts is **Unverified** due to its documentation being blocked, and Qraft is interpreted as Qraft Technologies because `qrafts.ai` is no longer a trading product.

| Platform | Model | Documented strength | Relevant limit | Position against Ezur |
|---|---|---|---|---|
| QuantRocket | Python, Docker local/cloud | Complete lifecycle: data, Zipline/Pipeline, backtest, IB/Alpaca, order-file review, cross-strategy risk and shortfall [34] | Infrastructure and user-operated secrets; no documented immutable audit standard | QuantRocket wins in live multi-broker; Ezur in honest UI and explicit gates |
| Blueshift | Python event-driven | Consistent API backtest/live, pipelines, orders and risk APIs [35] | Excludes HFT; hosting and data coverage were not clear | Blueshift wins in broker abstraction; Ezur in integrated local product |
| Alpaca | Hosted brokerage API | Paper with the same live specification, IEX and random partial fills [36] | Paper omits impact, latency, queue, borrow and fees; does not validate size against liquidity | Alpaca wins in real broker; Ezur in control and transparency of the model |
| Interactive Brokers | Multi-asset API/FIX/TWS | 175 markets in 40 countries, advanced orders and drop copy [37] | Paper uses top-of-book and has unsupported commands; is not an integrated backtester [38] | IB gains in breadth; Ezur in validation and visible reasoning |
| NinjaTrader | Futures Desktop | Strategy Builder generates NinjaScript; backtest, optimization and simulated forward [39] | The guide itself warns of overfitting and sim/live differences; does not document external API or full audit | NinjaTrader wins in futures ecosystem; Ezur in promotion protocol |
| TradeStation | Desktop/multi-asset API | EasyLanguage, backtesting, sandbox and stocks/options/futures API [40] | Onboarding and possible delays/failures; risk and audit not detailed | TradeStation wins in retail broker; Ezur in code and own data |
| MetaTrader 5 | Multi-asset EA via broker | Tester with real/generated ticks, delay, requotes, margins, forward and Journal [41] | Pending orders do not receive network delay; margin disabled in pip mode; is not a broker | MT5 wins in tester realism; Ezur in PBO/holdout and contextual UI |
| cTrader | cBots C#/Python local/cloud | FX/CFD, backtesting/optimization, OpenAPI and FIX [42] | Risk and audit not detailed in the recovered guide | cTrader wins on FX brokers; Ezur in auditable directional research |
| MultiCharts | Retail platform | Only their use of the TradeStation API was verified [40] | Official documentation 403; rest **Unverified** [43] | Cannot be qualified with sufficient evidence |
| OctoBot | Python self-hosted | 15+ CCXT exchanges, grid/DCA/AI/TradingView, backtest on manual, paper and live instances [44] | Version 3.0 beta is WIP; very complex mechanisms may not fit | OctoBot wins in exchanges and visual UI; Ezur in gates and decision audit |
| Jesse | Python/Rust, dashboard | Multi-symbol/timeframe, optimization, Monte Carlo, significance, `risk_to_qty` and many live paths [45] | Several premium exchanges, no backtest on some routes and Alpaca beta | Jesse is the closest technical peer; Ezur wins in UI honesty, Jesse in breadth live |
| Superalgos | Visual Node/browser | Data mining, backtesting, paper/live, multi-servidor y nodos de stop [46] | Curva de aprendizaje alta; release 1.6.1 de 2024 pese a actividad reciente | Superalgos gana en flexibilidad visual; Ezur en simplicidad y foco |
| Gekko | Node.js legacy | Strategy, paper/live and backtest plugins with fees/slippage [47] | Archived and not maintained since 2020 | He is not a production candidate in 2026 |
| Zenbot | Node.js/MongoDB legacy | Simulation, paper/live and configurable stops [48] | Archived from 2022; README requires supervision and does not stop excessive losses | He is not a production candidate in 2026 |
| Tribeca | TypeScript market making | Backtester, API, web and quoting/position controls [49] | Master of 2018, stack Node 7.8 and ALL; unconfirmed maintenance | Does not compete with the Ezur directional focus |
| 3Commas | Crypto SaaS | DCA with safety orders, TP/SL/trailing and optimizer; Stop can maintain or close positions [50] | Backtest limited to 30 days; semantics of halt distinct from flatten | 3Commas wins in ease/exchanges; Ezur in deep validation |
| Cryptohopper | Crypto SaaS | Paper with real data and simulated backgrounds [51] | The recovered page does not set backtest, risk or kill switch | Cryptohopper wins in cloud product; Ezur in local transparency |
| Gunbot | Local engine + browser | Backtest spot/futures with trades, drawdown, fees, exposure and ledger [52] | Does not reproduce latency, outages, future liquidity or slippage | Gunbot wins in markets; Ezur on declaring model limits |
| HaasOnline | SaaS/on-premise | Clone paper to live, historical tests, Deactivate and Cancel All Orders [53] | Capacity per license; does not document liquidate-all global | HaasOnline wins in multi-bot operation; Ezur in own code |
| ProfitTrader | local GUI | Test Mode visible, Stop ProfitTrailer and Sell Only Mode [54] | The guide does not confirm backtest, API or maintenance date | ProfitTrader wins in console simplicity; Ezur in research |
| Autoview | Alerts/webhook | Convert alerts into Deribit, `d=1` log-only and Testnet orders [55] | No native backtester; `c=all` and `b=flat` not supported in Deribit | Autoview wins in alert execution; Ezur integrates signal, risk and validation |
| Trade Ideas | Scanner AI + broker | Holly generates signals; Brokerage Plus sends orders to brokers [56] | Money Machine is still in simulated mode; many signals fail and there is no public AI methodology | Trade Ideas wins in discovery; Ezur does not pretend edge or AI execution |
| Composer | Brokerage no-code US | Natural language, backtest with fees/slippage and automatic execution [57] | No documented paper workflow or event log; limited execution window | Composer wins in accessibility; Ezur in local audit |
| Qraft Technologies | Institutional | Execution, monitoring, post-trade and TCA with AI algorithms [58] | No self-serve retail, paper or documented risk controls | It is not a direct retail peer |
| Capitalise.ai | Scenarios in natural language | Backtest, simulation and execution with sizing/stops; partner brokers [59] | Fidelity signals only; no documented audit export | Capitalise wins on expressive UX; Ezur in pipeline control |
| Alertatron | Execution of alerts | Many exchanges, Testnet, logs/PnL, stops and sizing [60] | History limited to 7/30/45 days; latency “<1 s” is vendor claim | Alertatron wins in connectivity; Ezur in research and provenance |
| TradingView Webhooks | Alert Transport | POST with delivery status and registration [61] | It does not execute orders or backtest; 3 s timeout and may fail | TradingView is an input layer, not a full bot |

### 13.1 Patrones que aparecen en la muestra

**Crypto trading bots optimize breadth and ease.** 3Commas, Cryptohopper, Gunbot, HaasOnline, ProfitTrader and Autoview cover many exchanges and paper/live flows, but the reviewed documentation does not confirm an equivalent sealed holdout, walk-forward, Monte Carlo and promotion framework. This does not prove that it does not exist; it does prove that it cannot be assumed.

**Open source is not synonymous with maintained.** OctoBot and Jesse are active from November 2026; Superalgos has recent activity but an old stable release. Gekko and Zenbot are shelved and Tribeca hasn't moved for years. Ezur doesn't have the community of Jesse or OctoBot, but its code and roadmap are local and auditable.

**Retail platforms have mature execution, not automatic validation.** NinjaTrader, TradeStation, MT5 and cTrader offer backtesting, optimization and connection to brokers. Backtest quality and user discipline remain separate. MT5 documents especially rich realism checks; Ezur documents especially rich gates of evidence.

**Quantitative APIs delegate operations to the user.** QuantRocket is the most complete lifecycle in the sample, but requires operating Docker, data, secrets and brokers. Alpaca and IB offer real paper/live with explicit limitations. Ezur does not replace them; It can be a more transparent layer of investigation and control.

**AI is usually signal or composition, not verifiable execution.** Trade Ideas separates Holly from Money Machine, which is still simulated; Composer and Capitalize automate user rules; Alertatron runs external alerts. No recovered source publishes an independent methodology that turns its AI claims into edge evidence.

### 13.2 Where is Ezur

Ezur is not the bot with the most exchanges, nor the easiest, nor the most mature in real execution. Its position is different: **local research and paper terminal with explicit data contract, deterministic reason, auditable book, promotion gates and UI that does not disguise absences**. Jesse and QuantRocket are the most serious technical peers; 3Commas/Cryptohopper/Haas are the operatives; MT5/NinjaTrader/TradeStation are those for retail execution; Trade Ideas/Composer/Capitalise are the expressive automation ones.

The recommendation remains not to imitate the feature count. The next gap that should be closed is the one that the peers do have and Ezur does not: **independent validator, command journal, reconciliation and, only if the edge resists, a limited adapter with a pilot**. Market breadth comes later.

## Bibliography

1. Bailey, David H.; López de Prado, Marcos. *The Deflated Sharpe Ratio*. 2014. https://www.davidhbailey.com/dhbpapers/deflated-sharpe.pdf — Tier 1.
2. Bailey, David H.; Borwein, Jonathan M.; López de Prado, Marcos; Zhu, Qiji Jim. *The Probability of Backtest Overfitting*. 2015/2017. https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf—Tier 1.
3. Backtrader / Daniel Rodriguez. *Broker – Slippage*. https://www.backtrader.com/docu/slippage/slippage/ — Tier 1.
4. SciPy developers. *scipy.stats.bootstrap*. https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.bootstrap.html — Tier 1.
5. Deep, Gagan; Deep, Akash; Lamptey, William. *Interpretable Hypothesis-Driven Trading*. arXiv:2512.12924, 2025. https://arxiv.org/html/2512.12924v1 — Tier 2, preprint.
6. OKX. *OKX API guide*. https://www.okx.com/docs-v5/en/ — Tier 1.
7. NautilusTrader. *Execution*. https://nautilustrader.io/docs/latest/concepts/execution/ — Tier 1.
8. FINRA. *Regulatory Notice 15-09*. 2015. https://www.finra.org/rules-guidance/notices/15-09 — Tier 1.
9. QuantConnect. *Paper Trading*. https://www.quantconnect.com/docs/v2/cloud-platform/live-trading/brokerages/quantconnect-paper-trading — Tier 1.
10. SQLite. *Write-Ahead Logging*. https://www.sqlite.org/wal.html — Tier 1.
11. OpenTelemetry / CNCF. *Logs*. https://opentelemetry.io/docs/concepts/signals/logs/ — Tier 1.
12. Google SRE. *Managing Incidents*. https://sre.google/sre-book/managing-incidents/ — Tier 1.
13. OWASP. *ASVS Overview v5.0.0*. https://asvs.owasp.org/ — Tier 1.
14. React. *Synchronizing with Effects*. https://react.dev/learn/synchronizing-with-effects — Tier 1.
15. Freqtrade. *Bot Basics*. https://www.freqtrade.io/en/stable/bot-basics/ — Tier 1.
16. Backtrader. *Live Trading – Interactive Brokers*. https://www.backtrader.com/docu/live/ib/ib/ — Tier 1.
17. vectorbt. *VectorBT vs PRO*. https://vectorbt.dev/getting-started/upgrade/ — Tier 1.
18. QuantConnect. *Lean README*. https://github.com/QuantConnect/Lean#readme — Tier 1.
19. NautilusTrader. *Live Trading*. https://nautilustrader.io/docs/latest/concepts/live/ — Tier 1.
20. Hummingbot Foundation. *Documentation*. https://hummingbot.org/docs/ — Tier 1.
21. Yin, Don; Miki, Takeshi; Lesnichenko, Vladislav; Gural, Vasyl. *Implementation Risk in Portfolio Backtesting*. arXiv:2603.20319, 2026. https://arxiv.org/html/2603.20319v1 — Tier 2, preprint no verificado.
22. Hudson & Thames. *Chapter 7: Cross-Validation in Finance*. https://github.com/hudson-and-thames/example-notebooks/blob/main/Cross_validation/Chapter7_Cross_Validation.ipynb — Tier 2.
23. Arnott, Rob; Harvey, Campbell; Markowitz, Harry. *A Backtesting Protocol in the Era of Machine Learning*. 2019. https://people.duke.edu/~charvey/Research/Published_Papers/P138_A_backtesting_protocol.pdf — Tier 1.
24. Politis, Dimitris N.; Romano, Joseph P. *The Stationary Bootstrap*. 1994. https://users.ssc.wisc.edu/~bhansen/718/Politis%20Romano.pdf — Tier 1.
25. scikit-learn. *TimeSeriesSplit*. https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html — Tier 1.
26. SQLite. *Backup API*. https://www.sqlite.org/backup.html — Tier 1.
27. FastAPI. *TrustedHostMiddleware*. https://fastapi.tiangolo.com/advanced/middleware/#trustedhostmiddleware — Tier 1.
28. Kent, Karen; Souppaya, Murugiah. *NIST SP 800-92: Guide to Computer Security Log Management*. 2006. https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-92.pdf — Tier 1.
29. Binance. *Spot API Documentation – Trading Endpoints*. https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md — Tier 1.
30. U.S. SEC, Division of Trading and Markets. *Responses to FAQs Concerning Risk Management Controls for Brokers or Dealers with Market Access*. 2014. https://www.sec.gov/divisions/marketreg/faq-15c-5-risk-management-controls-bd.htm — Tier 1.
31. CME Group / EBS. *EBS Dealing Rules: FX Spot+ Appendix*. Effective 2025-04-14. https://www.cmegroup.com/trading/market-tech-and-data-services/files/ebs-dealing-rules-fx-spotplus-appendix-effective-041425.pdf — Tier 1.
32. Binance. *How to manage a local order book correctly* and *Websocket Market Streams*. https://developers.binance.com/en/docs/products/derivatives-trading-usds-futures/websocket-market-streams/How-to-manage-a-local-order-book-correctly.md ; https://developers.binance.com/en/docs/products/derivatives-trading-usds-futures/websocket-market-streams/Connect.md — Tier 1.
33. Freqtrade. *Configuration: Using Dry-run Mode*. https://www.freqtrade.io/en/stable/configuration/#using-dry-run-mode — Tier 1.
34. QuantRocket. *Data-Driven Trading with Python*. https://www.quantrocket.com/ — Tier 1, accessed 2026-11-24.
35. QuantInsti / Blueshift. *API Documentation — Introduction*, v4.0.0. https://blueshift.quantinsti.com/api-docs/introduction.html — Tier 1, accessed 2026-11-24.
36. Alpaca. *Paper Trading*, updated 2026-07-07. https://docs.alpaca.markets/docs/paper-trading/ — Tier 1.
37. Interactive Brokers. *IBKR Trading API Solutions*. https://www.interactivebrokers.com/en/trading/ib-api.php — Tier 1, accessed 2026-11-24.
38. Interactive Brokers. *Paper Trading Account*, modified 2026-10-13. https://www.interactivebrokers.com/campus/glossary-terms/paper-trading-account/ — Tier 1.
39. NinjaTrader. *Strategy Builder: Automated Futures Strategies Without Coding*. https://ninjatrader.com/trading-platform/trading-simulator/automated-futures-strategies-without-coding/ — Tier 1, accessed 2026-11-24.
40. TradeStation. *Fintech Solutions / Developer Portal*. https://developer.tradestation.com/ — Tier 1, accessed 2026-11-24.
41. MetaQuotes. *MetaTrader 5 — Strategy Testing*. https://www.metatrader5.com/en/terminal/help/algotrading/testing — Tier 1, accessed 2026-11-24.
42. Spotware. *cTrader & Store Basics*. https://ctrader.com/guide — Tier 1, accessed 2026-11-24.
43. MultiCharts. *Official Documentation* — retrieval attempt, HTTP 403. https://www.multicharts.com/documentation/ — Tier 1 target, content inaccessible.
44. Drakkar-Software. *OctoBot — Free Open Source Crypto Trading Bot*, master 2026-11-19. https://github.com/Drakkar-Software/OctoBot — Tier 1.
45. Jesse AI. *jesse-ai/jesse — Advanced Python Algorithmic Trading Framework*, release 3.7.0, 2026-11-23. https://github.com/jesse-ai/jesse — Tier 1.
46. Superalgos. *Superalgos/Superalgos — Open-Source Crypto Trading Platform*. https://github.com/Superalgos/Superalgos — Tier 1, checked 2026-11-24.
47. Mike van Rossum / Gekko contributors. *askmike/gekko*, archived 2020-02-16. https://github.com/askmike/gekko — Tier 1.
48. DeviaVir / Zenbot contributors. *DeviaVir/zenbot*, archived 2022-02-15. https://github.com/DeviaVir/zenbot — Tier 1.
49. Michael Grosner. *michaelgrosner/tribeca*, master 2018-02-26. https://github.com/michaelgrosner/tribeca — Tier 1.
50. 3Commas. *How the DCA Bot Works: Strategy & Setup Guide*, 2026-11-24. https://help.3commas.io/en/articles/16281102-how-the-dca-bot-works-strategy-setup-guide — Tier 1.
51. Cryptohopper. *What is Paper Trading*. https://docs.cryptohopper.com/docs/fundamentals/paper-trading — Tier 1, accessed 2026-11-24.
52. Gunbot. *Gunbot Backtesting for Spot & Futures Strategies*, 2026-07-16. https://live.gunbot.com/features/backtesting — Tier 1.
53. HaasOnline. *Bot Management*, 2025-12-15. https://help.haasonline.com/interface/bots/bot-management/ — Tier 1.
54. ProfitTrailer. *Web Interface Guide*. https://wiki.profittrailer.com/en/webinterfaceguide — Tier 1, accessed 2026-11-24.
55. Autoview. *Run a Deribit Trading Bot From Alerts*, 2026-10-18. https://autoview.com/guides/deribit-trading-bot/ — Tier 1.
56. Trade Ideas. *Features: Scanner, Screener, Backtesting, AI*. https://www.trade-ideas.com/features/ — Tier 1, accessed 2026-11-24.
57. Composer. *Composer by SoFi — Trading. Built Better.* https://www.composer.trade/ — Tier 1, accessed 2026-11-24.
58. Qraft Technologies. *Market Intelligence & Execution*. https://www.qraftec.com/market-intelligence-execution — Tier 1, accessed 2026-11-24. Identity caveat: https://qrafts.ai/ is not a trading product.
59. Capitalise.ai. *Explore Trading Features* and *Get Started*. https://capitalise.ai/explore-trading-features/ ; https://capitalise.ai/getstarted/ — Tier 1, accessed 2026-11-24.
60. Alertatron. *Automate trading from TradingView alerts*. https://alertatron.com/ — Tier 1, accessed 2026-11-24.
61. TradingView. *How to configure webhook alerts*. https://www.tradingview.com/support/solutions/43000529348-how-to-configure-webhook-alerts/ — Tier 1, accessed 2026-11-24.
62. OKX. *API Guide v5 — WebSocket / Connect*. https://www.okx.com/docs-v5/en/#overview-websocket-connect — Tier 1, accessed 2026-11-24.
63. Binance. *Spot API — WebSocket Streams*. https://raw.githubusercontent.com/binance/binance-spot-api-docs/master/web-socket-streams.md — Tier 1, accessed 2026-11-24.
64. NautilusTrader. *Actors*. https://nautilustrader.io/docs/latest/concepts/actors/ — Tier 1, accessed 2026-11-24.
65. Freqtrade. *Telegram Usage — pause, stopentry, cancel and forceexit*. https://www.freqtrade.io/en/stable/telegram-usage/ — Tier 1, accessed 2026-11-24.
66. Binance. *Spot API — ENUM Definitions*, source commit 2026-11-11. https://developers.binance.com/en/docs/products/spot/enums — Tier 1.
67. NautilusTrader. *Orders*, source commit 2026-10-16. https://nautilustrader.io/docs/latest/concepts/orders/ — Tier 1.
68. Jesse. *Changelog*, releases 2026-11-03 and 2026-11-23. https://docs.jesse.trade/docs/changelog — Tier 2, official changelog.
69. OKX. *API Guide v5 — Get Instruments*. https://www.okx.com/docs-v5/en/#public-data-rest-api-get-instruments — Tier 1, accessed 2026-11-24.
70. Binance. *Spot API — Filters*. https://developers.binance.com/en/docs/products/spot/filters — Tier 1, accessed 2026-11-24.
71. NautilusTrader. *Instruments*. https://nautilustrader.io/docs/latest/concepts/instruments/ — Tier 1, accessed 2026-11-24.
72. QuantConnect Lean. *SymbolProperties.cs* and *BinanceBrokerageModel.cs*. https://raw.githubusercontent.com/QuantConnect/Lean/master/Common/Securities/SymbolProperties.cs ; https://raw.githubusercontent.com/QuantConnect/Lean/master/Common/Brokerages/BinanceBrokerageModel.cs — Tier 1, official source.
73. QuantConnect Lean. *Key Concepts* and *OrderSizing.cs*. https://www.quantconnect.com/docs/v2/writing-algorithms/trading-and-orders/key-concepts ; https://raw.githubusercontent.com/QuantConnect/Lean/master/Common/Orders/OrderSizing.cs — Tier 1, official docs/source.

## Extractos de fuentes

1. **Deflated Sharpe Ratio.** Adjusts significance by number and dispersion of trials, sample length, skewness and kurtosis. It does not repair leakage, bad data or unrealistic execution.
2. **Probability of Backtest Overfitting.** CSCV estimates the probability that the in-sample winner falls below the out-of-sample median. It does not evaluate the correctness of the backtest nor does it replace a well-sealed holdout.
3. **Backtrader slippage.** Distinguish market, limit, stop and stop-limit; The default slippage parameters can be zero and not all models change with the same configuration.
4. **SciPy bootstrap.** Provides percentual, basic and BCa intervals and RNG control. Coverage assumes random samples; it does not automatically preserve serial dependency.
5. **Walk-forward preprint.** Use strict information, 34 quarters, next-open, costs, intervals and permutations. With 140 operations and p=0.34, it reports a non-significant result.
6. **OKX API.** HMAC-SHA256 signatures, 30 second timestamp, limits per endpoint/user/instrument. `clOrdId` has uniqueness between slopes; cancel accepted is not terminal.
7. **Nautilus execution.** Risk state machine, persistent unknown results, reconciliation and deduplication by `trade_id`.
8. **FINRA 15-09.** Independent validation, segregated testing, limited pilots, monitoring, reconciliation and rapid deactivation.
9. **QuantConnect paper.** Immediate and complete market orders, without slippage by default; Restarts do not preserve algorithm state.
10. **SQLite WAL.** WAL is persistent state and must accompany the database when copying it. `synchronous=FULL` and `NORMAL` have different guarantees against loss of power.
11. **OpenTelemetry logs.** Structured logs with typed fields and automatic correlation with traces. It does not define retention or immutability.
12. **Google SRE incidents.** Separate roles, living document and evidence preservation; practice through drills.
13. **OWASP ASVS.** Versioned requirements to design, develop and test applications and services.
14. **React Effects.** The cleanup should abort or ignore fetch results that are no longer relevant.
15. **Freqtrade basics.** Callbacks live approximately every five seconds versus backtest candle by candle; may cause differences.
16. **Backtrader live IB.** Recommends paper/demo before production and documents status limits and missed messages.
17. **vectorBT PRO.** Community consumes historical arrays; PRO adds cross-validation, stop ladders, optimization and streaming.
18. **Read README.** Modular event-driven platform for backtest/live; Contributions must include tests.
19. **Nautilus live.** Share strategy/execution code, reconcile on boot and expose metrics; the runner does not automatically limit the feed.
20. **Hummingbot docs.** Controllers, paper trading, dashboard/API and `make doctor`; warns about pre-existing public ports.
21. **Implementation risk preprint.** Compares 15 strategies and reports divergences of up to 3.71 percentage points with high costs. It is a lead, not a peer-reviewed conclusion.
22. **Hudson & Thames CV.** Purge overlapping information, eliminate shuffle and apply embargo; Recording only positive results from 1,000 configurations is selection bias.
23. **Backtesting protocol.** Record successful and failed models and variables; adjusting after seeing a holdout makes it in-sample.
24. **Stationary bootstrap.** Resamples blocks of random length preserving internal order; allows recalculation of path-dependent statistics. Its formalization assumes strict stationarity and weak dependence.
25. **TimeSeriesSplit.** Expanding or rolling chronological windows with `gap`; does not purge overlapping labels.
26. **SQLite backup.** Consistent online copy with short locks; Concurrent writes can restart the copy.
27. **TrustedHostMiddleware.** Validates Host and returns 400; it is not authentication, CSRF or Origin validation.
28. **NIST SP 800-92.** Append-only access when possible, files protected with digests and active log tests.
29. **Binance spot API.** `newClientOrderId` is unique among open orders; It is not permanent historical idempotence and allows querying/cancelling by IDs.
30. **SEC market-access controls.** The controls apply to all orders, including computer-generated ones, and must block erroneous parameters before routing. It does not replace pre-trade blocking for subsequent cancellation.
31. **EBS halt semantics.** During a halt, Day Orders are cancelled, matching rejects new orders and cancellations are still allowed. The semantics depend on the venue.
32. **Binance local order book.** Buffer + REST snapshot + continuity `pu`/`u`; a sequence break forces a restart. The connection has ping/pong and a useful life of 24 hours.
33. **Freqtrade dry-run.** Simulates wallets and fills, with maximum slippage of 5%, limits that can become market and open orders assumed without fill after restart. It's a rehearsal, not venue evidence.
34. **QuantRocket.** Self-hosted Python platform with research, backtesting, multi-broker execution, order review and cross-strategy risk. The user operates infrastructure, data and secrets.
35. **Blueshift.** Python event-driven engine with backtest/live API, pipelines, orders and risk. Excludes HFT and warns about rogue code, corrupted feeds and connectivity.
36. **Alpaca paper.** Same API as live, IEX data and random partials. It does not model impact, latency, queue, borrow or various fees; does not validate size against liquidity.
37. **IBKR API.** REST/WebSocket, FIX and TWS API; 175 markets, advanced orders and drop copy. The page does not document a built-in backtester or configurable risk controls.
38. **IBKR paper.** Top-of-book, sin deep book; VWAP/Auction/RFQ/Pegged no soportados y stops complejos se comportan distinto.
39. **NinjaTrader.** Strategy Builder generates NinjaScript with inputs, outputs, stops, targets and filters; backtest, optimization and simulated forward. Warns overfitting and sim/live differences.
40. **TradeStation.** EasyLanguage, backtesting, sandbox and multi-asset API for stocks, options and futures. Onboarding and latency/failures are documented risks.
41. **MetaTrader 5.** Tester with real/generated ticks, delay, requotes, margins, forward and Journal; The trade-request history is documented in the visual tester's Toolbox. Limitations on pending orders and pip margin.
42. **cTrader.** cBots C#/Python, local/cloud execution, FX/CFD, OpenAPI and FIX. The guide confirms backtest/optimization, but does not detail audit/risk.
43. **MultiCharts.** Only integration with TradeStation API was verified; the documentation itself returned 403.
44. **OctoBot.** Python self-hosted, 15+ CCXT exchanges, visual/AI/TradingView strategies, paper and live; Integrated backtest is available in manual instances. Beta 3.0 is WIP.
45. **Jesse.** Python/Rust, dashboard, multi-timeframe, optimization, Monte Carlo, significance and `risk_to_qty`; `risk_per_capital` uses whole percentages. Several features/exchanges are premium or beta.
46. ​​**Superalgos.** Node/browser visual platform with data mining, backtest, paper/live, multi-server and stops. High learning curve and old stable release.
47. **Gekko.** Backtest/paper/live with plugins and fees/slippage; the original repository is archived and unmaintained as of 2020, although maintained forks may exist.
48. **Zenbot.** Simulation/paper/live and stops; archived since 2022 and the README requires supervision.
49. **Tribeca.** Market making TypeScript con backtester, API y controles de quoting; master de 2018 y stack antiguo.
50. **3Commas.** DCA with safety orders, TP/SL/trailing, position limit and 30-day optimizer. Stop can maintain or close positions.
51. **Cryptohopper paper.** Real data with simulated funds; one paper account and bots per exchange. The page does not set backtest/risk/kill switch.
52. **Gunbot.** Backtest spot/futures with ledger, drawdown, fees and exposure. It does not reproduce latency, outages, future liquidity or slippage.
53. **HaasOnline.** Cloned paper→live, historical tests, Deactivate and Cancel All Orders. The capacity of active bots depends on license.
54. **ProfitTrader.** Local GUI with Test Mode, Stop and Sell Only. The guide does not confirm backtest/API or maintenance.
55. **Autoview.** Alerts to Deribit, log-only `d=1`, Testnet and reduce-only orders. It does not have a native backtester and does not support all/flat in Deribit.
56. **Trade Ideas.** Holly generates signals; Brokerage Plus sends orders, but Money Machine remains simulated. There is no public independent AI methodology.
57. **Composer.** No-code/natural language strategies, backtest with costs and automatic execution via brokerage US. No documented paper or event log.
58. **Qraft.** Institutional infrastructure for execution, monitoring and TCA with AI algorithms. No documented self-serve retail workflow.
59. **Capitalize.** Scenarios in natural language with backtest, simulation, sizing and stops. The execution depends on the broker; Fidelity is just signs.
60. **Alertatron.** Run alerts on many exchanges with Testnet, stops, sizing and logs. Trading history is limited to 7/30/45 days per plan; alerts and charts have different retention. Latency is the vendor's claim.
61. **TradingView webhooks.** POST transport of alerts with delivery status. It does not execute orders or backtest; 3 s timeout and possible failures.
62. **OKX WebSocket.** If there is no data for 30 seconds, send ping; if there is no pong, error or reconnection. It's transportation liveness, not a threshold of sailing freshness.
63. **Binance WebSocket.** Ping every 20 seconds, disconnection after one minute without pong; ticker/kline have documented cadences. A `U` jump requires dropping the local workbook and resynchronizing.
64. **Nautilus actors.** Independent market callback timers and alerts. `CONNECTED` indicates transport, not authentication, subscription replay, or adapter ready.
65. **Freqtrade Telegram.** `/pause`/`stopentry` blocks new entries while managing open trades; cancel and `forceexit` are separate actions. The pause does not persist after restart.
66. **Binance enums.** IOC tries to fill before expiration; FOK expires if it cannot be filled completely. They are execution rules, not signal validity.
67. **Nautilus orders.** `PENDING_UPDATE`/`PENDING_CANCEL` remain open and in-flight; Fills after expiration still update order and position. Time-in-force depends on the venue.
68. **Jesse changelog.** Corrects live/paper strategies that operated with unfinished candles and improves the detection of market fills when exchange updates arrive late.
69. **OKX instruments.** `tickSz` is the minimum price increase; `lotSz` the quantity increase and `minSz` the minimum size. Options/events can use tick bands.
70. **Binance filters.** `PRICE_FILTER` requires multiples of `tickSize`; `LOT_SIZE` requires multiples of `stepSize`; `MARKET_LOT_SIZE` defines separate rules for market.
71. **Nautilus instruments.** `price_precision`/`size_precision` are maximum decimals; `price_increment`/`size_increment` are minimum steps. The RiskEngine does not automatically round or validate increments.
72. **Lean SymbolProperties.** Tick, lot and order minimum live by symbol/market/type; The brokerage model validates a minimum of notional.
