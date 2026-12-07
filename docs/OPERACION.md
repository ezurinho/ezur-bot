# Operation

Procedures for whoever operates the terminal. The engine and account are local;
alerts can go out to a webhook or an external dead-man.

## Arrancar

```powershell
python run.py                                        # perfil por defecto
$env:EZUR_PROFILE_DIR="profiles/demo"; python run.py     # perfil de ejemplo
```

It remains in `ZPH0Z Con el `auto_start` por defecto (`true` in
`config.json`) the motor is already `running` when opening: consumes the feed and evaluates the
strategy without anyone pressing anything. To wait for explicit orders,
`"auto_start": false` en el perfil.

The interface has two densities—**Basic** and **Advanced**—described in
`docs/UI.md`; They don't change the behavior of the engine, just how much it is taught.

## Los cuatro controles

| Control | Efecto | Estado persistido |
|---|---|---|
| Start | re-evaluate and consume the feed (with `auto_start` it is already given) | `running` |
| Pause | stop evaluating; position and pending order are still alive | `paused` |
| Stop | engine stopped; same idea as pause, different state name | `stopped` |
| Emergency | cancels pending orders and blocks new entries | `paused` + `emergency` |

The emergency **does not** close an open position: that is decided by the operator with
«Close position». Blocking the exit along with the entrance is how you get lost
money for not being able to go out.

## Rutina diaria

1. `GET /api/health` and look at the top bar: session, data quality, mode.
2. If the quality says `degraded` or `stale`, check the feed before operating. The
   Freshness is measured between ticks, not against the clock: a replay from yesterday is not
   "old", a stopped feed yes.
3. Launch and read the strategy dashboard: phases, metrics and reason for blocking.
4. When closing: Stop. Open positions close themselves on time
   configured if `close_at_session_end` is active.

## Paper door (not the promotion)

The G5 promotion decides whether a strategy can start at full risk. The
Puerta Paper answers another question: if the sample is already enough to judge the
paper. It is read without starting the server and without touching the base:

```pwsh
python -m server.paper --profile profiles/okx
python -m server.paper --profile profiles/okx --gate
python -m server.paper --profile profiles/okx --json
```

Gate requires **100 closed trades or 12 weeks**, profit factor
> 1.10, expectation > 0.05 R, maximum drawdown ≤ 2.5% and worst day ≥ -1%. Yes at
12 weeks there are less than 100 operations, the status is `muestra_insuficiente`:
It is not approved because you have waited. `--gate` exits with code 1 while the status
other than `pasa`, to be able to use it in a scheduled task. It does not change the risk or
autoriza LIVE.

The report adds the outstanding position (notional and times the capital), the average cost
and maximum in R, the basic points per side and the door. The cost limit comes out
profile `risk.max_cost_r`; If it is exceeded, the line marks it as
`SUPERADO`. `--json` publishes the same data to `paper_gate`, `costs` and
`open_position`.

## Replay en bucle

With `feed.loop_sessions: true` (the demo profile has it active) the replay starts again.
start the session at the end: the candles are rebuilt and the history continues
accumulating. That's why the demo shows repeated operations with the same time —
They are different passes of the same synthetic session, not duplicates. With
`loop_sessions: false` the motor ends at `stopped` and the operator decides when
volver a empezar.

## Diagnosis

```powershell
python -m server.diagnostics --profile profiles/demo             # solo lectura; usa su terminal.db
python -m server.funnel                                        # embudo de evaluación
python -m server.experiments                                     # ledger de experimentos
curl http://127.0.0.1:8765/api/stats                              # estadísticas vivas
```

| Symptom | Where to watch |
|---|---|
| Does not enter any operation | risk panel: `block_reason` and `block_count` |
| Chart is empty after changing instruments | the feed is rebuilt and the replay restarts; wait a few seconds |
| `quality: stale` | the feed stopped broadcasting; review provider or CSV |
| Console full of a single message | repeated rejections are grouped every 120 s on purpose |
| The verdict does not change | is correct: the strategy has no edge |

## Reset operativo

```powershell
python -m server.reset --dry-run     # qué se borraría
python -m server.reset --yes         # archiva y limpia
```

Archive the database to `backups/` before touching anything and leave `trades`,
`events`, `equity` and `kv` empty. Backtests are kept unless requested
lo contrario (`POST /api/stats/reset` con `include_backtests: true`).

## Change strategy on the fly

```powershell
curl -X PUT http://127.0.0.1:8765/api/config -H "Content-Type: application/json" `
  -d '{"patch": {"strategy": {"id": "donchian", "params": {"channel": 20}}}}'
