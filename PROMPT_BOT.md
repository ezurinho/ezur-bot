# CONTINUED — ezur (trading bot)

Paste this document as the first message of the project's **second chat**. The other chat
("AI Engine for BTC Strategies") is the research engine; this is the bot.

## 1. The two projects stay separate

| Chat | What it is | Where it lives |
|---|---|---|
| AI Engine for BTC Strategies | Research: specs, deterministic runner, 12 gates, PBO/DSR. Does not operate. | `…\.deepai-code\scratch\2026-11-22-motor-ia-…` · private repo `motor-ia-estrategias-btc` |
| **ezur** (this) | Trading terminal: deterministic engine, risk, **paper** execution, SQLite WAL and dashboard. | `C:\Users\Administrator\Downloads\bot-base` · private repo `ezur` |

Do not import the research runner into the bot or the other way around. They share philosophy—measure
before you believe—but they are different code bases.

## 2. Exact state, verified today

- Branch **`master`**, 25+ commits, **no remote** so far.
- Last commit: `d2fa1bc docs: night report with the measured numbers`.
- **Dirty tree on purpose**: the job was cut in the middle of the *time barrier* (which after a
  restart the engine cannot close a position with candles prior to its entry).
  - Modified: `server/db.py` (+43), `server/engine.py` (+21), `server/migrations.py` (+46),
    `tests/test_maintenance.py`, `tests/test_store.py`.
  - Untracked: `tests/test_replay_barrier.py`.
- Last known verification: **349 backend tests · 28 frontend · `tsc` clean · build 358 kB ·
  coverage 96 %**.
- UI at `http://127.0.0.1:8765`; the engine starts with `auto_start: true`.
- **18 experiments, 0 approved.** 9 of 10 gates measured; the holdout is missing, and by design.
- All three strategies lose and the **six combinations** of the walk-forward lose in all three
  windows. With unstructured synthetic data **that is correct**: if any passed, the
  problem would be the harness.

## 3. Architecture that is not changed without an ADR

Engine (`TradingEngine`) completely separated from the UI · FastAPI with `/api/ws` (snapshots) and `/api/*`
(REST) ​​· SQLite in **WAL** with `trades`, `events`, `equity`, `kv`, `backtests`, plus chained ledger
· `RiskManager` with order of checks and sizing · persistent emergency stop · triple
LIVE condition · sequence **BACKTEST → DRY-RUN → LIVE** · 7 views in Advanced and 4 in Basic ·
snapshot contract **v1 agnostic**: React doesn't know assets or strategies, everything comes from the backend
· strategy as `BaseStrategy.evaluate(market_data)` plugin.

## 4. Commands

| Command | What does it do |
|---|---|
| `python -m pytest` | Backend suite |
| `cd frontend && npm run test` | Component suite |
| `cd frontend && npm run build` | `tsc --noEmit` + Vite build |
| `python run.py` | Server at `127.0.0.1:8765` |
| `python -m server.simulation --days 60 --bars 390 --out reports/backtest/sim-60d.json` | Multi-session simulation |
| `python -m server.funnel` | Ledger evaluation funnel |
| `python -m server.walkforward` | Windows W1–W6 on a grille |
| `python -m server.experiments` | Experiment ledger with verdicts |
| `python -m server.diagnostics` | Read-only SQLite diagnostics |
| `python -m server.reset --dry-run` / `--yes` | Preview / run the operational reset |

The project already has its `.venv` with the dependencies (`requirements.txt`: fastapi, uvicorn, pydantic,
pytest, httpx, tzdata). The docs that rule: `docs/OPERACION.md`, `docs/PROTOCOLO_BACKTEST.md`,
`docs/DECISIONES.md`, `docs/COMO_ESCRIBIR_UNA_ESTRATEGIA.md`, `docs/API.md`.

## 5. Iron rules

- **Determinism**: only closed candles, no lookahead, no hidden state, no I/O in the strategy.
- The plugin **does not send orders or manage risk**: it returns mandatory `stop_price` and the engine
  decide.
- **Never crown a losing table.** If the walk-forward loses, it is written that it loses.
- Synthetic data **does not validate profitability**. Do not present a simulation like edge.
- All architectural decisions go to `docs/DECISIONES.md` as ADR.
- Tests and build in green before each commit; small commits and in English.
- **Paper only**: no actual execution, no exchange keys, no appends.
- If a change may alter the verdict of a strategy, it is notified before applying it.

## 6. What was in progress (start here)

The post-reboot **temporary barrier**. The changes are uncommitted and `tests/test_replay_barrier.py`
It has never been executed. The first job is to finish it, run the suite and commit **only if it passes**.

## 7. Known pending items

- Close the ADRs that were left open in `docs/INFORME_NOCHE_2026-11-23.md`.
- The **holdout**, the only unmeasured gate.
- Comparison of variants and curve against buy & hold in the UI.

## 8. First step I ask of you

1. Complete `git status` and `git diff` to view the WIP.
2. Activate `.venv` and run `python -m pytest`.
3. Finish the temporary barrier and pass the suite.
4. Paste me the actual output and tell me what's missing before committing.
