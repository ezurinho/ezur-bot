# Base architecture (strategy agnostic)

**Template:** local algorithmic trading terminal, reusable for any strategy.
**Status:** skeleton implemented and operational. The current strategy does not exist yet: its only entry point remains the final block `# Aquí va la estrategia`. The motor starts with `null` (no signal). The `reference`, `donchian`, `fade` and `trend` plugins are examples to exercise the pipeline: none are validated or required by the skeleton, and they can be deleted without touching the engine.

**Central invariant:** Everything described here works the same with any strategy, any set of instruments and any temporality, because neither the engine, nor the snapshot, nor React know asset names, specific phases or entry rules.

---

## 1. Alcance

| Within scope | Out of reach |
|---|---|
| Deterministic engine, risk, paper execution, persistence, backtesting, API, dashboard | Input/output rules, indicators, filters, signal management |
| Data contracts (config, snapshot, strategy) | Expected profitability, parameter calibration |
| Operational security and mode promotion rules | Real broker/feed adapters |

The template does **not** validate that a strategy makes money. Verify that the system that executes it is deterministic, auditable and that no infrastructure component depends on the specific strategy.

---

## 2. Design principles (invariants)

1. **Engine separate from interface.** The engine does not import React; Closing the browser does not stop the operation.
2. **Backend as the only source of truth.** The UI does not calculate signals, real P&L, risk or phases. It only presents and adds candles for the chart temporalities.
3. **Strategy as a pure plugin.** `BaseStrategy.evaluate(market_data)` is a deterministic function of closed candles plus declared parameters. No hidden state, no I/O, no network, no base access.
4. **Generic snapshot contract.** React renders by `kind` and by format hints sent by the backend; never by symbol name, strategy name or fixed phase.
5. **No specific logic in the infrastructure.** The engine does not know strategy concepts (ranges, levels, patterns, confirmations): it only knows signals, phases, zones, markers, orders and risk.
6. **Instruments as data.** Every symbol, tick, point value, currency and session template lives in configuration; the code iterates over the configured list.
7. **Total determinism.** Same dataset + same configuration + same strategy version ⇒ same results in live, paper and backtest.
8. **Narrow and replaceable interfaces.** `Store`, `MarketFeed`, `ExecutionEngine` and `BaseStrategy` can be replaced without touching the rest.
9. **LIVE locked by default.** Requires configuration, explicit confirmation, and adapter implemented; If any of the three are missing, the engine refuses to start in LIVE.
10. **Explicit downgrade.** An unknown snapshot `kind` is ignored and logged; never breaks the view.

---