```

The plugin is rebuilt, the feed is remade and the replay restarts from the
beginning of the session. Invalid parameters return `422` and the motor
Continue with the previous strategy: it never stays halfway.

## Copias de seguridad

| What | Where | Frequency |
|---|---|---|
| Base de datos | `profiles/<perfil>/terminal.db` | diaria |
| Settings | `profiles/<perfil>/config.json` | when changing it |
| Ledger de experimentos | `reports/experiments.jsonl` | nunca se borra |
| Simulation reports | `reports/backtest/` | per run |

The ledger is append-only: it is the only proof of what was tested and with what verdict.
Losing it turns research history into opinions.

## Real Market (OKX, data only)

`profiles/okx` Profile: BTC-USDT 1-minute candles from the OKX public API.
There are no keys, there is no broker: it is **paper** with real prices.

```pwsh
$env:EZUR_PROFILE_DIR = "profiles/okx"
python run.py
```

What the feed does:

| Paso | Comportamiento |
|---|---|
| Backfill | Order 240 1m candles (4 hours) so that the strategy has a real warmup |
| Poll | Every `feed.poll_interval_s` (5 s) requests the last candles and only emits the new ones |
| Aligned | Only issues a tick when **all** instruments have that candle |
| Failure | Count `failures`, save `last_error` and retry with increasing wait; quality goes to `stale` |
| Lock | None: `GET` runs in a thread (`asyncio.to_thread`), websocket continues publishing |

### Readiness: la primera vela viva manda

The backfill serves to warm up indicators, but does not prove that the feed is
delivering data. `/api/ready` requires a post-start candle marked
hurray for the adapter:

- During the first **120 s** it returns `503` with `waiting_first_bar` and
  `startup.in_grace=true`. The watchdog does not count it as a fall.
- Once grace has passed without any live candle, it returns `503` with `feed_no_data` and a
  `message` that says how long was waited. The watchdog starts counting failures and
  restarts after three checks, like with an old feed.
- With the first live candle, the check returns to the normal freshness limit
  (`feed_stale` if the last candle exceeds 30 min).

Thus a reboot is not declared operational just because the backfill brought history
recent; The survey must have delivered at least one new candle.

Why OKX and not Binance: Binance returns **451** and Bybit **403** by region
from this machine; OKX responds without a code. The adapter is generic: any
venue with REST sails enters through `server/market/` without touching the engine.

Real limits to keep in mind: OKX allows 20 requests/2 s per IP for
public endpoints; with 2 instruments every 5 s 4% is used. do not climb
`poll_interval_s` below 2 s without looking at the quota.

**What this profile does not demonstrate:** that the strategy wins. The reference is a
crossing of averages without validating and in 1m the costs eat up the movement. It's a
test bench with real prices, not a recommendation.

## Alertas fuera de banda

If the bot runs at night or in another window, the screen does not warn. The notifier
writes the local file and, if there is a webhook, also delivers through that channel; none
blocks the engine:

- **Local file, always**: each alert is added to `data/alerts.jsonl` as
  a JSON line and on Windows a floating system prompt appears. Does not use
  servicios externos ni credenciales y no depende de que el webhook responda.
- **Additional webhook, if there is a URL**: a POST with the same JSON to the URL
  configured. A webhook failure does not delete or impede the local line.

`alerts.channel` only decides whether to add the webhook: `auto` and `webhook` use it
when there is URL; `file` suppresses it even if a URL is configured. The file is
changes with `alerts.file_path` and the Windows prompt with `alerts.desktop_toast`.
The watchdog reads the same block `alerts` from the profile and resolves `file_path`
relative to the project root: a scheduled task does not write alerts to
another folder.

Each `warn` or `error` level event is delivered based on `min_level` (stop of
emergency, stop loss, repeat rejection, delivery drop). In addition, these operational notices are always sent, without depending on `min_level`:

- **Position opening and closing**, with symbol, side, units, price, stop,
  objetivo, motivo de salida y P&L neto.
- **Daily summary**, when changing sessions (00:00 UTC in profile `okx`), with
  closed, winning, losing operations, P&L, equity, open position and
  the next step.
- **Feed transitions** (`category="feed"`): `degraded` and `stale` report a
  once per change, and the return to `ok` warns of the recovery **only if the
  reported the problem**. A degraded baseline at boot does not generate a warning
  fake recovery. The same state is not repeated in each turn of the
  watchdog.
- **Rejection due to old data in the backfill**: a candle before the start
  it still blocks and counts the signal, but it registers as `info` and is not
  sends to the alert channel. A `stale_data` with a post-start candle
  Yes, it warns as `warn`.
- **Process watchdog** (`category="system"`): first failure of `/api/ready`,
  reboot, recovery, crash after reboot and possible crash loop. He
  watchdog uses the same local channel; If the alerts are off, all that remains is
  `data/watchdog.log`.
- **Starting stops** (`category="system"`): if the engine does not start for
  invalid configuration, unbalanced equity, blocked promotion or failure of
  autostart, `/api/ready` publishes `startup_block` and the watchdog reports a
  once with `motor parado sin reiniciar`. Doesn't restart it: a reboot doesn't fix it
  none of those causes. If the profile is corrupt, the watchdog uses the
  local file `data/alerts.jsonl` as emergency channel so that the notice
  Don't depend on broken configuration.

Openings/closings and daily summary are turned off separately with
`alerts.position_events=false` y `alerts.daily_summary=false`. El resumen se
mark on a per-session basis, so a restart doesn't repeat it. A backfill that
crosses midnight can deliver candles out of order; the summary only appears
when the previous session has already closed, so a restart does not advance the
session in progress.

```pwsh
# Canal local: no necesita URL ni cuenta
$env:EZUR_PROFILE_DIR = "profiles/okx"
python run.py

