# Construction plan — agnostic trading terminal

> **For agentic workers:** REQUIRED SUB-SKILL: use `subagent-driven-development` (recommended) or `executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local trading terminal with a deterministic engine, risk, paper execution, persistence and dashboard, whose strategy logic is an interchangeable plugin that is validated with a protocol that can reject it.

**Architecture:** UI-independent `TradingEngine` engine, powered by a multi-series `MarketFeed`; the strategy is a pure plugin (`BaseStrategy.evaluate`) that returns signal, phases, metrics, zones and markers; `RiskManager` and `ExecutionEngine` are the only ones authorized to size and execute; `SnapshotBuilder` composes a generic v1 contract that React renders without knowing assets or strategy.

**Tech Stack:** Python 3.12 · FastAPI · Pydantic v2 · SQLite (WAL) · pytest · React 18 · TypeScript 5 · Vite 5 · Lightweight Charts 4.2 · vitest

**Spec:** `ARQUITECTURA_BASE.md` (contratos) + `CHECKLIST_ESQUELETO.md` (inventario de archivos)

---

## Global Constraints

- `v: 1` snapshot contract; every instrument map uses `symbol` as a key.
- `strategy.phases[].status ∈ {pending, active, done, failed, skipped}`.
- `strategy.metrics.*.format ∈ {number, price, pct, ratio, text, duration, boolean}`.
- `strategy.metrics.*.tone ∈ {neutral, good, bad, warn}`.
- `chart.zones[].kind ∈ {band, line, box, region}`.
- `chart.markers[].kind ∈ {entry, exit, phase, note, warning}`.
- `chart.series[].mode ∈ {raw, normalized, percent}`, `axis ∈ {overlay, secondary}`.
- `chart.timeframes = ["1m", "5m", "15m", "30m"]`.
- `events` retention: 5,000 rows.
- History: pages of 25 rows; `today | week | month | 30d | all` periods.
- Defaults de riesgo: `risk_per_trade_pct = 1.0`, `max_daily_loss_pct = 3.0`, `max_daily_profit_pct = 0.0`, `max_trades_per_day = 3`, `max_units_per_trade = 5`, `max_stop_ticks = 200`, `cooldown_minutes = 5`, `close_at_session_end = true`.
- LIVE arranca solo si `adapter_implemented and live_enabled and live_confirmation`; si falta algo, `RuntimeError`.
- No asset identifier or strategy name in `server/` (except `server/market/`) or `frontend/src/`.
- The strategy does not matter `db`, `engine`, `api` or `execution`.
- All configuration writing is atomic; Corrupt configuration is filed as `.json.broken` and boots with defaults.
- Python: `ruff` + `mypy --strict` in `server/strategy`, `server/risk.py`, `server/schemas.py`. Frontend: `tsc --noEmit` without implicit `any`.

## Review Focus

1. **Snapshot with hot added or removed instruments** — a new symbol in `InstrumentsConfig` appears in `quotes`, `instruments` and `series` without editing code; one removed disappears from the three and leaves no orphan keys.
2. **Strategy that returns empty `phases`, 12 phases or an unknown zone `kind`** — the UI does not launch, does not collapse the layout and registers the unsupported `kind`.
3. **Signal without `stop_price`, with calculated `units` < 1, or repeated with the same `key`** — is rejected with an explicit reason visible in `strategy.rejection` or `risk.block_reason`, never enters a second time.
4. **Ambiguous candle (high and low touch SL and TP on the same bar)** — SL is resolved first, auditable diagnosis is recorded, and the trade's P&L reflects that decision.
5. **Reboot with open position and corrupt config at the same time** — the position and its bracket are restored from `kv`, the config is archived to `.broken`, the engine starts with defaults and the equity is rebuilt from `trades` (never from a saved balance).

---

# Parte A — Plan maestro por fases

Each phase ends in a command-verifiable **gate**. There is no progress without the green door.

| Phase | Deliverable | Duration | Door |
|---|---|---:|---|
| 0 | Decisiones congeladas | 1-2 d | `docs/DECISIONES.md` con 7 ADR firmados |
| 1 | Esqueleto ejecutable | 5-7 d | 7 checks del checklist + `pytest -q` verde |
| 2 | Realistic data and costs | 3-5 days | Validated dataset + cost reconciliation |
| 3 | Estrategia v1 | 3-5 d | Determinismo + golden test |
| 4 | Statistical validation | 5-10 days | Doors G1–G14 |
| 5 | DRY-RUN | 30 d calendar | Deviation vs backtest ≤ 10% |
| 6 | LIVE minimum | continuous | Kill switch tested |
| 7 | Operation and improvement | continuous | Full re-validation by version |

Total until the first real capital decision: **~6-8 weeks of effective work + 30 calendar days of dry-run.**

## Fase 0 — Decisiones congeladas

No code. It is decided and signed; changing this then invalidates validations.

| ADR | Decision | Criterion |
|---|---|---|
| 0.1 | Market and instruments (primary + context) | At least 12 months of history with real volume |
| 0.2 | Data source and its cost | Tick ​​or 1m, with documented contract/maturity |
| 0.3 | Broker or mock execution | If there is no adapter, LIVE is blocked by design |
| 0.4 | Reference capital and drawdown tolerance | Number, not adjective |
| 0.5 | Decision and context temporality | Written in `FeedConfig` |
| 0.6 | Costs: commission, slippage, funding | Broker's real values, not estimates |
| 0.7 | Horario operativo y zona horaria | Con feriados y cierres anticipados |

**Door P0:** the 7 ADRs exist, each one with a number, discarded alternative and reason. Without this, Phase 4 is invalid: a holdout on changing criteria is not a holdout.

## Fase 1 — Esqueleto ejecutable

Task-by-task detail in Part B. Build everything with `NullStrategy`: the engine starts stopped, without signal, and the Strategy Status panel appears empty.

**Door P1 — single command:**

```bash
python -m pytest -q && cd frontend && npm run build && cd .. && python run.py
```

Green if: `pytest` without errors, build without type errors, `GET /api/health` responds, `WS /api/ws` issues the first snapshot with `strategy.signal = null`, and `tests/test_no_hardcoded_instruments.py` returns 0 matches.

## Phase 2 — Realistic data and costs

| Step | What is done | Verification |
|---|---|---|
| 2.1 | Chosen supplier intake (ADR 0.2) | Same dataset downloaded twice ⇒ identical hash |
| 2.2 | Validation: series alignment, gaps, sessions, rolls, warmup | `POST /api/data/validate` on the real dataset ⇒ `ok` |
| 23 | Calendar with holidays and early closures | DST and short session tests |
| 2.4 | Actual costs per instrument in `ExecutionConfig` | Broker commission = configured value |
| 2.5 | Fill model + bounded slippage + ambiguous bars | Reconciliation of 20 real vs. simulated operations |

**Gate P2:** Out of 20 executed trades (by the trader or taken from the broker), the average simulated vs real fill price difference is ≤ 1 tick and the simulated net P&L is within ±5%. If it cannot be measured, `[NO MEDIBLE]` is declared and Phase 6 is not authorized.

## Phase 3 — Strategy v1

A single hypothesis. A. No "let's try it too."

| Paso | Entregable |
|---|---|
| 3.1 | `docs/ESTRATEGIA.md`: economic hypothesis, why inefficiency exists, what would break it |
| 3.2 | Input/output rules in pseudocode with named parameters and default values ​​|
| 3.3 | `server/strategy/<id>.py` con `params_model` y `evaluate()` |
| 3.4 | `warmup_requirements()` consistent with the dataset |
| 3.5 | Test unitario con fixture de velas congelado |
| 3.6 | Golden backtest test with reproducible hash |

**Port P3:** same dataset ⇒ same hash in 3 executions; `evaluate()` does not touch network, disk or system clock (test with monkeypatch that launches if invoked); All 8 guardrails of section 16 of the spec have testing.

## Phase 4 — Statistical validation

Pre-registered protocol **before** looking at results. Lock on `.lock.json`, frozen.

| Etapa | Regla | Rechazo |
|---|---|---|
| Development | Windows W1–W6 over the design period | — |
| Determinismo | W1 dos veces ⇒ mismo resultado | G2 falla |
| Integridad | Dataset, rolls y series coherentes | G1/G3/G14 fallan |
| Sample | ≥ 80 operations, ≥ 20 per direction | G4 fails |
| Edge | PF ≥ 1.25 y expectativa ≥ +0.10 R | G5 falla |
| Risk | DD ≤ 2% of capital and worst streak ≤ 8 | G6 fails |
| Consistencia | ≥ 4/6 bloques con PF > 1.0 | G7 falla |
| Costes | PF ≥ 1.10 con costes duplicados | G8 falla |
| Concentration | P&L > 0 without top 5; top-5 ≤ 50% | G9/G10 fail |
| Significancia | IC bootstrap 80 % > 0 (10.000 remuestras, semilla fija) | G11 falla |
| Symmetry | Shorts with minimum sample and PF | G12 fails |
| Datos ambiguos | ≤ 5 % de barras ambiguas | G13 falla |
| Holdout | Sellado; ≥ 18 ops, PF ≥ 1.00, DD ≤ 2.5 % | H1–H5 fallan |

**Door P4:** the 14 hard doors in green **and** the holdout executed only once. Insufficient sample ⇒ `INCONCLUSO`, non-approval. A `pass` does not authorize LIVE.

## Fase 5 — DRY-RUN

30 minimum calendar days with real data and simulated fills.

| Control Metric | Threshold |
|---|---|
| Slippage vs backtest deviation | ≤ 10% |
| Deviation of PF vs backtest | ≤ 10% |
| Signals lost due to feed errors | 0 not justified |
| Divergencia de estado (snapshot vs `kv`) | 0 |
| Engine uptime during operating hours | ≥ 99% |

**Gate P5:** the five metrics in range and a manual review of all simulated trades against the chart. Any deviation > 10% returns to Phase 3, not Phase 6.

## Phase 6 — LIVE minimum

- 1 unit per operation, regardless of what the sizing says.
- Daily loss limit at half of the configured one.
- Kill switch probado en dry-run antes de usarlo en real.
- Mandatory weekly review; two weeks with degradation ⇒ return to Phase 5.

**Gate P6:** daily reconciliation broker position vs `kv` with difference 0, and a complete session closure without manual intervention.

## Phase 7 — Operation and improvement

- Degradation detection: Rolling PF of 20 operations below 1.0 for 2 weeks ⇒ alert and review.
- Semantic versioning of the strategy; no hot parameter changes.
- Each change re-executes complete Phase 4. No exceptions.

## What "super good" means — and what it doesn't

What this plan **does** guarantee, measurable:

| Property | How to measure it |
|---|---|
| Determinism | Same input ⇒ same output hash, 3 runs |
| Absence of lookahead | Test that prohibits indexing bars after `md.clock` |
| Realistic costs | Reconciliation against actual fills, ±1 tick |
| Robustez fuera de muestra | Holdout sellado + walk-forward + Monte Carlo |
| Rechazo de sobreajuste | Sensibilidad ±10 %/±20 % y costes ×2 |
| Risk control | Hard limits with test for each one |

What this plan does **not** guarantee: that the strategy will make money. No plan can. A technically perfect system on a no-edge hypothesis loses money in a very orderly manner. Phase 4 exists to be discovered before risking capital.

## Criterios de muerte del proyecto

Se detiene y se replantea cuando:

1. Three different hypotheses fail G5 or G9 in the same development window.
2. The holdout, executed once, fails H3.
3. The dry-run deviates > 10% compared to the backtest in two consecutive periods and the cause is not a reproducible bug.
4. Cost reconciliation cannot be measured (P2 not measurable) and the intention is to move to LIVE as well.

## Riesgos

| Risk | Prob. | Impact | Mitigation |
|---|---|---|---|
| Overfitting due to iterating over the same period | High | High | Sealed holdout, protocol with lock, death criteria |
| Data with gaps or poorly resolved rolls | Medium | High | Validator in P2 + dataset hash in each execution |
| Underestimated costs | Medium | High | P2 with real fills; G8 with costs ×2 |
| Accidental docking UI↔strategy | Medium | Medium | `test_no_hardcoded_instruments.py` in IC |
| Recovery after inconsistent reboot | Low | High | Phase 1 test with open position + corrupt config |
| Parameter drift during dry-run | Medium | High | No hot shifting; each change re-validates |

---

# Part B — Implementation of Phase 1 (task-by-task)

12 tasks. Each one leaves the repository green and commitable. Order by contract dependency.

## Ruta de trabajo

`C:\Users\Administrator\Downloads\bot-base` (new repository). The "copy and clean" path replaces T1–T4 with the cleanup described in `CHECKLIST_ESQUELETO.md` §2–§4 and keeps the rest identical.

---

### Task 1: Minimum boot and healthcheck

**Files:**
- Create: `pyproject.toml`, `requirements.txt`, `.gitignore`, `run.py`, `server/__init__.py`, `server/main.py`, `tests/conftest.py`
- Test: `tests/test_api_contract.py`

**Interfaces:**
- Consumes: nada.
- Produces: `run.py:main()`, `server.main:app` (`FastAPI`), `GET /api/health → {"status": "ok", "version": str}`.

- [ ] **Step 1: Escribir el test que falla**

```python
def test_health_returns_ok(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
```

- [ ] **Step 2: Ejecutarlo y verlo fallar**

Run: `pytest tests/test_api_contract.py::test_health_returns_ok -v`
Expected: FAIL — `ModuleNotFoundError: server.main`

- [ ] **Step 3: Implementar `server/main.py` con `create_app() -> FastAPI` y montar `/api/health`**

`app = create_app()` at module level. `conftest.py` defines the fixture `client` with `TestClient(app)`.

- [ ] **Step 4: Ejecutarlo y verlo pasar**

Run: `pytest tests/test_api_contract.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml requirements.txt .gitignore run.py server/__init__.py server/main.py tests/
git commit -m "feat: bootstrap fastapi app with health endpoint"
```

---

### Task 2: Contratos de estrategia y NullStrategy

**Files:**
- Create: `server/strategy/__init__.py`, `server/strategy/base.py`, `server/strategy/null_strategy.py`, `server/strategy/registry.py`
- Test: `tests/test_strategy_interface.py`

**Interfaces:**
- Consumes: nada.
- Produces:
  - `base.py`: `Warmup(bars: dict[str, int], session_ready: bool)`, `MarketData(session, clock, primary, bars, params, context)`, `Signal(key, side, strength, reason, ts, valid_until, stop_price, target_price)`, `Phase(key, label, status, ts, detail)`, `Zone(id, kind, label, from_ts, to_ts, price_low, price_high, style, active)`, `Marker(id, ts, price, kind, side, label)`, `Metric(label, value, format, unit, tone, group)`, `StrategyOutput(state, state_label, phases, signal, rejection, metrics, zones, markers, notes)`, `BaseStrategy` (Protocol con `id`, `name`, `version`, `params_model`, `warmup_requirements()`, `evaluate(md)`).
  - `null_strategy.py`: `class NullStrategy` con `id="null"`, `version="0.0.0"`, `params_model=NullParams`, `state="disabled"`, `signal=None`.
  - `registry.py`: `resolve_strategy(strategy_id: str, params: dict) -> BaseStrategy`, `strategy_schema(strategy_id: str) -> dict`.

- [ ] **Step 1: Escribir el test que falla**

```python
def test_null_strategy_satisfies_protocol():
    s = NullStrategy()
    assert isinstance(s, BaseStrategy)
    assert s.warmup_requirements() == Warmup(bars={}, session_ready=False)

def test_null_strategy_emits_no_signal(md_fixture):
    out = NullStrategy().evaluate(md_fixture)
    assert out.signal is None
    assert out.state == "disabled"
    assert out.phases == []

def test_registry_rejects_unknown_id():
    with pytest.raises(KeyError):
        resolve_strategy("does-not-exist", {})

def test_registry_rejects_invalid_params():
    with pytest.raises(ValidationError):
        resolve_strategy("null", {"unexpected": 1})
```

- [ ] **Step 2: Ejecutarlo y verlo fallar**

Run: `pytest tests/test_strategy_interface.py -v`
Expected: FAIL — `ImportError: server.strategy.base`

- [ ] **Step 3: Implement the four files with the exact signatures of the Interfaces block**

`BaseStrategy` as `Protocol` with `@runtime_checkable`. `null_strategy.py` does not import anything from `server/` except `base`.

- [ ] **Step 4: Ejecutarlo y verlo pasar**

Run: `pytest tests/test_strategy_interface.py -v`
Expected: 4 PASS

- [ ] **Step 5: Commit**

```bash
git add server/strategy/ tests/test_strategy_interface.py
git commit -m "feat: add strategy protocol, null strategy and registry"
```

---

### Task 3: Models, Settings and atomic persistence

**Files:**
- Create: `server/models.py`, `server/config.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Consumes: `Warmup` of Task 2 (only for `warmup_bars` defaults).
- Produces:
  - `models.py`: `Bar(t, o, h, l, c, v)`, `Tick(ts, bars: dict[str, Bar])`, `Position(symbol, side, units, entry_price, stop_price, target_price, opened_ts)`, `Order(id, symbol, side, units, kind, price, status)`, `TradeRecord(...)`.
  - `config.py`: `InstrumentsConfig`, `StrategyConfig`, `RiskConfig`, `ExecutionConfig`, `FeedConfig`, `LiveConfig`, `UIConfig`, `Settings`, `load_settings(path) -> Settings`, `save_settings(settings, path)`, `apply_settings(settings, patch) -> Settings`.

- [ ] **Step 1: Escribir el test que falla**

```python
def test_defaults_match_spec():
    s = Settings()
    assert s.risk.risk_per_trade_pct == 1.0
    assert s.risk.max_daily_loss_pct == 3.0
    assert s.risk.max_trades_per_day == 3
    assert s.risk.cooldown_minutes == 5
    assert s.execution.fill_model == "next_open"
    assert s.live.live_enabled is False

def test_corrupt_config_is_archived_and_defaults_restored(tmp_path):
    p = tmp_path / "config.json"
    p.write_text("{not json")
    s = load_settings(p)
    assert s.risk.risk_per_trade_pct == 1.0
    assert (tmp_path / "config.json.broken").exists()

def test_save_is_atomic(tmp_path):
    p = tmp_path / "config.json"
    save_settings(Settings(), p)
    assert json.loads(p.read_text())["risk"]["risk_per_trade_pct"] == 1.0
    assert not (tmp_path / "config.json.tmp").exists()

def test_apply_rejects_invalid_patch():
    with pytest.raises(ValidationError):
        apply_settings(Settings(), {"risk": {"risk_per_trade_pct": 150}})
```

- [ ] **Step 2: Verlo fallar**

Run: `pytest tests/test_config.py -v`
Expected: FAIL — `ImportError`

- [ ] **Step 3: Implementar `models.py` y `config.py`**

Atomic writing via `tmp` + `os.replace`. `model_config = ConfigDict(extra="forbid")` in all groups.

- [ ] **Step 4: Verlo pasar**

Run: `pytest tests/test_config.py -v`
Expected: 4 PASS

- [ ] **Step 5: Commit**

```bash
git add server/models.py server/config.py tests/test_config.py
git commit -m "feat: add domain models and validated settings with atomic persistence"
```

---

### Task 4: Store SQLite WAL y migraciones v1

**Files:**
- Create: `server/db.py`, `server/migrations.py`
- Test: `tests/test_store.py`

**Interfaces:**
- Consumes: `Bar`, `TradeRecord` de Task 3.
- Produces:
  - `db.py`: `Store(db_path)` with `insert_trade`, `list_trades(limit, offset, filters)`, `insert_event`, `list_events(limit, level)`, `count_events()`, `append_equity`, `equity_curve`, `kv_get(key)`, `kv_set(key, value)`, `save_backtest`, `list_backtest_runs(cursor, limit)`, `schema_version()`, `close()`, `SCHEMA_VERSION`.
  - `migrations.py`: `apply_migrations(conn)`, `CURRENT_VERSION = 1`.

- [ ] **Step 1: Escribir el test que falla**

```python
def test_store_creates_v1_schema(store):
    tables = {r[0] for r in store.conn.execute("select name from sqlite_master where type='table'")}
    assert {"trades", "events", "equity", "kv", "backtests", "schema_migrations"} <= tables

def test_wal_enabled(store):
    assert store.conn.execute("pragma journal_mode").fetchone()[0].lower() == "wal"

def test_events_capped_at_5000(store):
    for i in range(5010):
        store.insert_event(level="info", category="t", message=str(i))
    assert store.count_events() == 5000

def test_migrations_are_idempotent(store):
    apply_migrations(store.conn)
    apply_migrations(store.conn)
    assert store.schema_version() == 1
```

- [ ] **Step 2: Verlo fallar**

Run: `pytest tests/test_store.py -v`
Expected: FAIL — `ImportError`

- [ ] **Step 3: Implementar `db.py` y `migrations.py`**

`PRAGMA journal_mode=WAL`, `synchronous=NORMAL`. Retention of `events` with `DELETE ... WHERE id NOT IN (SELECT id ORDER BY id DESC LIMIT 5000)` within the same transaction.

- [ ] **Step 4: Verlo pasar**

Run: `pytest tests/test_store.py -v`
Expected: 4 PASS

- [ ] **Step 5: Commit**

```bash
git add server/db.py server/migrations.py tests/test_store.py
git commit -m "feat: add sqlite wal store with versioned migrations"
```

---

### Task 5: SnapshotBuilder (contrato v1)

**Files:**
- Create: `server/schemas.py`, `server/snapshot.py`
- Test: `tests/test_snapshot_contract.py`, `tests/test_dynamic_render_contract.py`

**Interfaces:**
- Consumes: `Settings` (T3), `Store` (T4), `StrategyOutput` (T2).
- Produces: `SnapshotBuilder(settings, store).build(state: EngineState) -> dict`, and the Pydantic models `Snapshot`, `SnapshotData`, `StrategyBlock`, `PhaseModel`, `KvEntryModel`, `ZoneModel`, `MarkerModel`, `SeriesModel`, `QuoteModel`, `InstrumentModel`.

- [ ] **Step 1: Escribir el test que falla**

```python
def test_snapshot_validates_against_schema(builder_with_null):
    snap = builder_with_null.build(engine_state_stopped)
    Snapshot.model_validate(snap)
    assert snap["v"] == 1
    assert snap["data"]["strategy"]["signal"] is None
    assert snap["data"]["strategy"]["phases"] == []

def test_quotes_follow_configured_instruments(builder):
    builder.settings.instruments.items = [mk_instrument("AAA"), mk_instrument("BBB")]
    snap = builder.build(engine_state_stopped)
    assert set(snap["data"]["quotes"]) == {"AAA", "BBB"}
    assert {i["symbol"] for i in snap["data"]["instruments"]} == {"AAA", "BBB"}

def test_removed_instrument_leaves_no_orphan_quote(builder):
    builder.settings.instruments.items = [mk_instrument("AAA")]
    snap = builder.build(engine_state_stopped)
    assert set(snap["data"]["quotes"]) == {"AAA"}

def test_unknown_zone_kind_is_dropped_and_logged(builder, caplog):
    snap = builder.build(state_with_zone_kind("hexagon"))
    assert all(z["kind"] != "hexagon" for z in snap["data"]["chart"]["zones"])
    assert "unsupported zone kind" in caplog.text

def test_phases_arbitrary_length(builder):
    for n in (0, 3, 12):
        snap = builder.build(state_with_phases(n))
        assert len(snap["data"]["strategy"]["phases"]) == n
        Snapshot.model_validate(snap)
```

- [ ] **Step 2: Verlo fallar**

Run: `pytest tests/test_snapshot_contract.py tests/test_dynamic_render_contract.py -v`
Expected: FAIL — `ImportError`

- [ ] **Step 3: Implementar `schemas.py` y `snapshot.py`**

`schemas.py` uses `Literal` for all enums in the Global Constraints block. `snapshot.py` iterates `settings.instruments.items` for `quotes` and `instruments`; discards and registers unknown `kind`.

- [ ] **Step 4: Verlo pasar**

Run: `pytest tests/test_snapshot_contract.py tests/test_dynamic_render_contract.py -v`
Expected: 5 PASS

- [ ] **Step 5: Commit**

```bash
git add server/schemas.py server/snapshot.py tests/test_snapshot_contract.py tests/test_dynamic_render_contract.py
git commit -m "feat: add agnostic snapshot contract v1"
```

---

### Task 6: RiskManager

**Files:**
- Create: `server/risk.py`
- Test: `tests/test_risk.py`

**Interfaces:**
- Consumes: `Signal` (T2), `RiskConfig`/`InstrumentsConfig` (T3), `Position` (T3).
- Produces: `RiskManager(config).evaluate(signal: Signal, portfolio: PortfolioState) -> RiskDecision`, `RiskDecision(approved: bool, code: str, message: str, units: int, risk_per_unit: float)`.

- [ ] **Step 1: Escribir el test que falla**

```python
@pytest.mark.parametrize("setup,expected_code", [
    ("emergency", "emergency_active"),
    ("open_position", "position_open"),
    ("pending_order", "order_pending"),
    ("max_trades", "max_trades_reached"),
    ("outside_window", "outside_window"),
    ("daily_loss", "daily_loss_limit"),
    ("cooldown", "cooldown_active"),
])
def test_rejection_order_and_codes(rm_factory, setup, expected_code):
    d = rm_factory(setup).evaluate(signal_long_2ticks, portfolio_for(setup))
    assert d.approved is False and d.code == expected_code

def test_sizing_uses_instrument_spec(rm_factory):
    d = rm_factory("clean").evaluate(signal_long_2ticks, portfolio_equity_25000)
    # 25000 * 1% = 250 presupuesto; riesgo/unidad = 2 ticks * 0.5 = 1.0
    assert d.units == 5          # capado por max_units_per_trade
    assert d.risk_per_unit == 1.0

def test_size_below_one_is_rejected(rm_factory):
    d = rm_factory("clean", max_stop_ticks=200).evaluate(signal_with_huge_stop, portfolio_equity_50)
    assert d.approved is False and d.code == "size_below_minimum"

def test_signal_without_stop_is_rejected():
    with pytest.raises(ValidationError):
        Signal(key="k", side="long", reason="r", ts=now(), stop_price=None)
```

- [ ] **Step 2: Verlo fallar**

Run: `pytest tests/test_risk.py -v`
Expected: FAIL — `ImportError`

- [ ] **Step 3: Implement `risk.py` in the exact order of the spec (section 10)**

`sizing = floor(equity * pct / 100 / risk_per_unit)`, layered by `max_units_per_trade`. `[start, end)` semi-open window.

- [ ] **Step 4: Verlo pasar**

Run: `pytest tests/test_risk.py -v`
Expected: 10 PASS

- [ ] **Step 5: Commit**

```bash
git add server/risk.py tests/test_risk.py
git commit -m "feat: add risk manager with ordered checks and instrument-based sizing"
```

---

### Task 7: ExecutionEngine

**Files:**
- Create: `server/execution.py`
- Test: `tests/test_execution.py`

**Interfaces:**
- Consumes: `RiskDecision` (T6), `Bar`/`Position`/`Order`/`TradeRecord` (T3), `ExecutionConfig` (T3).
- Produces: `ExecutionEngine(config).arm(decision, signal)`, `.on_bar(bars: dict[str, Bar]) -> list[ExecutionEvent]`, `.close(reason)`, `.cancel_all()`, `.position`, `.orders`.

- [ ] **Step 1: Escribir el test que falla**

```python
def test_fill_at_next_open_with_bounded_slippage(engine):
    engine.arm(decision_long, signal_long)
    engine.on_bar({"AAA": bar(o=100.0, h=101.0, l=99.8)})
    assert engine.position.entry_price == pytest.approx(100.0 + 1 * 0.25)  # slippage 1 tick

def test_stop_and_target_placed_from_signal(engine):
    engine.arm(decision_long, signal_long)
    engine.on_bar({"AAA": bar(o=100.0)})
    assert engine.position.stop_price == signal_long.stop_price
    assert engine.position.target_price == signal_long.target_price

def test_ambiguous_bar_resolves_stop_first(engine):
    engine.arm(decision_long, signal_long)
    events = engine.on_bar({"AAA": bar(o=100.0, h=102.5, l=99.5)})
    assert events[-1].exit_reason == "stop"
    assert events[-1].diagnostics["ambiguous_bar"] is True

def test_commission_applied_per_side(engine):
    engine.arm(decision_long, signal_long)
    engine.on_bar({"AAA": bar(o=100.0)})
    trade = engine.close("manual")
    assert trade.fees == pytest.approx(2 * 0.62 * decision_long.units)
```

- [ ] **Step 2: Verlo fallar**

Run: `pytest tests/test_execution.py -v`
Expected: FAIL — `ImportError`

- [ ] **Step 3: Implementar `execution.py`**

Conservative convention in the face of ambiguity: SL first, with `diagnostics["ambiguous_bar"] = True`.

- [ ] **Step 4: Verlo pasar**

Run: `pytest tests/test_execution.py -v`
Expected: 4 PASS

- [ ] **Step 5: Commit**

```bash
git add server/execution.py tests/test_execution.py
git commit -m "feat: add execution engine with brackets and ambiguous bar diagnostics"
```

---

### Task 8: TradingEngine

**Files:**
- Create: `server/engine.py`, `server/timeutil.py`
- Test: `tests/test_engine.py`

**Interfaces:**
- You consume: all of the above.
- Produces: `TradingEngine(settings, store, feed, strategy)`, `EngineState(status, mode, session, strategy_output, position, orders, risk, day_stats)`, methods `start()`, `pause()`, `stop()`, `emergency_on()`, `emergency_off()`, `_process(tick)`, `snapshot() -> dict`.

- [ ] **Step 1: Escribir el test que falla**

```python
def test_engine_starts_stopped(engine):
    assert engine.state.status == "stopped"
    assert engine.snapshot()["data"]["strategy"]["signal"] is None

def test_session_change_resets_daily_counters(engine):
    engine.start()
    engine._process(tick_on_day(1))
    engine._process(tick_on_day(2))
    assert engine.state.day_stats.trades == 0
    assert any(e.category == "session" for e in engine.store.list_events(10))

def test_strategy_not_evaluated_when_paused(engine, spy_strategy):
    engine.start(); engine.pause()
    engine._process(tick_on_day(1))
    assert spy_strategy.calls == 0

def test_emergency_persists_across_restart(store, settings):
    e1 = TradingEngine(settings, store, feed_stub, NullStrategy()); e1.emergency_on()
    e2 = TradingEngine(settings, store, feed_stub, NullStrategy())
    assert e2.snapshot()["data"]["risk"]["blocked"] is True

def test_restart_restores_position_and_bracket(store, settings):
    seed_open_position(store, entry=100.5, stop=99.75, target=102.25)
    e = TradingEngine(settings, store, feed_stub, NullStrategy())
    assert e.state.position.stop_price == 99.75
    assert e.state.position.target_price == 102.25
```

- [ ] **Step 2: Verlo fallar**

Run: `pytest tests/test_engine.py -v`
Expected: FAIL — `ImportError`

- [ ] **Step 3: Implement `timeutil.py` (session, DST) and `engine.py` with the 7-step cycle of the spec (section 5)**

The state of emergency persists in `kv["emergency"]`; the position at `kv["position"]`.

- [ ] **Step 4: Verlo pasar**

Run: `pytest tests/test_engine.py -v`
Expected: 5 PASS

- [ ] **Step 5: Commit**

```bash
git add server/engine.py server/timeutil.py tests/test_engine.py
git commit -m "feat: add trading engine with session handling and crash recovery"
```

---

### Task 9: API REST y WebSocket

**Files:**
- Create: `server/api.py`
- Modify: `server/main.py` (mount router and motor lifespan)
- Test: `tests/test_api_contract.py`

**Interfaces:**
- Consumes: `TradingEngine` (T8), `Settings` (T3), `Store` (T4), `Snapshot` (T5).
- Produces: router `/api` with spec section 13 groups, `WS /api/ws` with `{"type": "snapshot"|"event", "data": {...}}`, `GET /api/strategy/schema`.

- [ ] **Step 1: Escribir el test que falla**

```python
def test_openapi_exposes_all_groups(client):
    paths = client.get("/openapi.json").json()["paths"]
    for p in ["/api/health", "/api/status", "/api/config", "/api/bot/{action}",
              "/api/position/close", "/api/orders/cancel", "/api/emergency",
              "/api/trades", "/api/events", "/api/stats", "/api/chart/history",
              "/api/strategy/schema"]:
        assert p in paths

def test_config_put_rejects_invalid(client):
    assert client.put("/api/config", json={"risk": {"risk_per_trade_pct": 150}}).status_code == 422

def test_ws_sends_snapshot_on_connect(client):
    with client.websocket_connect("/api/ws") as ws:
        msg = ws.receive_json()
        assert msg["type"] == "snapshot"
        Snapshot.model_validate(msg["data"])

def test_ws_snapshot_has_no_strategy_specific_keys(client):
    with client.websocket_connect("/api/ws") as ws:
        data = ws.receive_json()["data"]
        assert set(data["strategy"]) == {"id", "name", "version", "state", "state_label",
                                         "phases", "metrics", "signal", "rejection"}
```

- [ ] **Step 2: Verlo fallar**

Run: `pytest tests/test_api_contract.py -v`
Expected: FAIL — 404 en rutas

- [ ] **Step 3: Implement `api.py` with `EventHub` (one `asyncio.Queue` per client) and the lifespan that starts/stops the motor**

- [ ] **Step 4: Verlo pasar**

Run: `pytest tests/test_api_contract.py -v`
Expected: 5 PASS

- [ ] **Step 5: Commit**

```bash
git add server/api.py server/main.py tests/test_api_contract.py
git commit -m "feat: add rest and websocket api with snapshot contract"
```

---

### Task 10: Deterministic backtest and agnosticism guardian

**Files:**
- Create: `server/backtest.py`, `tests/fixtures/dataset_min.csv`, `tests/test_backtest_golden.py`, `tests/test_no_hardcoded_instruments.py`
- Test: los dos anteriores

**Interfaces:**
- Consumption: `TradingEngine` (T8), minimum `CSVFeed` (T11, advanced as stub in `tests/conftest.py`).
- You produce: `run_backtest(settings, dataset, strategy) -> BacktestResult`, with `.metrics: dict`, `.equity: list[float]`, `.trades: list[TradeRecord]`, `.dataset_id: str`.

- [ ] **Step 1: Escribir el test que falla**

```python
def test_backtest_is_deterministic():
    h = {sha256_of(run_backtest(settings_fixture, dataset_fixture, NullStrategy()))
         for _ in range(3)}
    assert len(h) == 1

def test_backtest_with_null_strategy_produces_no_trades():
    r = run_backtest(settings_fixture, dataset_fixture, NullStrategy())
    assert r.trades == []
    assert r.metrics["trades"] == 0

def test_no_hardcoded_instruments_in_source():
    banned = re.compile(r"\b(MNQ|NQ|ES|ORB|SMT)\b")
    offenders = [p for p in SOURCE_PATHS if banned.search(p.read_text())]
    assert offenders == []
```

- [ ] **Step 2: Verlo fallar**

Run: `pytest tests/test_backtest_golden.py tests/test_no_hardcoded_instruments.py -v`
Expected: FAIL — `ImportError`

- [ ] **Step 3: Implement `backtest.py` reusing `TradingEngine` in `backtest` mode (same risk and execution, without `asyncio`)**

- [ ] **Step 4: Verlo pasar**

Run: `pytest tests/test_backtest_golden.py tests/test_no_hardcoded_instruments.py -v`
Expected: 3 PASS

- [ ] **Step 5: Commit**

```bash
git add server/backtest.py tests/fixtures/ tests/test_backtest_golden.py tests/test_no_hardcoded_instruments.py
git commit -m "feat: add deterministic backtest and agnosticism guard"
```

---

### Task 11: Multi-series feed and synthetic data

**Files:**
- Create: `server/market/__init__.py`, `server/market/feed.py`, `server/market/csv_data.py`, `server/market/sessions.py`, `server/market/instruments.py`, `server/market/synthetic.py`
- Test: `tests/test_feed.py`, `tests/test_csv_data.py`

**Interfaces:**
- Consumes: `Bar`/`Tick` (T3), `FeedConfig`/`InstrumentsConfig` (T3).
- Produces: `MarketFeed.iter_ticks() -> Iterator[Tick]`, `SimulatedFeed(seed_date, instruments)`, `CSVFeed(path, instruments)`, `LiveFeed` (lanza `NotImplementedError`), `validate_dataset(path, instruments) -> ValidationReport`, `next_active(symbol, date)`.

- [ ] **Step 1: Escribir el test que falla**

```python
def test_synthetic_feed_is_deterministic_for_same_date():
    a = list(islice(SimulatedFeed(seed_date="2026-01-15", instruments=three).iter_ticks(), 50))
    b = list(islice(SimulatedFeed(seed_date="2026-01-15", instruments=three).iter_ticks(), 50))
    assert a == b

def test_feed_emits_tick_keyed_by_configured_symbols():
    tick = next(SimulatedFeed(seed_date="2026-01-15", instruments=["AAA", "BBB"]).iter_ticks())
    assert set(tick.bars) == {"AAA", "BBB"}

def test_csv_validation_flags_misaligned_timestamps(tmp_path):
    rep = validate_dataset(write_csv(tmp_path, misaligned=True), instruments=["AAA", "BBB"])
    assert rep.ok is False
    assert "misaligned" in rep.errors[0].code

def test_live_feed_without_adapter_raises():
    with pytest.raises(NotImplementedError):
        next(LiveFeed().iter_ticks())
```

- [ ] **Step 2: Verlo fallar**

Run: `pytest tests/test_feed.py tests/test_csv_data.py -v`
Expected: FAIL — `ImportError`

- [ ] **Step 3: Implement the six modules**

`synthetic.py` uses date-seeded RNG. `LiveFeed` without adapter always launches.

- [ ] **Step 4: Verlo pasar**

Run: `pytest tests/test_feed.py tests/test_csv_data.py -v`
Expected: 4 PASS

- [ ] **Step 5: Commit**

```bash
git add server/market/ tests/test_feed.py tests/test_csv_data.py
git commit -m "feat: add multi-symbol feed, dataset validation and synthetic generator"
```

---

### Task 12: Frontend — 7 views and dynamic rendering

**Files:**
- Create: `frontend/package.json`, `tsconfig.json`, `vite.config.ts`, `index.html`, `src/main.tsx`, `src/App.tsx`, `src/types.ts`, `src/api.ts`, `src/store.tsx`, `src/utils.ts`, `src/components/{Sidebar,TopBar,KvPanel,PhaseTimeline,ZoneLayer,MarkerLayer,SymbolsTable,DynamicTable}.tsx`, `src/pages/{Dashboard,Chart,Operations,History,Stats,Config,Console}.tsx`
- Test: `frontend/src/__tests__/render-contract.test.tsx`

**Interfaces:**
- Consumes: contrato v1 del snapshot (T5, T9).
- You produce: components with these exact props:
  - `KvPanel({ entries: Record<string, KvEntry> })`
  - `PhaseTimeline({ phases: Phase[] })`
  - `ZoneLayer({ zones: Zone[] })`, `MarkerLayer({ markers: Marker[] })`
  - `SymbolsTable({ instruments: Instrument[], quotes: Record<string, Quote> })`
  - `DynamicTable<T>({ rows, columns, emptyLabel })`

- [ ] **Step 1: Escribir el test que falla**

```tsx
it('renders PhaseTimeline with 0, 3 and 12 phases', () => {
  for (const n of [0, 3, 12]) {
    const { container } = render(<PhaseTimeline phases={mkPhases(n)} />);
    expect(container.querySelectorAll('[data-phase]').length).toBe(n);
  }
});

it('renders KvPanel without knowing entry names', () => {
  render(<KvPanel entries={{ any_key: { label: 'X', value: 1, format: 'number', tone: 'neutral' } }} />);
  expect(screen.getByText('X')).toBeInTheDocument();
});

it('skips unsupported zone kind without crashing', () => {
  const { container } = render(<ZoneLayer zones={[{ ...zone, kind: 'hexagon' as never }]} />);
  expect(container.querySelectorAll('[data-zone]').length).toBe(0);
});

it('renders SymbolsTable from instruments array', () => {
  render(<SymbolsTable instruments={[mkInstrument('AAA')]} quotes={{ AAA: mkQuote(100) }} />);
  expect(screen.getByText('AAA')).toBeInTheDocument();
});
```

- [ ] **Step 2: Verlo fallar**

Run: `npm run test -- --run`
Expected: FAIL — modules not found

- [ ] **Step 3: Implement `types.ts` as an exact mirror of `schemas.py` and the generic components**

`types.ts` declares the `Literal` of the Global Constraints block. No component is given an asset name like prop.

- [ ] **Step 4: Verlo pasar**

Run: `npm run test -- --run`
Expected: 4 PASS

- [ ] **Step 5: Verificar el build**

Run: `npm run build`
Expected: `tsc --noEmit` without errors and bundle generated in `frontend/dist/`

- [ ] **Step 6: Commit**

```bash
git add frontend/
git commit -m "feat: add frontend shell with dynamic snapshot rendering"
```

---

## Phase 1 Verification

```bash
python -m pytest -q                    # todo verde
cd frontend ; npm run build ; cd ..    # build limpio
python run.py                          # dashboard en http://127.0.0.1:8765
python -m pytest -q tests/test_no_hardcoded_instruments.py   # 0 ofensores
```

Manual, in the browser: all 7 views load; the Strategy Status panel appears empty with `NullStrategy`; the graph does not draw zones; Adding a symbol in Settings makes it appear in the quotes table without touching code.

---

## Handoff

After `Task 12`, the repository is the complete skeleton of Phase 1. Next is Phase 0 (ADR) if it is not done, and then Phase 2 (data and costs). Phase 3 does not start until P2 is green: building the strategy on unreconciled costs produces a backtest that lies.

Recommended execution method: **subagent-driven**. The 12 tasks share contracts (`schemas.py` → `snapshot.py` → `types.ts`), so an interface failure propagates to three layers and the cost of a silent failure in risk or execution is real capital. A fresh reviewer per task is cheaper than debugging that propagation later.
