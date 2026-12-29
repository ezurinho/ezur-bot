# Skeleton checklist — new repository

Objective: leave a repository that **boots, persists, serves the dashboard and passes the tests** with a null strategy (`NullStrategy`), ready to receive the real strategy in `server/strategy/`.

Skeleton acceptance criteria:

| # | Criterion | Verification |
|---|---|---|
| 1 | Starts and serves the dashboard | `python run.py` → `http://127.0.0.1:8765` responds |
| 2 | Configurable auto start | With `auto_start: true` (default) `running` remains; with `false`, `idle`/`stopped`. No signal, `strategy.signal = null` |
| 3 | Snapshot under contract v1 | `pytest -q` on contract test |
| 4 | Operational persistence | Start, generate events, restart, state restored |
| 5 | Zero references to assets/strategy in infra code | `grep -rn` of tickers and strategy names = 0 results |
| 6 | Frontend compiles | `npm run build` without type errors |
| 7 | Deterministic backtest with null strategy | Golden hash test |

---

## 1. Create (new)

### 1.1 Engine core

| File | Note |
|---|---|
| `run.py` | Startup; `*_HOST`, `*_PORT`, `*_OPEN`, `*_PROFILE_DIR`, `*_CONFIG_PATH`, `*_DB_PATH` |
| `requirements.txt`, `pyproject.toml` | Pinned dependencies |
| `server/__init__.py` | — |
| `server/main.py` | `frontend/dist` FastAPI, lifespan, statics |
| `server/api.py` | REST + `WS /api/ws` |
| `server/engine.py` | `TradingEngine`: state, control, emergency, loop |
| `server/snapshot.py` | **New**: `SnapshotBuilder` (contract v1, all dynamic) |
| `server/config.py` | `Settings` with the 7 groups of section 11 |
| `server/models.py` | `Bar`, `Tick`, `Signal`, `Position`, `Order`, `TradeRecord` |
| `server/risk.py` | `RiskManager`, `RiskDecision` |
| `server/execution.py` | `ExecutionEngine` (fills, brackets, SL/TP) |
| `server/db.py` | `Store` on SQLite WAL |
| `server/migrations.py` | Versioned schema from v1 |
| `server/stats.py` | `compute_stats` |
| `server/schemas.py` | Pydantic snapshot and backtest contracts |
| `server/timeutil.py` | Time zones and session |
| `server/funnel.py` | Evaluation funnel |
| `server/diagnostics.py` | SQLite read-only diagnostics |
| `server/reset.py` | Reboot with backup file |

### 1.2 Strategy Block (Interface Only)

| File | Note |
|---|---|
| `server/strategy/__init__.py` | Exports `BaseStrategy`, `MarketData`, `StrategyOutput` |
| `server/strategy/base.py` | **Document Section 16 Contracts**: `Warmup`, `MarketData`, `Signal`, `Phase`, `Zone`, `Marker`, `Metric`, `StrategyOutput`, `BaseStrategy` |
| `server/strategy/registry.py` | `resolve_strategy(id)`, validation of `params` against `params_model` |
| `server/strategy/null_strategy.py` | `NullStrategy`: no signal, `state="disabled"`, `metrics={}`, `phases=[]`. explicit placeholder |

### 1.3 Market data

| File | Note |
|---|---|
| `server/market/__init__.py` | — |
| `server/market/feed.py` | `MarketFeed`, `SimulatedFeed`, `CSVFeed`, `LiveFeed` (no adapter) |
| `server/market/csv_data.py` | Generic multi-series loading, alignment and validation |
| `server/market/sessions.py` | Calendar, holidays, early closes |
| `server/market/instruments.py` | Specifications, expirations and rolls (formerly `contracts.py`) |
| `server/market/synthetic.py` | Deterministic synthetic generator |
| `server/market/providers/` | Download adapters, one per provider |

### 1.4 Backtesting and validation

| File | Note |
|---|---|
| `server/backtest.py` | `prepare_dataset`, `run_backtest`, `run_variants`, presets |
| `server/confirmatory.py` | Hashes, preflight, holdout seal |
| `server/experiments.py` | Experiment identity and JSONL ledger |
| `server/gates.py` | **New**: validation thresholds as versioned data (today dispersed) |
| `research/validacion_bloques.py` | Block validation design, agnostic |
| `docs/PROTOCOLO_BACKTEST.md` + `.lock.json` | Protocol and lock of the new project |

