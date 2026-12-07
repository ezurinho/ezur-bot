---
name: trading-bot-ops
description: "Operate the ezur trading terminal: start by profile, engine states, liveness, feed health, controls, backups, strategy change and equity reconciliation. Use it when you need to start or stop the bot, check why it is not trading, change profiles, make a copy or recover an out of balance account."
version: 1.3.1
---

# Terminal operation

## When to use it

Start, stop or pause the bot; check that the feed is live; change profile or
of strategy; make a copy before touching something; rebuild equity; restart the
operational status. For specific errors (does not enter, old data, duplicate trades,
ledger roto) usa `trading-incident-triage`.

## Reglas duras

1. **Paper solamente.** `live_enabled` se queda en `false`; LIVE exige adaptador,
   flag and explicit confirmation. Do not activate it to "test".
2. **Do not edit SQLite with the live engine.** Use the API or commands in this skill.
3. **Do not relax doors or tests** for an operation to pass.
4. **Each figure comes from an executed command**, not an estimate.
5. Before a reset or a `--apply`, copy: the command archives, but the copy
   externa es tuya.

## Arranque y perfiles

| Profile | Command (PowerShell) | Data |
|---|---|---|
| OKX paper | `$env:EZUR_PROFILE_DIR="profiles/okx"; python run.py` | Velas 1m reales de OKX |
| Demo | `$env:EZUR_PROFILE_DIR="profiles/demo"; python run.py` | Synthetics, loop replay |
| Aggressive | `$env:EZUR_PROFILE_DIR="profiles/agresivo"; python run.py` | Synthetics, more risk |

`start_paper.bat` does the same as the first row, with the server in the background
(`pythonw`, no window): your decisions remain in `data/run/start_paper.log` and the
motor output at `data/run/engine.log`.

Sin `EZUR_PROFILE_DIR` se usan
`data/config.json` and `data/terminal.db`. The panel remains at `http://127.0.0.1:8765`;
`EZUR_HOST`, `EZUR_PORT` y `EZUR_OPEN=1` cambian host, puerto y apertura del navegador.

The tasks `ezur-paper` (motor), `ezur-watchdog` (watchman) and
`ezur-watchdog-keepalive` (relaunches the guard every 5 min) are recreated from this
copia con `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\tarea_programada.ps1`;
checks that the registered action of each one points to the file of this repo and fails
but. All three are removed by adding `-Borrar` at the end. The keepalive uses the same lock
than the watchman: if there is already one alive, the new copy exits without restarting anything.

With `auto_start: true` (default) the motor is already `running` when opening. With `false`
remains `idle`/`stopped` until `POST /api/bot/start`. With `promotion.required=true` and
`mode=block`, manual start is also blocked if evidence does not pass, including
the `config_hash`; Do not force the start, validate or leave the paper stopped.

## Salud en 30 segundos

```powershell
curl.exe -s http://127.0.0.1:8765/health
curl.exe -s http://127.0.0.1:8765/api/health
curl.exe -s http://127.0.0.1:8765/api/status
```

`/health` is liveness of the process: `{"status":"ok"}` responds if the server is
alive, without depending on the engine. It is the one used by `scripts/watchdog.py`.
`/api/health` devuelve `status`, `version` y `engine` con `status`, `mode`, `feed`,
`last_bar_age_s` y `session`. Un 200 no basta: si `engine.status` no es `running` o
`last_bar_age_s` grows non-stop, the process lives but the bot does not.

`/api/status` returns the full v1 snapshot. Look, in this order:

| Field | Healthy | Problematic |
|---|---|---|
| `data.status` | `running` | `stopped`, `paused`, `error` |
| `data.data.quality` | `ok` | `degraded` (>180 s), `stale` (>900 s) |
| `data.data.provider` | the expected (`okx`/`simulated`) | other or empty |
| `data.risk.block_reason` | `null` | `stale_data`, `stale_order`, `equity_mismatch`, `loss_streak` |
| `data.strategy.state` | that of the plugin (`scanning`, `disabled`…) | `error` or unexpected vacuum |
| `data.position` / `data.orders` | consistent with Operations | ghost position or old order |

## Watchdog del proceso

```powershell
python scripts/watchdog.py
```

Checks `/health` every 5s; After 3 failures it kills only the PID that listens at 8765 and
relaunches `run.py` with the `okx` profile. It never calls `/api/bot/start`: the paper
resumes only if the profile has `auto_start: true`, which is what `okx` has.
Task `ezur-watchdog` starts it at login, 60 s after engine; the
task `ezur-watchdog-keepalive` relaunches it every 5 minutes in case the guard himself
dies. The manual command is still useful for a single session.
Log: `data/watchdog.log`;
server output: `data/paper-15m-server.log`. Do not confuse it with the watchdog of
engine freshness, which only marks `degraded`/`stale` and cancels pending.

