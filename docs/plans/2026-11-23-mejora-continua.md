# Research and continuous improvement plan — 11/23/2026

Objetivo de la noche: convertir ezur de «terminal que funciona» en «terminal que
"it can be audited and operated without reading the code." We work in phases, each one
with measurable acceptance criteria and verification executed before saying that
It's done. Nothing is marked done without command output to support it.

## Reglas de la noche

1. One commit per closed phase; the tree is clean between phases.
2. Every new function comes with a test. If it cannot be measured, it is said, it is not estimated.
3. Snapshot v1 contract is not broken: new fields are additive.
4. Cero referencias a instrumentos concretos en `server/` (salvo `server/market/`).
5. The UI does not invent: if the data is missing, the gap is shown.

## Phase 0 — Research (2 h)

Preguntas:

| # | Pregunta | Fuente |
|---|---|---|
| R1 | What do open source trading terminals do better than ezur in interaction? | Freqtrade UI, Hummingbot, Jesse, OctoBot, Superalgos, Ghostfolio |
| R2 | What “lab” patterns (test strategy without touching the live bot) exist and which are false? | Nautilus, vectorbt, QuantConnect LEAN, backtesting.py |
| R3 | How do you present results so that a non-expert understands if something is useful? | Reports from Freqtrade, QuantStats, OpenBB |
| R4 | Which strategy telemetry is useful and which is noise? | Documentation of the previous ones |

Deliverable: `docs/INVESTIGACION_UI_2026-11-23.md` with real data from GitHub
(stars, last push, license), adopt/avoid table and target in the repo.

## Fase 1 — Trazabilidad de ejecuciones (backend)

Problem: `run_id` was the dataset hash prefix. Two runs of the same
CSV with different strategy shared identifier: you cannot cite "the
run X» in a conversation.

- `run_id` unique per execution (short uuid), `dataset_id` remains the hash.
- `config_hash` (SHA-256 of the canonical JSON of effective settings).
- `run_group` for comparisons: N strategies on the same dataset.
- El ledger guarda `run_id`, `config_hash` y `dataset_id`; `--verify` sigue ok.
- Acceptance: two runs of the same CSV give equal `dataset_id` and `run_id`
  distinto; el test lo fija.

## Fase 2 — Laboratorio de estrategias (backend + UI)

Problem: to compare strategies you had to use the CLI. An operator must
be able to run a backtest from the terminal, see the verdict of doors and
Compare three strategies without leaving the browser.

Backend:

- `GET /api/backtest/strategies` — installed plugins with version and parameters.
- `POST /api/backtest/compare` — mismas velas, N estrategias, un `run_group`,
  verdict by strategy, explicit ranking (does not choose winner: orders by
  hope and tells which doors each one fails).
- Acceptance: compare 3 strategies returns 3 rows with the same
  `dataset_id`, `run_id` distintos y veredicto por fila.

Frontend (new “Lab” view, advanced mode only):

- Dataset selector (`/api/datasets`), strategy and fill model.
- Run button with real state (not infinite spinner), result cards,
  list of doors with ✓/✗ and motif, and comparison table.
- Run history (`/api/backtest/runs`) with verdict.
- Acceptance: running from the UI returns identical metrics to the CLI for the
  same dataset and strategy (comparison in the parity test).

## Phase 3 — Reading results for humans (UI)

- R histogram with the actual `stats.r_distribution` buckets (without
  invent ranges on the client) in Statistics.
- Equity curve with fill and maximum mark, to see the drawdown.
- Data quality traffic light on the graph when `staleness_ms` high.
- Acceptance: the histogram uses exactly the keys from the backend; test of
  contrato con un payload fijo.

## Phase 4 — Interaction (UI)

- Shortcut help with `?` (real keys, read from a single table).
- Paleta de comandos: acciones nuevas (laboratorio, probar alerta, reset).
- Test alert notice from Settings (`POST /api/alerts/test`).

## Fase 5 — Cierre

- `pytest`, `tsc`, `vitest`, `npm run build`, `experiments --verify`.
- Docs: `docs/API.md`, `docs/UI.md`, `docs/DECISIONES.md` (ADR nuevos),
  `README.md` and this plan with what was done and what was left out.
- Capturas nuevas en `docs/img/`.

## Execution status

| Fase | Estado | Evidencia |
|---|---|---|
| 0 · Research | done | `docs/INVESTIGACION_UI_2026-11-23.md`, 15 repos with ★ and last push |
| 1 · Traceability | done | single `run_id`, `config_hash`, `run_group`; `tests/test_traceability.py` (8) |
| 2 · Laboratory | done | `GET /api/backtest/strategies`, `POST /api/backtest/compare`, view `Lab`, `server/datasets.py` |
| 3 · Reading results | done | R histogram, underwater, top-5 concentration with variable phrase, freshness chip |
| 4 · Interaction | done | shortcuts with `?`, palette with test alert and stat reset, “why not work” banner |
| 5 · Cierre | hecho | 370 backend / 55 frontend, build 1,1 s, ledger verificado |

### What was found when executing (was not in the plan)

| Failure | How it looked | Arrangement |
|---|---|---|
| Two threads were writing to the same SQLite connection | "cannot commit - no transaction is active" in `/api/bot/start` during a replay | `_LockedConnection` with `RLock` + 4-wire test |
| The status after a control could remain old on the screen | button said "running", the UI was still "stopped" | `publish_now()` after each action and state captured before yielding |
| `/api/datasets` listed next to the profile | Empty laboratory with `okx` profile | directory `data/` + `EZUR_DATA_DIR` |
| `run_id` repeated between strategies | ambiguous report | uuid per execution |
| `null` led the ranking with 0.00 R | misleading reading | no-trade strategies go to the end |
| `"es-ES"` on the chart | the agnostic guardian read it as the symbol ES | browser locale |
| Activating alerts in Settings did not activate anything | the test button said "disabled" even though the config said `enabled: true` | the notifier is rebuilt on save, with test |
| The graph said “live” with data from half an hour ago | chip review with the last candle | chip with real age (live/delayed/stopped/no data) |
| «It failed several times, wait a bit» | never unlocks by waiting - lasts until next session | corrected sentence with the real mechanism |
| The laboratory table highlighted the "best" loser | comparison of 4 strategies, all in red | highlighting demands hope > 0 |
| `/api/health` responded to `ok` with the dead feed | living process was not distinguished from living motor | `engine.status`, `feed` and `last_bar_age_s` |

### Added after plan

| Piece | Why |
|---|---|
| `tests/test_parity.py` | the same CSV for `run_backtest` and for the engine in paper: same operations, P&L to the penny, three fill models |
| `BlockedBanner` | a lock code without a date or exit seems like a temporary failure |
| Top-5 concentration | The result of this strategy comes from a single operation; the panel says it with those numbers |
| `reasons.ts` | a single code map for both modes |
| Chart memory | temporality and layers in `localStorage`: it is reading preference, not server status |

## Fuera de alcance (declarado)

- Actual execution against broker (ADR 0.3 is still open).
- Strategy with edge: the night improves the measuring instrument, it does not invent alpha.
- Multi-user, authentication and remote deployment.