### 1.5 Frontend

| File | Note |
|---|---|
| `frontend/package.json`, `tsconfig.json`, `vite.config.ts`, `index.html` | Project base |
| `frontend/src/main.tsx`, `App.tsx` | Routes and the 7 views |
| `frontend/src/types.ts` | **Typed mirror of contract v1**; no ticker unions |
| `frontend/src/api.ts` | REST + WebSocket client with reconnection |
| `frontend/src/store.tsx` | Typed global state |
| `frontend/src/utils.ts` | Number format by `format`/`decimals`/`currency` |
| `frontend/src/components/Sidebar.tsx`, `TopBar.tsx` | Navigation and header |
| `frontend/src/components/KvPanel.tsx` | **New**: Generic key-value panel |
| `frontend/src/components/PhaseTimeline.tsx` | **New**: dynamic phases |
| `frontend/src/components/ZoneLayer.tsx` | **New**: zones (`band`/`line`/`box`/`region`) |
| `frontend/src/components/MarkerLayer.tsx` | **New**: markers |
| `frontend/src/components/SymbolsTable.tsx` | **New**: instrument table from `instruments[]` |
| `frontend/src/components/DynamicTable.tsx` | Operation/Order Tables |
| `frontend/src/pages/Dashboard.tsx` | Home |
| `frontend/src/pages/Chart.tsx` | Chart |
| `frontend/src/pages/Operations.tsx` | Trades |
| `frontend/src/pages/History.tsx` | History |
| `frontend/src/pages/Stats.tsx` | Statistics |
| `frontend/src/pages/Config.tsx` | Settings including strategy tab generated from `/api/strategy/schema` |
| `frontend/src/pages/Console.tsx` | Console |

### 1.6 Skeleton tests

| File | Covers |
|---|---|
| `tests/conftest.py` | config, temporary store and minimum dataset fixtures |
| `tests/test_snapshot_contract.py` | Valid snapshot against schema v1 with `NullStrategy` |
| `tests/test_strategy_interface.py` | `NullStrategy` complies with the Protocol; invalid params rejected |
| `tests/test_dynamic_render_contract.py` | Zones/markers/phases with unknown `kind` do not break |
| `tests/test_risk.py` | Order of checks, sizing, windows, cooldown |
| `tests/test_execution.py` | Fills, brackets, slippage, ambiguous bars |
| `tests/test_store.py` | Scheme, migrations, recovery |
| `tests/test_engine.py` | Candle cycle, start/pause/stop control, emergency |
| `tests/test_api_contract.py` | REST/OpenAPI and WS handshake |
| `tests/test_backtest_golden.py` | Determinism with `NullStrategy` |
| `tests/test_no_hardcoded_instruments.py` | **New Keeper**: `server/` (except `market/`) and `frontend/src/` code does not contain tickers or strategy names |

### 1.7 Repository infrastructure

| File | Note |
|---|---|
| `AGENTS.md` | Project rules for agents |
| `.gitignore` | `data/`, `backups/`, `frontend/node_modules`, `frontend/dist`, `__pycache__` |
| `start.bat` | Creates `.venv` and installs dependencies (Windows) |
| `data/.gitkeep`, `backups/.gitkeep`, `profiles/.gitkeep`, `reports/backtest/.gitkeep` | Versioned empty structure |
| `profiles/backtest/config.json`, `profiles/dryrun/config.json` | Isolated profiles with generic example symbols |

---

## 2. Copy from current repo (no logic changes)

| File | Adjustment |
|---|---|
| `server/models.py` | Rename `contracts` → `units` if it still says `contracts` |
| `server/db.py` | None |
| `server/migrations.py` | Reset version to v1 creating only the 5 base tables + backtest index |
| `server/timeutil.py` | None |
| `server/diagnostics.py` | None |
| `server/reset.py` | None |
| `server/confirmatory.py` | Rename lock paths to new project |
| `server/experiments.py` | Rename experiment ID prefix |
| `research/validacion_bloques.py` | None (already generic) |
| `tests/test_validacion_bloques.py` | None |

---

## 3. Rewrite (copy structure, remove coupling)