# Webhook adicional: el archivo local sigue recibiendo con channel="auto"
$env:EZUR_ALERT_WEBHOOK_URL = "https://hooks.example.com/term"
```

Reglas que aplica el notificador:

| Regla | Comportamiento |
|---|---|
| Channel | The local file always; `auto`/`webhook` add webhook if there is URL; `file` deletes it |
| Local file | `data/alerts.jsonl`; one JSON line per alert, rotated to `.1` upon reaching 2 MB |
| Windows Notice | One system globe per alert with `desktop_toast=true`; If the system blocks it, the alert still remains in the file |
| Minimum level | `warn` by default; `error` to receive only the serious. Opens/closes and daily summary are explicit and are not filtered |
| Positions | `position_events=true` by default: one warning when opening and another when closing |
| Daily Summary | `daily_summary=true` default: once per session, when moving to the next |
| Duplicates | The same message is sent once every 60 s; `system`/`feed` are exempt to avoid losing transitions |
| Cola | 256 alertas; si se llena, se descartan y se cuentan |
| Failures | 3 attempts with increasing wait; a partial delivery adds `failed` and the counter of the channel that failed, and leaves an event on the console |
| Lock | Never: submission occurs in a separate thread |

Comprobar que funciona sin esperar a un desastre:

```pwsh
curl -s http://127.0.0.1:8765/api/alerts
curl -s -X POST http://127.0.0.1:8765/api/alerts/test
Get-Content data/alerts.jsonl -Tail 3
```

`/api/alerts` must say `enabled:true`, `channel:"file"` or `"dual"` and the file must
terminate test alert (`category:"test"`). On Windows too
the balloon appears; If it doesn't appear, check Concentration Assist, but the
file line is proof that the delivery occurred.

### Dead-man externo

The notifier notifies when an event occurs. The dead-man warns when it does not occur
nothing**: if the equipment, the network or the watchdog itself goes down, they stop arriving
pings and the external service alert. It is not an uptime check that enters from
out; It is the watchdog who makes an outgoing `GET`, without opening ports.

The heartbeat is configured in the `alerts` block of the operating profile:

```json
"alerts": {
  "deadman_url": "https://hc-ping.com/<uuid-del-check>",
  "deadman_interval_s": 60
}
```

- `deadman_url` is the unique URL of the check. Empty or absent means off:
  no request is made.
- `deadman_interval_s` supports 5s to 24h; 60 s is the recommended value.
  The external service must have a period of 1 minute and a grace period greater than
  the 5 minutes of watchdog keepalive; 10 minutes avoids false positives
  while the keepalive relaunches the watchman.
- It is independent of `alerts.enabled` and the webhook: you can have only the
  dead-man, sin alertas locales.
- In a manual test you can use `EZUR_DEADMAN_URL` and
  `EZUR_DEADMAN_INTERVAL_S`, which have priority over the profile. For him
  automatic start it is advisable to leave the URL in the profile: SYSTEM tasks
  They do not inherit variables from the user's session.
- Changing these values ​​requires restarting the watchdog; read them only once a
  arrancar.

Shipping is a `GET`; any `2xx` response counts as delivered. The
Failures are not retried in a loop (the next heartbeat is the retry) and are not
They block the watchdog. The first failure and recovery are left in
`data/watchdog.log`; the full URL is never logged. Healthchecks.io is a
free and direct option, but any dead-man endpoint that accepts will work
`GET` y alerte por silencio.

## Losing streak: pause or stop

`no_trade_after_consecutive_losses` (N) blocks new entries upon reaching N
consecutive losses. What happens next is up to `loss_streak_cooldown_min` to decide:

| Valor | Comportamiento |
|---|---|
| `0` | blocking lasts until next session (00:00 profile UTC) |
| `> 0` | The blockade is lifted only after those minutes from the last departure; each new loss restarts the pause |

Profile `okx` uses `N=3` and 45 minutes: last night's series accumulated 6 stops
in a row and with `0` the bot would have spent the rest of the day looking at the wall. The
interface phrase comes from the same data: if the pause exists, it says how many
minutes; If not, it says it lasts until the next session.

## Configure alerts from the interface

Settings → Advanced → **External Alerts**: Enable, Optional URL and Level
minimum. With the empty URL only the local file is used; When you type a URL
It also delivers by webhook, without stopping writing the file. When saving, the
server rebuilds the notifier hot: no reboot required. The button
**Send test alert** delivers a real alert and informs if it reached
some channel or if the delivery was partial; a "queue" is not a test.

The URL can also be set with `EZUR_ALERT_WEBHOOK_URL`, which takes priority
about the file. Without URL there is nothing to configure: the `okx` profile already leaves
active alerts on the local channel.

The dead-man is not edited from that card: it goes in `alerts.deadman_url` of the
profile, because it is sent by the watchdog and not the web server.

## Variables de entorno

The prefix is ​​`EZUR_`. The old `TERMINAL_*` names still work for
do not break previous scripts; if both are defined, `EZUR_*` wins.

| Variable | For what |
|---|---|
| `EZUR_PROFILE_DIR` | Folder with `config.json` and `terminal.db` (profile) |
| `EZUR_CONFIG_PATH` / `EZUR_DB_PATH` | Rutas sueltas, si no se usa perfil |
| `EZUR_HOST` / `EZUR_PORT` | Where `run.py` listens (by default `127.0.0.1:8765`) |
| `EZUR_OPEN` | `1` opens browser on startup |
| `EZUR_EXPERIMENT_LEDGER` | Experiment JSONL ledger path |
| `EZUR_ALERT_WEBHOOK_URL` | Alert webhook; defining it already activates them |
| `EZUR_DEADMAN_URL` / `EZUR_DEADMAN_INTERVAL_S` | Dead-man heartbeat URL and period; prevail over the profile |

## Lo que no hace

- Does not send orders to a broker: there is no adapter and LIVE is blocked by design.
- Does not promise profitability. The G5 gate rejects everything that does not have expectations
  positiva, y hoy rechaza las tres estrategias incluidas.
- It does not auto-adjust parameters: any change is explicit and is recorded.