## 3. Componentes

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                              NAVEGADOR (local)                               │
│  React 18 + TypeScript + Lightweight Charts                                  │
│  Inicio · Gráfico · Operaciones · Historial · Estadísticas · Config · Consola │
│  Render declarativo: KvPanel · PhaseTimeline · ZoneLayer · MarkerLayer       │
└───────────────▲───────────────────────────────┬──────────────────────────────┘
                │ WebSocket /api/ws             │ REST /api/*
                │ snapshots + eventos           │ comandos y consultas
┌───────────────┴───────────────────────────────▼──────────────────────────────┐
│                           FastAPI (server/main.py)                           │
│  API + estáticos de frontend/dist + lifespan del motor                       │
└───────────────┬──────────────────────────────────────────────────────────────┘
                │
┌───────────────▼──────────────────────────────────────────────────────────────┐
│                        TradingEngine (server/engine.py)                      │
│  estado · snapshot · control (start/pause/stop) · emergencia · config        │
│                                                                              │
│  ┌─────────────┐  ┌───────────────┐  ┌─────────────┐  ┌───────────────────┐  │
│  │ MarketFeed  │─►│ BaseStrategy  │─►│ RiskManager │─►│ ExecutionEngine   │  │
│  │ replay/CSV  │  │ evaluate()    │  │ sizing/lím. │  │ fills/SL/TP       │  │
│  │ N símbolos  │  │ plugin puro   │  │             │  │                   │  │
│  └─────────────┘  └───────────────┘  └─────────────┘  └─────────┬─────────┘  │
│         │                    │                                   │           │
│  ┌──────▼────────────────────▼───────────────────────────────────▼────────┐  │
│  │ EventHub (colas por cliente) · SnapshotBuilder (contrato v1)           │  │
│  └────────────────────────────────────────────────────────────────────────┘  │
│  ┌────────────────────────────────────────────────────────────────────────┐  │
│  │ Store SQLite (WAL): trades · events · equity · kv · backtests          │  │
│  └────────────────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Module structure

```text
run.py                         arranque de API + motor + dashboard
server/
  main.py                      FastAPI, lifespan, estáticos
  api.py                       endpoints REST y WebSocket
  engine.py                    TradingEngine: orquestación, estado, control
                               (publica snapshots con tope de 10/s)
  snapshot.py                  SnapshotBuilder: contrato v1 agnóstico
  config.py                    Settings + validación Pydantic + persistencia atómica
  models.py                    Bar, Tick, Signal, Position, Order, TradeRecord
  risk.py                      RiskManager y RiskDecision
  execution.py                 ExecutionEngine: fills, brackets, SL/TP
  db.py                        Store SQLite
  migrations.py                migraciones y esquema versionado
  stats.py                     compute_stats y métricas
  backtest.py                  motor de backtesting, datasets y presets
  confirmatory.py              hashes, preflight y sello del holdout
  experiments.py               identidad de experimentos y ledger JSONL
  schemas.py                   contratos Pydantic del snapshot y del backtest
  diagnostics.py               diagnóstico de solo lectura de SQLite
  reset.py                     reinicio operativo con archivo de backups
  timeutil.py                  utilidades de zona horaria y sesión
  funnel.py                    embudo de evaluación: etapas y supervivencia
  gates.py                     puertas de validación como datos + veredicto
  simulation.py                simulación multi-sesión determinista
  strategy/                    ← ÚNICO punto donde vive la lógica de estrategia
    base.py                    BaseStrategy, MarketData, StrategyOutput, Signal,
                               Phase, Zone, Marker, Metric
    registry.py                resolve_strategy(id) + validación de params
    null_strategy.py           NullStrategy: no emite señal (placeholder del esqueleto)
    reference.py               referencia sin validar (cruce SMA + ATR)
    donchian.py                ruptura de canal (ejemplo, sin validar)
    fade.py                    reversión a la media (ejemplo, sin validar)
    trend.py                   seguimiento de tendencia (ejemplo, sin validar)
  market/
    feed.py                    MarketFeed, SimulatedFeed, CSVFeed, LiveFeed
    csv_data.py                carga, alineación y validación multi-serie
    sessions.py                calendario, feriados y cierres anticipados
    instruments.py             especificaciones, vencimientos y rolls
    synthetic.py               generador sintético determinista
    providers/                 descarga de datos históricos (adaptadores)
frontend/src/
  App.tsx                      rutas/páginas
  types.ts                     tipos del contrato de snapshot (espejo de schemas.py)
  api.ts                       cliente REST + WebSocket
  store.tsx                    estado y suscripción
  components/
    Sidebar.tsx  TopBar.tsx
    KvPanel.tsx                panel clave-valor genérico (Estado de Estrategia)
    PhaseTimeline.tsx          fases dinámicas enviadas por el backend
    ZoneLayer.tsx              zonas del gráfico (bandas, líneas, cajas)
    MarkerLayer.tsx            marcadores del gráfico
    SymbolsTable.tsx           tabla de instrumentos configurados
    DynamicTable.tsx           tablas de operaciones/órdenes
  pages/                       siete pantallas
frontend/dist/                 build servido por FastAPI
research/                      diseños de validación
tests/                         pytest
docs/                          arquitectura, protocolo, proveedores, validación
profiles/                      perfiles aislados (backtest, dryrun)
reports/backtest/              ejecuciones y auditorías
data/                          configuración y SQLite locales
backups/                       copias operativas
```

**Regla de dependencias:** `strategy/*` no importa `db`, `engine`, `api` ni `execution`.
It only consumes `models` and pure utilities (`timeutil`). The motor imports `strategy`, never the other way around.

---

## 5. Flujo de un ciclo

1. `MarketFeed.next_tick()` delivers a `Tick` with candles aligned by timestamp of **all** enabled instruments (`{symbol: Bar}`), with no fixed names.
2. `engine._process` detects session change based on the primary instrument template, resets the daily status and logs an event.
3. `ExecutionEngine.on_bar(bars)` fills the pending order according to the configured fill pattern and checks SL/TP of the open position.
4. If the motor is `running`, `strategy.evaluate(market_data)` recalculates the state with **candles closed** and returns `StrategyOutput` (state, phases, signal, rejection, metrics, zones, markers).
5. `RiskManager.evaluate(output, portfolio)` authorizes or rejects the signal, with explicit reason, and sizes the position.
6. The order is set and executed on the next candle; When closing, the trade persists.
7. `SnapshotBuilder` composes snapshot v1, saves the state to `kv`, emits the event and broadcasts it over WebSocket.

The deterministic reconstruction of the strategy (step 4) is what allows the backtest to use exactly the same rules as the live mode: there is no hidden state to replicate.

---

## 6. Strategy contract (summary)

Full detail, guardrails and integration checklist in section 16.

```python
class BaseStrategy(Protocol):
    id: str
    name: str
    version: str
    params_model: type[BaseModel]        # esquema Pydantic de los parámetros

    def warmup_requirements(self) -> Warmup: ...
    def evaluate(self, md: MarketData) -> StrategyOutput: ...
```

- `MarketData`: session, clock, primary instrument, `bars: dict[symbol, Sequence[Bar]]` (closed candles only), validated `params` and optional `context`.
- `StrategyOutput`: `state` (string libre), `phases[]`, `signal | None`, `rejection | None`, `metrics{}`, `zones[]`, `markers[]`, `notes[]`.
- The engine **does not interpret** the semantic content: it only consumes `signal` (for risk/execution) and forwards the rest to the snapshot.

---

## 7. Contrato del snapshot (v1)

The WebSocket sends `{type: "snapshot", data: {...}}` on each candle and `{type: "event", data: {...}}` when registering an event.

### 7.1 Reglas

| Regla | Consecuencia |
|---|---|
| Every instrument map uses `symbol` as a key | Adding or removing assets is a configuration change, not a code change |
| `quotes` is generated by iterating `settings.instruments` | The UI doesn't know any tickers |
| `strategy.phases` is a variable length list | 0, 3 or 12 phases: the UI paints them the same |
| `strategy.metrics` is a key-value map with format hints | The "Strategy Status" panel has no fixed fields |
| Zones and markers arrive with `kind` and `style` | The visual layer does not interpret strategy semantics |
| `v` field in the root | Supported additive changes; unknown field is ignored |
| Explicit `null` when not applicable | `signal`, `rejection`, `position` can be `null` |

### 7.2 Estructura

```json
{
  "type": "snapshot",
  "v": 1,
  "ts": "2026-01-15T14:31:00Z",
  "data": {
    "status": "running",
    "mode": "paper",
    "session": {
      "id": "2026-01-15:PRIMARY",
      "label": "RTH",
      "is_open": true,
      "open_ts": "2026-01-15T14:30:00Z",
      "close_ts": "2026-01-15T21:00:00Z",
      "phase": "open"
    },
    "data": {
      "provider": "csv",
      "quality": "ok",
      "last_bar_ts": "2026-01-15T14:30:00Z",
      "staleness_ms": 1200,
      "bars_available": 412
    },
    "instruments": [
      {
        "symbol": "PRIMARY",
        "role": "primary",
        "enabled": true,
        "tick_size": 0.25,
        "tick_value": 0.5,
        "point_value": 2.0,
        "currency": "USD",
        "decimals": 2
      },
      {
        "symbol": "CTX_A",
        "role": "context",
        "enabled": true,
        "tick_size": 0.25,
        "tick_value": 5.0,
        "point_value": 50.0,
        "currency": "USD",
        "decimals": 2
      }
    ],
    "quotes": {
      "PRIMARY": {
        "last": 100.25, "bid": 100.25, "ask": 100.5,
        "change": 0.5, "change_pct": 0.5, "ts": "2026-01-15T14:30:59Z"
      },
      "CTX_A": {
        "last": 4210.75, "bid": 4210.5, "ask": 4211.0,
        "change": -3.25, "change_pct": -0.077, "ts": "2026-01-15T14:30:59Z"
      }
    },
    "chart": {
      "primary": "PRIMARY",
      "timeframe": "1m",
      "timeframes": ["1m", "5m", "15m", "30m"],
      "candles": [
        { "t": "2026-01-15T14:30:00Z", "o": 99.75, "h": 100.5, "l": 99.5, "c": 100.25, "v": 1832 }
      ],
      "series": [
        {
          "symbol": "CTX_A",
          "label": "CTX_A",
          "mode": "normalized",
          "axis": "overlay",
          "visible": true,
          "values": [{ "t": "2026-01-15T14:30:00Z", "v": 0.12 }]
        }
      ],
      "zones": [
        {
          "id": "zone-1",
          "kind": "band",
          "label": "Zona",
          "from_ts": "2026-01-15T14:30:00Z",
          "to_ts": null,
          "price_low": 99.5,
          "price_high": 101.0,
          "style": { "color": "#4c8dff", "opacity": 0.14, "line": "none" },
          "active": true,
          "source": "strategy",
          "meta": {}
        }
      ],
      "markers": [
        {
          "id": "mk-1",
          "ts": "2026-01-15T15:04:00Z",
          "price": 100.75,
          "kind": "entry",
          "side": "long",
          "label": "Entrada",
          "source": "strategy",
          "meta": {}
        }
      ]
    },
    "strategy": {
      "id": "template-default",
      "name": "Estrategia pendiente",
      "version": "0.0.0",
      "state": "warmup",
      "state_label": "Calentando",
      "phases": [
        { "key": "session_ready", "label": "Sesión lista", "status": "done", "ts": "2026-01-15T14:30:00Z", "detail": null },
        { "key": "setup", "label": "Setup", "status": "active", "ts": "2026-01-15T14:47:00Z", "detail": "3 de 5 condiciones" },
        { "key": "trigger", "label": "Disparo", "status": "pending", "ts": null, "detail": null }
      ],
      "metrics": {
        "atr_14":  { "label": "ATR(14)", "value": 12.5, "format": "price", "unit": "pts", "tone": "neutral" },
        "bias":    { "label": "Sesgo",   "value": "neutral", "format": "text", "tone": "warn" },
        "score":   { "label": "Score",   "value": 0.42, "format": "ratio", "tone": "neutral" }
      },
      "signal": {
        "key": "2026-01-15:long:15:04",
        "side": "long",
        "strength": 0.7,
        "reason": "texto libre del plugin",
        "ts": "2026-01-15T15:03:00Z",
        "valid_until": null,
        "stop_price": 99.75,
        "target_price": 102.25
      },
      "rejection": null
    },
    "position": {
      "symbol": "PRIMARY", "side": "long", "units": 2, "entry_price": 100.5,
      "stop_price": 99.75, "target_price": 102.25, "opened_ts": "2026-01-15T15:04:00Z",
      "unrealized": 41.0, "r_open": 0.55
    },
    "orders": [],
    "risk": {
      "equity": 25000.0,
      "open_risk": 150.0,
      "daily_pnl": 0.0,
      "daily_trades": 0,
      "blocked": false,
      "block_reason": null,
      "limits": {
        "risk_per_trade_pct": 1.0,
        "max_daily_loss_pct": 3.0,
        "max_trades_per_day": 3
      }
    },
    "stats": {},
    "day_stats": {},
    "settings": {},
    "ui": {
      "panels": ["strategy_state", "quotes", "position"],
      "theme": "dark"
    }
  }
}
```

### 7.3 Tipos del contrato

**`strategy.phases[]`**

| Campo | Tipo | Notas |
|---|---|---|
| `key` | string | Stable identifier for the plugin and for tests |
| `label` | string | Displayed text; translatable, without logic on the client |
| `status` | `pending \| active \| done \| failed \| skipped` | `PhaseTimeline` only knows these five |
| `ts` | ISO-8601 \| null | State change timestamp |
| `detail` | string \| null | Texto libre (contadores, motivo) |

**`strategy.metrics` (`KvEntry`)**

| Campo | Tipo | Notas |
|---|---|---|
| `label` | string | Etiqueta mostrada |
| `value` | number \| string \| boolean \| null | Valor |
| `format` | `number \| price \| pct \| ratio \| text \| duration \| boolean` | Hint de renderizado |
| `unit` | string \| null | Sufijo |
| `tone` | `neutral \| good \| bad \| warn` | Semantic color |
| `group` | string \| null | Optional grouping within panel |

**`chart.zones[]`**

| Campo | Tipo | Notas |
|---|---|---|
| `id` | string | Unique within the snapshot |
| `kind` | `band \| line \| box \| region` | Forma de dibujo |
| `label` | string \| null | Etiqueta opcional |
| `from_ts` / `to_ts` | ISO-8601 \| null | `to_ts: null` = extend to right edge |
| `price_low` / `price_high` | number | Para `line`, ambos iguales |
| `style` | `{color, opacity, line}` | Palette is decided by the backend |
| `active` | boolean | Permite atenuar zonas consumidas |
| `source` | `strategy \| engine \| user` | Trazabilidad |
| `meta` | object | Libre; la UI lo ignora |

**`chart.markers[]`**: `{id, ts, price, kind: entry|exit|phase|note|warning, side: long|short|none, label, source, meta}`.

**`chart.series[]`**: `{symbol, label, mode: raw|normalized|percent, axis: overlay|secondary, visible, values: [{t, v}]}`.

`symbols` in `series` is always a key of `instruments`; the axis and normalization are decided by the backend.

---

## 8. Dynamic rendering rules in React

| Vista / componente | Consume | Prohibido |
|---|---|---|
| `TopBar` | `status`, `mode`, `session`, `data.quality` | Know specific symbols |
| `SymbolsTable`, `quotes` | `instruments[]` + `quotes{}` | Listas fijas de tickers |
| `KvPanel` (Strategy Status) | `strategy.metrics` + `strategy.phases` + `strategy.state_label` | Hardcoded fields |
| `PhaseTimeline` | `strategy.phases[]` | Assume number of phases |
| Graphic | `chart.candles`, `chart.series`, `chart.zones`, `chart.markers` | Draw zones with their own semantics |
| Operaciones | `position`, `orders`, `risk` | Mapear `side` a nombres de producto |
| History | `GET /api/trades` (+filters) | Format amounts with fixed currency |
| Statistics | `GET /api/stats` | Invent missing metrics |
| Config | `GET /api/config` → grupos + `strategy.params_schema` | Formularios de estrategia hardcodeados |

Reglas adicionales:

- Numerical format: `decimals` and `currency` per instrument, never global `toFixed(2)`.
- Un `kind` desconocido en zonas/marcadores se omite y se anota en `console.debug`.
- The visible texts (`label`, `state_label`, `detail`) are sent by the backend.
- The client can forward `settings` to the server only through validated `PUT /api/config`.

---

## 9. Persistencia

SQLite in WAL mode, with isolated `Store` interface (migrable to PostgreSQL without touching callers).

| Tabla | Contenido |
|---|---|
| `trades` | Closed operations: symbol, address, units, prices, SL, TP, net P&L, R, fees, reasons and mode. |
| `events` | Log with level, category, message and metadata (max. retention 5,000 rows). |
| `equity` | Puntos de equidad tras cada cierre. |
| `kv` | Engine status, open position and session status for recovery. |
| `backtests` | Complete result, metrics and diagnostics. |
| `backtest_runs` / `backtest_results` | Index and normalized results, with cursor pagination. |
| `backtest_ledger_outbox` | Publication queue to the experiments ledger. |
| `schema_migrations` | Control de versiones del esquema. |

Recovery rules:

- The position and its SL/TP bracket are restored from `kv`.
- Equity is reconstructed from real operations; An invented balance is never kept.
- Daily counters are preserved if the session matches.
- The replay is restarted without evaluating candles prior to entering the restored position.

---

## 10. Risk and operational security

`RiskManager` applies, in this order: emergency → pending order → open position → day operations → maximum stop distance → hourly window → exclusion window → daily loss → daily profit → consecutive losses → cooldown. Then size.

Generic sizing (per instrument, via its specification):

```text
riesgo_por_unidad = |entry - stop| / tick_size * tick_value
presupuesto       = equity * risk_per_trade_pct / 100
qty               = floor(presupuesto / riesgo_por_unidad)
qty               = min(qty, max_units_per_trade)
```

If `qty < 1`, the signal is rejected with an explicit reason and the rejection is visible in the snapshot (`strategy.rejection` or `risk.block_reason`).

Invariantes de seguridad:

- A signal is identified by its stable `key` and is executed only once.
- Second entry with an open position or pending order is not allowed.
- Daily limits are evaluated before each entry and displayed as status.
- The emergency stop blocks inputs, cancels orders, allows closing and is persistent until explicit deactivation.
- LIVE requires implemented adapter + `live_enabled` + confirmation; If something is missing, it won't start.
- Feed errors are logged and the connection is retried; They never hide.

---

## 11. Configuration

`Settings` is made up of independent groups, all validated with Pydantic before being applied:

| Group | Content | Does it depend on the strategy? |
|---|---|---|
| `InstrumentsConfig` | Symbols, role (`primary`/`context`), `tick_size`, `tick_value`, `point_value`, currency, decimals, session template, expirations and rolls | No |
| `StrategyConfig` | `id`, `enabled`, `version`, `params` (validated against `params_model` of the plugin) | **Yes**, only within `params` |
| `RiskConfig` | Initial capital, risk per operation, daily limits, time window, cooldown, maximum units, maximum stop | No |
| `ExecutionConfig` | Commission per unit and side, slippage and cap, fill model, partial fills | No |
| `FeedConfig` | Proveedor, ruta CSV, velocidad de replay, bucle, fecha inicial, latencia simulada | No |
| `LiveConfig` | Broker, environment, account, feed, `live_enabled`, confirmation | No |
| `UIConfig` | Paneles visibles y orden, tema, locale | No |

Rules: defaults in code (`Settings()`), live configuration in `data/config.json`, atomic write, backup `.json.broken` if corrupt and boot with defaults. Routes overwritable by environment (`*_PROFILE_DIR`, `*_CONFIG_PATH`, `*_DB_PATH`).

---

## 12. Backtesting and validation

- `prepare_dataset` validates a multi-series dataset; `run_backtest` runs the setup; `run_variants` runs variants on the same dataset.
- The engine shares exactly the same risk and execution classes as the paper mode: commissions, bounded slippage, fill model, diagnosis of ambiguous bars.
- The dataset requires: aligned timestamps between series, complete session according to calendar, business days, sufficient warm-up bars for the strategy, declared contracts and expirations, consistency of rolls and absence of unjustified gaps.
- Each execution saves dataset identity (hash), series identity, session range, contracts, roll plan and feed/execution configuration.
- The validation protocol is **configurable**, not specific: development windows, rolling windows and holdout sealed with `HoldoutAlreadySealed`. The gates (integrity, determinism, minimum sample, Profit Factor, R expectation, drawdown, block consistency, cost sensitivity, concentration, bootstrap) live in a versioned threshold file.
- A `pass` does not authorize LIVE. The sequence is BACKTEST → DRY-RUN → LIVE, and each jump is an explicit operator decision.
- Insufficient sample ⇒ `INCONCLUSO`, never approval.

---

## 13. API

| Grupo | Endpoints |
|---|---|
| Salud y estado | `GET /api/health`, `GET /api/status` |
| Settings | `GET /api/config`, `PUT /api/config`, `POST /api/config/reset`, `GET /api/strategy/schema` |
| Motor | `POST /api/bot/{action}` (`start`/`pause`/`stop`) |
| Position and orders | `POST /api/position/close`, `POST /api/orders/cancel`, `GET /api/orders` |
| Emergencia | `POST /api/emergency`, `DELETE /api/emergency` |
| Historial | `GET /api/trades`, `GET /api/trades/export.csv`, `GET /api/events` |
| Statistics | `GET /api/stats`, `GET /api/stats/reset/preview`, `POST /api/stats/reset` |
| Graphic | `GET /api/chart/history?tf=&symbol=` |
| Backtesting | `/api/backtest/*` (execution, variants, presets, history, detail, comparison, ledger) |
| Datos | `GET /api/datasets`, `POST /api/data/validate` |
| Tiempo real | `WS /api/ws` |

`GET /api/strategy/schema` is what allows the **Settings → Strategy** tab to build the form from `params_model` without hardcoded fields.

---

## 14. Vistas

| Vista | Contenido |
|---|---|
| **Home** | Trading Status, Equity, P&L, Open Risk, Mini-Chart, Position, Last Trades, Equity Curve, Strategy Status Dashboard. |
| **Graph** | 1/5/15/30 min candles, zoom and pan, volume, optional indicators, normalized comparison series, zones and backend markers. |
| **Operations** | Position, orders, brackets, current risk, session limits, close/cancel/pause/emergency controls. Tabs `positions`, `orders`, `closed`. |
| **History** | Persistent record with filters (`today`, `week`, `month`, `30d`, `all`), detail and CSV export, 25 row pagination. |
| **Statistics** | `resumen`, `rendimiento`, `direccion`, `hora`, `mes` + backtest comparison. |
| **Settings** | `instrumentos`, `estrategia` (form generated from plugin schema), `riesgo`, `horarios`, `avanzado`. |
| **Console** | Real-time events with level, category and connection status. |

---

## 15. Minimal skeletal evidence

With no strategy yet, the suite must go through and cover:

| Area | What is valid |
|---|---|
| Snapshot contract | `SnapshotBuilder` produces valid JSON against the Pydantic v1 schema with `NullStrategy`. |
| Strategy interface | `NullStrategy` complies with the Protocol; Invalid parameters are rejected. |
| Risk | Order of checks, sizing, windows, cooldown, persistent emergency. |
| Execution | Fills, brackets, limited slippage, ambiguous bars, commissions. |
| Store | Scheme, migrations, WAL, position recovery and equity. |
| Backtest | Determinism with `NullStrategy` (golden test) and fixture dataset. |
| API | Contrato REST/OpenAPI y handshake del WebSocket. |
| Frontend | `tsc --noEmit`, Vite build and snapshot types aligned with `schemas.py`. |

---

## 16. Extensiones previstas

1. Actual data adapter (`MarketFeed`) for the chosen supplier.
2. Execution adapter with broker position reconciliation.
3. Migration from `Store` to PostgreSQL maintaining the interface.
4. Automatic walk-forward with configurable windows.
5. External alerts and metrics export.
6. Second parallel strategy plugin (A/B comparison with the same engine).

---

# Here goes the strategy

<!--
RESERVED BLOCK. It is the only place in the repository where logic is described.
strategy. None of the above depends on this content.
-->

## Contract that any strategy must comply with

### Firma

```python
# server/strategy/base.py  (contratos; la implementación vive en el plugin)

class Warmup(BaseModel):
    bars: dict[str, int]          # velas mínimas por símbolo antes de evaluar
    session_ready: bool           # requiere sesión iniciada

class MarketData(BaseModel):
    session: SessionInfo          # id, label, is_open, open_ts, close_ts, phase
    clock: datetime               # instante de la vela cerrada evaluada
    primary: str                  # símbolo primario (de InstrumentsConfig)
    bars: dict[str, list[Bar]]    # SOLO velas cerradas, ordenadas, por símbolo
    params: BaseModel             # params validados del plugin
    context: dict[str, Any]       # datos auxiliares inyectados por el motor (opcional)

class Signal(BaseModel):
    key: str                      # identidad estable: session + side + instante disparador
    side: Literal["long", "short"]
    strength: float | None        # 0..1, informativo
    reason: str
    ts: datetime
    valid_until: datetime | None
    stop_price: float             # OBLIGATORIO: sin stop no hay señal
    target_price: float | None

class Phase(BaseModel):
    key: str
    label: str
    status: Literal["pending", "active", "done", "failed", "skipped"]
    ts: datetime | None = None
    detail: str | None = None

class Zone(BaseModel):
    id: str
    kind: Literal["band", "line", "box", "region"]
    label: str | None
    from_ts: datetime
    to_ts: datetime | None
    price_low: float
    price_high: float
    style: dict[str, Any] = {}
    active: bool = True

class Marker(BaseModel):
    id: str
    ts: datetime
    price: float
    kind: Literal["entry", "exit", "phase", "note", "warning"]
    side: Literal["long", "short", "none"] = "none"
    label: str | None = None

class Metric(BaseModel):
    label: str
    value: float | str | bool | None
    format: Literal["number", "price", "pct", "ratio", "text", "duration", "boolean"] = "number"
    unit: str | None = None
    tone: Literal["neutral", "good", "bad", "warn"] = "neutral"
    group: str | None = None

class StrategyOutput(BaseModel):
    state: str                                  # libre; el motor no lo interpreta
    state_label: str
    phases: list[Phase] = []
    signal: Signal | None = None
    rejection: dict[str, str] | None = None     # {"code": ..., "message": ...}
    metrics: dict[str, Metric] = {}
    zones: list[Zone] = []
    markers: list[Marker] = []
    notes: list[str] = []

class BaseStrategy(Protocol):
    id: str
    name: str
    version: str
    params_model: type[BaseModel]

    def warmup_requirements(self) -> Warmup: ...
    def evaluate(self, md: MarketData) -> StrategyOutput: ...
```

### Engine consumption map

| Campo de `StrategyOutput` | Destino |
|---|---|
| `signal.key` | Identity to deduplicate (one execution per token) |
| `signal.side` / `stop_price` / `target_price` | `RiskManager` → sizing → `ExecutionEngine` (bracket) |
| `signal.reason`, `strength`, `valid_until` | Trazabilidad en `trades`/`events` y snapshot |
| `state`, `state_label`, `phases` | Strategy Status Dashboard |
| `metrics` | Key-value panel |
| `zones`, `markers` | Visual graph layer |
| `rejection` | It is shown as a reason for non-entry; does not block the engine |
| `notes` | Eventos de nivel `info` (no se persisten en `trades`) |

### Guardrails (violating them invalidates the integration)

1. **Only closed candles.** Never the candle in formation or `bars[-1]` if it is not closed.
2. **No lookahead.** Prohibited from indexing future bars or using `md.clock` to read subsequent data.
3. **No hidden state.** The result should depend only on `md`. Caches allowed only if they are pure and resettable per session.
4. **No I/O.** Prohibited from accessing database, network, disk, system clock or unseeded randomness.
5. **No orders.** The strategy does not submit, modify or close orders: it only returns `Signal`.
6. **No own risk.** The strategy proposes `stop_price`; size and limits are imposed by `RiskManager`.
7. **Determinism.** Same `MarketData` ⇒ same `StrategyOutput`, byte by byte in the numeric fields.
8. **No asset names in the plugin.** Symbols are read from `md.primary` and `md.bars.keys()`.

### Integration checklist (when the strategy exists)

- [ ] `server/strategy/<id>.py` implementa `BaseStrategy` con `params_model` propio.
- [ ] Registered at `registry.py` and selected by `StrategyConfig.id`.
- [ ] `warmup_requirements()` consistent with the backtest (same minimum number of candles).
- [ ] Phases declared as a fixed and documented list (order and stable `key`).
- [ ] Zonas y marcadores con `id` determinista y `label` descriptivo.
- [ ] Stable and unique `signal.key` per session/direction/trigger.
- [ ] `stop_price` always present and compatible with `max_stop_ticks`.
- [ ] Test unitario de `evaluate()` con fixture de velas congelado.
- [ ] Golden backtest with reproducible hash.
- [ ] No new fields in `schemas.py` outside of block `strategy`/`chart`.
- [ ] Rules, parameters and limitations documented in `docs/ESTRATEGIA.md`.