The motor takes a lock on account (`profiles/okx/terminal.lock`): a second process
On the same basis it refuses to boot with the owner's PID. The lock is released by
system when the process dies, so the watchdog can restart without cleaning files.

## Los cuatro controles

```powershell
curl.exe -s -X POST http://127.0.0.1:8765/api/bot/start   -H "Content-Type: application/json" -d '{}'
curl.exe -s -X POST http://127.0.0.1:8765/api/bot/pause   -H "Content-Type: application/json" -d '{}'
curl.exe -s -X POST http://127.0.0.1:8765/api/bot/stop    -H "Content-Type: application/json" -d '{}'
curl.exe -s -X POST http://127.0.0.1:8765/api/emergency
curl.exe -s -X DELETE http://127.0.0.1:8765/api/emergency
```

| Action | What does it do | What it does NOT do |
|---|---|---|
| Start | resume feed and evaluation | does not resurrect an invalid configuration |
| Pause | stop evaluating; position and order follow | does not cancel the pending order |
| Stop | engine stopped | does not close the position |
| Emergency | cancels orders and blocks entries | **does** close the open position |

To close a position: `POST /api/position/close`. To cancel orders:
`POST /api/orders/cancel`.

## Change strategy on the fly

```powershell
curl.exe -s -X PUT http://127.0.0.1:8765/api/config -H "Content-Type: application/json" `
  -d '{"patch": {"strategy": {"id": "donchian", "params": {"channel": 20}}}}'
```

The plugin is rebuilt, the feed is remade and the replay restarts. Invalid parameters
they return `422` and the engine continues with the previous strategy. The live scheme is in
`GET /api/strategy/schema`. Changing the strategy or its parameters invalidates the
evidence by `config_hash`: not a promotion; re-validate before operating.

## Copies and recovery

| What | Where | When |
|---|---|---|
| Account | `profiles/<profile>/terminal.db` | daily and before touching anything |
| Config | `profiles/<profile>/config.json` | when changing it |
| Ledger | `reports/experiments.jsonl` | never deleted |
| Reports | `reports/backtest/` | per run |

```powershell
Copy-Item profiles/okx/terminal.db "backups/terminal-$(Get-Date -Format yyyyMMdd-HHmm).db"
python -m server.diagnostics --profile profiles/okx --strict
python -m server.equity --profile profiles/okx
```

`diagnostics --strict` leads 1 if there are impossible rows, equity deviation or
hard stop. `equity` compares the saved curve with the book; `--apply` rewrites it
with previous copy and `--reset-peak` resumes after a hard stop. Do not use `--force` with
the engine alive unless you know that the next candle will undo it.

## Reset operativo

```powershell
python -m server.reset --dry-run # show what is archived and what is deleted
python -m server.reset --yes       # archiva en backups/ y limpia trades/events/equity/kv
```

Keeps backtests unless `include_backtests` is requested. The ledger is not touched.

## When to stop and climb

Stop the engine (`POST /api/bot/stop`) and do not blindly restart it if:

- `equity_mismatch` persiste tras `server.equity` (hay un descuadre que no se explica).
- El ledger no verifica (`python -m server.experiments --verify`).
- There are duplicate trades or a position that the broker/data does not justify.
- The feed has been `stale` for more than 15 minutes and the provider does not respond.

After: `trading-incident-triage`. Don't delete the base to "fix" it.

## Interfaz y preview

- The panel is served from `frontend/dist`; if you change `frontend/src`, recompile with
  `cd frontend && npm run build` before recharging. No need to restart the engine
  to serve the new build.
- The current aesthetic is a living cabin: `frontend/src/styles.css` preserves the
  functional base and `frontend/src/hud-live.css` adds reticle, depth and
  telemetry. Do not reintroduce "AI slop" (orbs, purple gradients, glass
  generic or ornaments without data). The decision lives in `brain/pages/ui-cabina-viva.md`.
- The basic hero's decision network is the actual trace of `buildReasoning`, not a
  neural model: six nodes with marks ✓/✗/!/· and the label “deterministic trace”.
  Receive `live`; pulses and edge flow are only animated with motor
  `running` and fresh feed. If you change the order of the phases, update too
  `DecisionNetwork`; respeta `prefers-reduced-motion`.
- If the user asks to leave the panel open, register it in the local browser and do not
  Do not close the server or the preview when finished. Check the render with a screenshot
  antes de afirmar que se ve bien.

## Referencias

- `docs/OPERACION.md` — full runbook, alerts, loss streak.
- `docs/API.md` — contratos de los endpoints.
- `README.md` — arranque, escritorio e instalador.
- `trading-afk` — unattended session in paper, keepalive and hard stops.