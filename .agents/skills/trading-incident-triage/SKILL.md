---
name: trading-incident-triage
description: "Diagnose ezur incidents without destroying evidence: stopped engine, liveness, feed stale, zero trades, unbalanced equity, duplicate trades, broken ledger, stuck replay or locked base. Use it when the bot does not operate, the data ages, the numbers do not add up or you have to decide whether to stop and how to contain."
version: 1.1.1
---

# Triaje de incidentes

## When to use it

The bot does not enter, the status is `error`, the quality becomes `degraded`/`stale`, the equity
does not add up, repeated operations appear, the ledger does not verify or the replay stays
nailed. For the normal routine use `trading-bot-ops`.

## The first ten minutes

1. **No borres la base, no hagas reset, no reinicies a ciegas.** Primero se captura.
2. Guarda el estado:

```powershell
curl.exe -s http://127.0.0.1:8765/health | Tee-Object reports/incident-liveness.json
curl.exe -s http://127.0.0.1:8765/api/health | Tee-Object reports/incident-health.json
curl.exe -s http://127.0.0.1:8765/api/status | Tee-Object reports/incident-status.json
curl.exe -s "http://127.0.0.1:8765/api/events?limit=200" | Tee-Object reports/incident-events.json
python -m server.diagnostics --profile profiles/okx --strict
python -m server.experiments --verify
```

3. Copy the base before any write:

```powershell
Copy-Item profiles/okx/terminal.db "backups/incident-$(Get-Date -Format yyyyMMdd-HHmm).db"
```

4. Classify: does the process live? Does the engine run? Does the feed broadcast? Does risk block?
   Does the data persist?

## Symptom matrix

| Symptom | First check | Frequent cause |
|---|---|---|
| `engine.status` is not `running` | `/api/health` and `/api/status` | profile with `auto_start: false`, manual stop, feed error |
| `quality: stale` | `last_bar_age_s` and `engine.feed` | provider down, network, CSV out of stock, watch |
| Zero operations with `running` engine | `data.risk.block_reason` | warmup, closed session, risk limit, streak, promotion |
| `block_reason: equity_mismatch` | `server.diagnostics --strict` | libro y curva guardada divergen |
| Trades repetidos | `data.mode` y `feed.loop_sessions` | replay en bucle del demo, no duplicados reales |
| Ledger does not verify | `server.experiments --verify` | manual editing or corruption of JSONL |
| Replay nailed | `/api/events`, console | feed exhausted without `loop_sessions`, parsing error |
| `database is locked` | processes and port 8765 | two instances on the same profile |

## 1. The engine does not run

```powershell
curl.exe -s http://127.0.0.1:8765/health
curl.exe -s http://127.0.0.1:8765/api/health
Get-Content profiles/okx/config.json | Select-String 'auto_start|live_enabled|provider'
```

- `auto_start: false` → `POST /api/bot/start`; It is not a failure.
- `/health` 200 but `engine.status` `stopped` → the process lives; look at profile and
  promotion; It's not a crash.
- `/health` does not respond → `scripts/watchdog.py` (every 5 s) should relaunch the
  listener with `auto_start=false`; check `data/watchdog.log`. If the watchman
  It's not there either, `ezur-watchdog-keepalive` relaunches it every 5 min; check homework
  before releasing a copy by hand. Do not call `/api/bot/start` to “fix” a
  cuelgue.
- `status: error` → see the last `error` event and the process log.
- The process does not respond → check that there is no other instance:

```powershell
Get-NetTCPConnection -LocalPort 8765 -State Listen | Select-Object OwningProcess
Get-Process -Id <pid> | Select-Object ProcessName,Path
```

Two processes on the same `terminal.db` explain locks and strange states. kill the
duplicate, not the one with the correct window.

## 2. Feed stale o degraded

The motor freshness watchdog runs every 30 seconds and **only ages the quality and
cancels pending orders**: does not restart the feed. At 180 s mark `degraded`; to the
900 s, `stale` y cancela pendientes. No lo confundas con `scripts/watchdog.py`, que
monitors the process by `/health`. If the supplier doesn't come back, the engine won't heal itself.