| File | What to delete | What to keep |
|---|---|---|
| `server/config.py` | `ORBConfig`, `SMTConfig` and any group with strategy name | Group structure, Pydantic validation, atomic save, `.broken` backup |
| `server/engine.py` | Calls to specific phase logic; references to fixed symbols | Candle cycle, session change, control, emergency, `kv` |
| `server/api.py` | Endpoints with strategy names; payloads with fixed fields | Section 13 Endpoint Groups + `GET /api/strategy/schema` |
| `server/risk.py` | Thresholds with setup name; single instrument assumptions | Order of checks, sizing by instrument specification, reasons for rejection |
| `server/execution.py` | Hardcoded `tick_size`/`tick_value` | Fills, brackets, commissions, bounded slippage, ambiguous bars |
| `server/stats.py` | Groupings by "signal type" with fixed values | Section 12 Metrics; grouping by `signal.key` as string |
| `server/backtest.py` | Alignment of three fixed series; strategy named presets | `prepare_dataset`, `run_backtest`, `run_variants`, comparison |
| `server/market/feed.py` | `{SYM_A, SYM_B, SYM_C}` in the tick | `bars: dict[symbol, Bar]` |
| `server/market/csv_data.py` | Column validation by ticker; opening bar requirements | Alignment by timestamp, gaps, sessions, rolls, configurable warmup |
| `server/market/instruments.py` | Wrappers by product | config-driven specification table |
| `server/schemas.py` | `OpeningRange`, `Assessment` with strategy fields | Section 7 Contract v1 |
| `server/snapshot.py` | — | Build everything iterating `settings.instruments` |
| `frontend/src/types.ts` | Unions with tickers; `OpeningRange`/`Assessment` interfaces | Contract v1 types |
| `frontend/src/pages/Chart.tsx` | Layers drawn with their own logic; colors per asset | Candles, series, `ZoneLayer`, `MarkerLayer`, timeframes |
| `frontend/src/pages/Dashboard.tsx` | Widgets with fixed phase names | KPIs, equity curve, `KvPanel`, position |
| `frontend/src/pages/Config.tsx` | Strategy form with hardcoded fields | Tabs and form generated from `params_schema` |
| `frontend/src/pages/Operations.tsx` | Single contract assumptions | Position/orders/generic brackets |
| `docs/ARQUITECTURA.md` | Specific content | Replace with `ARQUITECTURA_BASE.md` |

---

## 4. Delete from new repo

| Element | Reason |
|---|---|
| Any specific module in `server/strategy/` (phases, levels, confirmations and any rules specific to the previous project) | It is the strategy; it is replaced by the `# Here goes the strategy` block |
| `server/gates` or embedded thresholds with criteria tied to the previous strategy | Passed to `server/gates.py` as data |
| Datasets and CSV with tickers from the previous project (`data/bars*.csv`, `data/real/*`) | Old project data |
| `reports/backtest/*` from the previous project | Non-transferable results |
| `profiles/backtest_real/` and `profiles/dryrun/` with old configuration | They are regenerated |
| `docs/PROTOCOLO_BACKTEST.md`, `.lock.json`, development reports, audits | Specific to the previous strategy |
| `frontend/dist/` | Regenerated with `npm run build` |
| `data/*.db`, `data/config.json`, `backups/*` | Local state, never versioned |
| `tests/*` that assert phases, reasons or numbers of the previous strategy | They are replaced by skeletal tests |
| Download scripts with fixed tickers | Parameterize or delete |
| Any inherited `AGENTS.md`/`CLAUDE.md` | A new one is written |

---

## 5. Final skeleton check

```bash
# 1. Backend
python -m pip install -r requirements.txt
python -m pytest -q

# 2. Agnosticism Keeper (should return 0 lines)
python -m pytest -q tests/test_no_hardcoded_instruments.py

# 3. Frontend
cd frontend
npm install
npm run build
cd ..

# 4. Real startup
python run.py
# → http://127.0.0.1:8765 : dashboard, WebSocket connected,
# "Strategy Status" panel empty, no signals, engine stopped

# 5. Persistence
# start engine, generate events, reboot, check restore
```

"Skeleton ready" criteria: All 7 criteria in the initial table pass and `server/strategy/` contains only contracts, registration and `NullStrategy`.
