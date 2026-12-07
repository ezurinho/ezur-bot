---
name: trading-afk
description: "Leave ezur on paper unattended without turning it into a blind loop: preflight, Windows tasks, watchdog with keepalive, bounded research, surveillance, hard stops and handoff. Use it when full automation, full AFK, no stop, leave the bot alone or a long session without intervention is requested."
version: 1.0.0
---

#Operation AFK

## What does it mean here

AFK is **paper unattended**: the engine continues with real data and rules while no one
look at the screen. "No stop" means do not interrupt it while it is healthy; **No**
significa mantener vivo un proceso roto, saltarse una parada deliberada ni encender
LIVE.

LIVE is still prohibited: `live_enabled` stays at `false`. An AFK session does not promote
a strategy, does not change thresholds and does not convert a backtest into an order.

## Preflight

Run this before leaving the machine alone. If something goes wrong, don't start AFK mode.

```powershell
# 1. The profile that is going to run is not live and does not block the start by surprise.
$cfg = Get-Content profiles/okx/config.json | ConvertFrom-Json
$cfg.live_enabled          # debe ser false o no existir (el default es false)
$cfg.auto_start            # true: el paper se reanuda solo tras un reinicio del proceso
$cfg.promotion             # required/mode/evidence: no lo fuerces

#2. The process and engine are healthy.
curl.exe -s http://127.0.0.1:8765/health
curl.exe -s http://127.0.0.1:8765/api/ready
curl.exe -s http://127.0.0.1:8765/api/status

#3. The evidence is not broken.
python -m server.diagnostics --profile profiles/okx --strict
python -m server.experiments --verify

# 4. Las tres tareas apuntan a esta copia del repo.
schtasks.exe /Query /TN ezur-paper /FO LIST /V
schtasks.exe /Query /TN ezur-watchdog /FO LIST /V
schtasks.exe /Query /TN ezur-watchdog-keepalive /FO LIST /V
```

If tasks are missing, they are recreated from the repo:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\tarea_programada.ps1
```

The script checks the registered action of each task. If one points to another folder,
falla en vez de dar por bueno un arranque que no existe.

Before you go, also check:

- `data/watchdog.log` exists and the last line is not a repeated error.
- There is enough free space for `profiles/okx/terminal.db` and its backups.
- If there is an alert webhook, a test alert actually arrives; without it, no one
  entera de una parada de madrugada.
- There is no other process listening on `8765` nor another watchdog with the same lock.

## Arranque

Tasks `ezur-paper` and `ezur-watchdog` are triggered at login (30 and 60 s).
`ezur-watchdog-keepalive` recasts the watchman every 5 minutes. If the watchman
died, the new copy starts; if still alive, single instance lock makes it exit
without touching the engine.

Tasks `ezur-paper` and `ezur-watchdog` are not executed until the next startup.
session; the keepalive starts one minute after registering and then repeats every 5
minutes. To get started now, use the manual route and let the tasks cover the
siguiente reinicio:

```powershell
Start-Process -FilePath ".\start_paper.bat" -WindowStyle Hidden
Start-Process -FilePath ".venv\Scripts\pythonw.exe" -ArgumentList "scripts\watchdog.py" -WindowStyle Hidden
```

Do not launch a second engine or a second watchdog "just in case": the lock on your own
The watchdog lock exists so that the extra copy can be output without duplicating operations.

### Research desatendido

The bot and the research engine are separate processes. If there is a pending queue and
you want to measure it while the paper runs:

```powershell
New-Item -ItemType Directory -Force data\research | Out-Null
$p = Start-Process -FilePath ".venv\Scripts\python.exe" `
  -ArgumentList @("-m", "server.research", "--loop", "--cooldown", "30") `
  -WorkingDirectory (Get-Location) `
  -RedirectStandardOutput "data\research\afk.out.log" `
  -RedirectStandardError "data\research\afk.err.log" `
  -WindowStyle Hidden -PassThru
$p.Id | Set-Content data\research\afk.pid
```

The loop is **finite**: when there are no pending specs left, it ends. Don't restart it
generating endless variants to keep you busy; repeat searches on it
data is overfitting, not productivity. `--seeds` and `--generate` are explicit acts,
no automatic steps every boot. Three failures in a row stop the loop: investigate
antes de relanzarlo.

## Vigilancia

Every 5 minutes, while awake or from another machine:

```powershell
curl.exe -s http://127.0.0.1:8765/api/ready
curl.exe -s http://127.0.0.1:8765/api/health
schtasks.exe /Query /TN ezur-watchdog-keepalive /FO LIST
Get-Content data\watchdog.log -Tail 30
```

Every 30 minutes, see what a 200 doesn't count:

| Field | Healthy | Problematic |
|---|---|---|
| `/api/ready` | `ready: true` | `feed_stale`, `heartbeat_stale`, `engine_*` |
| `engine.status` | `running` | `stopped`, `paused`, `error` |
| `data.data.quality` | `ok` | `degraded` (>180 s), `stale` (>900 s) |
| `data.risk.block_reason` | `null` o una pausa explicada | `equity_mismatch`, `stale_data`, `loss_streak` |
| tasks | all three exist and their action points to the repo | missing task or old route |
| `data/research/runs.jsonl` | grows if there is a queue | standing loop with pending tail |

Every day, in addition:

```powershell
python -m server.diagnostics --profile profiles/okx --strict
python -m server.experiments --verify
python -m server.research --report
Get-ChildItem profiles\okx\backups | Sort-Object LastWriteTime -Descending | Select-Object -First 5
```

## Paradas duras

Stop the engine (`POST /api/bot/stop` or interface control) and go to
`trading-incident-triage` si aparece cualquiera de estas:

- `live_enabled` moved to `true` or someone tried to enable LIVE.
- `equity_mismatch` persiste tras `server.equity`.
- `server.experiments --verify` fails, there is a duplicate trade or a ghost position.
- Feed takes more than 15 minutes `stale`; process watchdog does not fix
  proveedor.
- The watchdog restarts three times in 15 minutes or the keepalive encounters a fault
  that is not explained. Don't blindly disable the task: capture the state first.
- The disk is running out of space or the database cannot be copied.
- El bucle de research acumula tres fallos seguidos.

For a deliberate stop, stop the engine and **do not** delete the tasks: the watchdog
readiness does not reset a `stopped`/`paused` motor on purpose. If it is necessary to remove the
keepalive during a maintenance, disables only that task and re-enables it
al terminar.

## What it doesn't do

- No enciende LIVE ni firma promociones.
- Does not restart the feed or change strategies on its own.
- Does not delete the database, the ledger or the backups.
- Does not guarantee startup without a session started: the tasks are for the current user. A
  Windows service with credentials is another decision and is not simulated from here.
- Does not turn "no stop" into an infinite strategy generation loop.

## Handoff

At the end of an AFK session, leave a brief report with: time, profile, status of the three
tasks, PIDs, `/api/ready`, last candle, `block_reason`, number of trades, equity,
ledger verification, last lines of `data/watchdog.log` and
`data/research/afk.err.log`, and any incident. Without those figures there is no AFK session
verified, just one machine on.

## Skills relacionadas

- `trading-bot-ops`: arranque, controles y watchdog en detalle.
- `trading-incident-triage`: what to do when the hard stop already happened.
- `trading-ai-strategy-engine`: what the research loop measures and what cannot be stated.
- `trading-validation-pipeline`: promotion and holdout; They are never automated here.