```powershell
curl.exe -s http://127.0.0.1:8765/api/status | Select-String 'quality|last_bar_ts|staleness_ms'
curl.exe -s http://127.0.0.1:8765/api/events?limit=50
```

Revisa `data.data.quality`, `data.data.last_bar_ts`, `data.data.bars_available` y el
last `error` of the feed. For OKX, check connectivity and quota; for CSV, which
file have new sails; for simulated, the replay has not finished.

If the feed is down and there is an open position, decide explicitly: wait, pause
or close. The watchdog does not close positions.

## 3. Does not enter even if there is a signal

```powershell
curl.exe -s http://127.0.0.1:8765/api/status
```

Lee `data.risk.blocked`, `block_reason`, `block_count` y `data.strategy.state`.

| `block_reason` | Meaning | Action |
|---|---|---|
| `stale_data` | datos viejos | arreglar feed |
| `stale_order` | pending order expired (TTL 120 s) | normal; wait for new signal |
| `stale_signal` | the signal arrived late | normal; do not force |
| `outside_window` | outside session window | wait for opening |
| `emergency_active` | emergencia activa | `DELETE /api/emergency` si procede |
| `equity_mismatch` | mismatch | see section 4 |

If there is no crash, check warmup (`warmup_requirements`), session (`is_open`),
limits (`max_trades_per_day`, `max_concurrent_positions`, daily loss), streak
(`no_trade_after_consecutive_losses`) and that the strategy is not `null`.

## 4. Equity descuadrada

```powershell
python -m server.diagnostics --profile profiles/okx --strict
python -m server.equity --profile profiles/okx
```

`diagnostics` compares the saved curve with the book and outputs a 1 if something doesn't add up.
`equity` without flags only reports. If the book is the truth and the curve is wrong:

```powershell
python -m server.equity --profile profiles/okx --apply
```

`--apply` makes a previous copy. With the engine alive, `--force` falls apart in the next
candle; To really fix it, stop the engine first. After a hard stop for
drawdown, `--reset-peak` resume with copy and event; Don't use it to hide losses.

## 5. Trades duplicados

The table has partial unique index per signal (includes `side`). A real duplicate
should be impossible when inserting; If it appears, investigate before deleting.

- `profiles/demo` with `loop_sessions: true` repeats the same synthetic session: they are not
  duplicates, they are different passes. Check it by `mode` and timestamps.
- An unstable `Signal.key` in the plugin can generate two different entries.
- A backfill that sees the same candle again should not insert twice: the index will
  impide y el evento queda en consola.

```powershell
curl.exe -s "http://127.0.0.1:8765/api/trades?limit=20"
```

## 6. Ledger roto

```powershell
python -m server.experiments --verify
python -m server.experiments --find <experiment_id> --json
```

The JSONL is append-only: do not edit it to "fix" a hash. If the chain breaks,
preserves the file, restores the last good copy and leaves a record. No ledger
verified there is no promotion or validation claim.

## 7. Replay atascado

If the feed ends and `loop_sessions` is `false`, the motor goes to `stopped`: that's correct,
not a hang. If the replay is restarted, the engine ignores ticks before the last
processed candle to avoid repeating operations. A CSV with gaps or jumbled dates
you can leave the replay waiting: validate the dataset with `server.integrity` or
`POST /api/data/validate`.

## 8. UI desincronizada

If the API is fine but the screen is not: reload, look at the browser console and the
WebSocket `/api/ws`. The snapshot is the source of truth; React does not calculate P&L or
signs. An unknown `kind` is discarded and logged: it does not break the render.

## Containment and closure

| Situation | Containment |
|---|---|
| Feed dropped with position | explicitly pause or close; not leaving it "to see" |
| Equity out of balance | stop, diagnose, `--apply` with copy |
| Duplicates or ghost position | stop, copy base, review books |
| Broken Ledger | stop promotions, preserve file, restore copy |

When finished, leave in `events` or in the report: time, symptom, commands executed,
cause, fix and what was avoided. If the incident affected an operation, check if the
dry-run is still valid before promoting anything.

For an unattended session, preflight, hard stops and keepalive are in
`trading-afk`; This triage begins when that session has already failed.