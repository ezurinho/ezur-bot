# Operation

Procedures for whoever operates the terminal. The engine and account are local;
alerts can go out to a webhook or an external dead-man.

## Start

```powershell
python run.py                                        # default profile
$env:EZUR_PROFILE_DIR="profiles/demo"; python run.py     # demo profile
```

The UI is at `http://127.0.0.1:8765`. With the default `auto_start` (`true` in
`config.json`), the engine is already `running` when you open it: it consumes
the feed and evaluates the strategy without anyone pressing anything. To wait
for explicit orders, set `"auto_start": false` in the profile.

The interface has two densities — **Basic** and **Advanced** — described in
`docs/UI.md`. They do not change the behavior of the engine, only how much it
shows.

## The four controls

| Control | Effect | Saved state |
|---|---|---|
| Start | re-evaluate and consume the feed (with `auto_start` it is already running) | `running` |
| Pause | stop evaluating; position and pending order are still alive | `paused` |
| Stop | engine stopped; same idea as pause, different state name | `stopped` |
| Emergency | cancels pending orders and blocks new entries | `paused` + `emergency` |

The emergency **does not** close an open position: that is decided by the
operator with "Close position". Blocking the exit along with the entry is how
you lose money because you cannot get out.

## Daily routine

1. `GET /api/health` and look at the top bar: session, data quality, mode.
2. If the quality says `degraded` or `stale`, check the feed before operating.
   Freshness is measured between ticks, not against the clock: a replay from
   yesterday is not "old", a stopped feed is.
3. Launch and read the strategy dashboard: phases, metrics and reason for blocking.
4. When closing: Stop. Open positions close themselves at the configured time
   if `close_at_session_end` is active.

## Paper gate (not the promotion)

The G5 promotion decides whether a strategy can start at full risk. The paper
gate answers another question: is the sample already enough to judge the paper
book? It is read without starting the server and without touching the database:

```pwsh
python -m server.paper --profile profiles/okx
python -m server.paper --profile profiles/okx --gate
python -m server.paper --profile profiles/okx --json
```

The gate requires **100 closed trades or 12 weeks**, profit factor > 1.10,
expectancy > 0.05 R, maximum drawdown ≤ 2.5% and worst day ≥ -1%. If at 12
weeks there are fewer than 100 trades, the status is `insufficient_sample`: it
is not approved just because you waited. `--gate` exits with code 1 while the
status is not `pass`, so it can be used in a scheduled task. It does not change
the risk or allow LIVE.

The report adds the open position (notional and times the capital), the average
and maximum cost in R, the basic points per side and the gate. The cost limit
comes from the profile `risk.max_cost_r`; if it is exceeded, the line marks it
as `EXCEEDED`. `--json` publishes the same data to `paper_gate`, `costs` and
`open_position`.

## Loop replay

With `feed.loop_sessions: true` (the demo profile has it active) the replay
starts the session again at the end: the candles are rebuilt and the history
keeps growing. That is why the demo shows repeated trades with the same time —
they are different passes of the same synthetic session, not duplicates. With
`loop_sessions: false` the engine ends at `stopped` and the operator decides
when to start again.

## Diagnosis

```powershell
python -m server.diagnostics --profile profiles/demo             # read only; uses its terminal.db
python -m server.funnel # evaluation funnel
python -m server.experiments                                     # experiment ledger
curl http://127.0.0.1:8765/api/stats # live statistics
```

| Symptom | Where to watch |
|---|---|
| Does not enter any trade | risk panel: `block_reason` and `block_count` |
| Chart is empty after changing instruments | the feed is rebuilt and the replay restarts; wait a few seconds |
| `quality: stale` | the feed stopped broadcasting; review provider or CSV |
| Console full of a single message | repeated rejections are grouped every 120 s on purpose |
| The verdict does not change | is correct: the strategy has no edge |

## Operational reset

```powershell
python -m server.reset --dry-run # what would be deleted
python -m server.reset --yes         # archive and clean
```

Archive the database to `backups/` before touching anything and leave `trades`,
`events`, `equity` and `kv` empty. Backtests are kept unless requested
otherwise (`POST /api/stats/reset` with `include_backtests: true`).

## Change strategy on the fly

```powershell
curl -X PUT http://127.0.0.1:8765/api/config -H "Content-Type: application/json" `
  -d '{"patch": {"strategy": {"id": "donchian", "params": {"channel": 20}}}}'
```

The plugin is rebuilt, the feed is remade and the replay restarts from the
beginning of the session. Invalid parameters return `422` and the engine keeps
the previous strategy: it never stays halfway.

## Backups

| What | Where | Frequency |
|---|---|---|
| Database | `profiles/<profile>/terminal.db` | daily |
| Settings | `profiles/<profile>/config.json` | when changing it |
| Experiment ledger | `reports/experiments.jsonl` | never deleted |
| Simulation reports | `reports/backtest/` | per run |

The ledger is append-only: it is the only proof of what was tested and with
what verdict. Losing it turns research history into opinions.

## Real Market (OKX, data only)

`profiles/okx` profile: BTC-USDT 1-minute candles from the OKX public API.
There are no keys and no broker: it is **paper** with real prices.

```pwsh
$env:EZUR_PROFILE_DIR = "profiles/okx"
python run.py
```

What the feed does:

| Step | Behavior |
|---|---|
| Backfill | Order 240 1m candles (4 hours) so the strategy has a real warmup |
| Poll | Every `feed.poll_interval_s` (5 s) requests the last candles and only emits the new ones |
| Aligned | Only issues a tick when **all** instruments have that candle |
| Failure | Count `failures`, save `last_error` and retry with a longer wait; quality goes to `stale` |
| Lock | None: `GET` runs in a thread (`asyncio.to_thread`), the websocket keeps publishing |

### Readiness: the first live candle decides

The backfill warms up indicators, but does not prove that the feed is
delivering data. `/api/ready` requires a post-start candle marked live by the
adapter:

- During the first **120 s** it returns `503` with `waiting_first_bar` and
  `startup.in_grace=true`. The watchdog does not count it as a failure.
- Once grace has passed without any live candle, it returns `503` with
  `feed_no_data` and a `message` that says how long it waited. The watchdog
  starts counting failures and restarts after three checks, like with an old
  feed.
- With the first live candle, the check returns to the normal freshness limit
  (`feed_stale` if the last candle is older than 30 min).

So a reboot is not declared operational just because the backfill brought
recent history; the feed must have delivered at least one new candle.

Why OKX and not Binance: Binance returns **451** and Bybit **403** by region
from this machine; OKX responds without a code. The adapter is generic: any
venue with REST candles enters through `server/market/` without touching the
engine.

Real limits to keep in mind: OKX allows 20 requests/2 s per IP for public
endpoints; with 2 instruments every 5 s, 4% is used. Do not set
`poll_interval_s` below 2 s without looking at the quota.

**What this profile does not show:** that the strategy wins. The reference is
an unvalidated moving-average cross and on 1m the costs eat the move. It is a
test bench with real prices, not a recommendation.

## Out-of-band alerts

If the bot runs at night or in another window, the screen does not warn. The
notifier writes the local file and, if there is a webhook, also delivers
through that channel; neither blocks the engine:

- **Local file, always**: each alert is added to `data/alerts.jsonl` as a JSON
  line and on Windows a floating system prompt appears. It uses no external
  service or credential and does not depend on the webhook answering.
- **Extra webhook, if there is a URL**: a POST with the same JSON to the
  configured URL. A webhook failure does not delete or block the local line.

`alerts.channel` only decides whether to add the webhook: `auto` and `webhook`
use it when there is a URL; `file` suppresses it even if a URL is configured.
The file path changes with `alerts.file_path` and the Windows prompt with
`alerts.desktop_toast`. The watchdog reads the same `alerts` block from the
profile and resolves `file_path` relative to the project root: a scheduled task
does not write alerts to another folder.

Each `warn` or `error` level event is delivered based on `min_level` (emergency
stop, stop loss, repeated rejection, delivery drop). In addition, these
operational notices are always sent, without depending on `min_level`:

- **Position opening and closing**, with symbol, side, units, price, stop,
  target, exit reason and net P&L.
- **Daily summary**, when the session changes (00:00 UTC in profile `okx`),
  with closed, winning and losing trades, P&L, equity, open position and the
  next step.
- **Feed transitions** (`category="feed"`): `degraded` and `stale` report once
  per change, and the return to `ok` warns of the recovery **only if the
  problem was reported**. A degraded baseline at boot does not generate a fake
  recovery warning. The same state is not repeated on each watchdog turn.
- **Rejection due to old data in the backfill**: a candle before the start
  still blocks and counts the signal, but it is logged as `info` and is not
  sent to the alert channel. A `stale_data` with a post-start candle does warn
  as `warn`.
- **Process watchdog** (`category="system"`): first failure of `/api/ready`,
  restart, recovery, crash after restart and possible crash loop. The watchdog
  uses the same local channel; if alerts are off, all that remains is
  `data/watchdog.log`.
- **Startup stops** (`category="system"`): if the engine does not start because
  of invalid configuration, unbalanced equity, blocked promotion or autostart
  failure, `/api/ready` publishes `startup_block` and the watchdog reports once
  with `engine stopped without restart`. It does not restart it: a reboot fixes
  none of those causes. If the profile is corrupt, the watchdog uses the local
  file `data/alerts.jsonl` as the emergency channel so the notice does not
  depend on broken configuration.

Openings/closings and the daily summary are turned off separately with
`alerts.position_events=false` and `alerts.daily_summary=false`. The summary is
marked per session, so a restart does not repeat it. A backfill that crosses
midnight can deliver candles out of order; the summary only appears when the
previous session has already closed, so a restart does not advance the session
in progress.

```pwsh
# Local channel: no URL or account needed
$env:EZUR_PROFILE_DIR = "profiles/okx"
python run.py

# Extra webhook: the local file keeps receiving with channel="auto"
$env:EZUR_ALERT_WEBHOOK_URL = "https://hooks.example.com/term"
```

Rules the notifier applies:

| Rule | Behavior |
|---|---|
| Channel | The local file always; `auto`/`webhook` add the webhook if there is a URL; `file` removes it |
| Local file | `data/alerts.jsonl`; one JSON line per alert, rotated to `.1` when it reaches 2 MB |
| Windows notice | One system balloon per alert with `desktop_toast=true`; if the system blocks it, the alert still stays in the file |
| Minimum level | `warn` by default; `error` to receive only serious alerts. Opens/closes and the daily summary are explicit and are not filtered |
| Positions | `position_events=true` by default: one warning on open and one on close |
| Daily summary | `daily_summary=true` by default: once per session, when moving to the next |
| Duplicates | The same message is sent once every 60 s; `system`/`feed` are exempt to avoid losing transitions |
| Queue | 256 alerts; if it fills, they are dropped and counted |
| Failures | 3 attempts with a longer wait; a partial delivery adds `failed` and the counter of the channel that failed, and leaves an event on the console |
| Lock | Never: sending happens in a separate thread |

Check that it works without waiting for a disaster:

```pwsh
curl -s http://127.0.0.1:8765/api/alerts
curl -s -X POST http://127.0.0.1:8765/api/alerts/test
Get-Content data/alerts.jsonl -Tail 3
```

`/api/alerts` must say `enabled:true`, `channel:"file"` or `"dual"` and the
file must end with the test alert (`category:"test"`). On Windows the balloon
also appears; if it does not, check Focus Assist, but the file line is proof
that the delivery happened.

### External dead-man

The notifier reports when an event happens. The dead-man warns when nothing
happens: if the machine, the network or the watchdog itself goes down, the
pings stop arriving and the external service alerts. It is not an uptime check
that comes in from outside; the watchdog makes an outgoing `GET`, without
opening ports.

The heartbeat is configured in the `alerts` block of the operating profile:

```json
"alerts": {
  "deadman_url": "https://hc-ping.com/<uuid-of-the-check>",
  "deadman_interval_s": 60
}
```

- `deadman_url` is the unique URL of the check. Empty or absent means off: no
  request is made.
- `deadman_interval_s` accepts 5 s to 24 h; 60 s is the recommended value. The
  external service must have a 1-minute period and a grace period longer than
  the 5 minutes of watchdog keepalive; 10 minutes avoids false positives while
  the keepalive relaunches the watchdog.
- It is independent of `alerts.enabled` and the webhook: you can have only the
  dead-man, with no local alerts.
- In a manual test you can use `EZUR_DEADMAN_URL` and
  `EZUR_DEADMAN_INTERVAL_S`, which take priority over the profile. For
  automatic start it is better to leave the URL in the profile: SYSTEM tasks do
  not inherit variables from the user's session.
- Changing these values requires restarting the watchdog; it reads them only
  once at start.

Sending is a `GET`; any `2xx` response counts as delivered. Failures are not
retried in a loop (the next heartbeat is the retry) and do not block the
watchdog. The first failure and recovery are left in `data/watchdog.log`; the
full URL is never logged. Healthchecks.io is a free and direct option, but any
dead-man endpoint that accepts a `GET` and alerts on silence will work.

## Losing streak: pause or stop

`no_trade_after_consecutive_losses` (N) blocks new entries when N consecutive
losses are reached. What happens next is decided by `loss_streak_cooldown_min`:

| Value | Behavior |
|---|---|
| `0` | blocking lasts until the next session (00:00 UTC in the profile) |
| `> 0` | the block lifts only after those minutes from the last exit; each new loss restarts the pause |

Profile `okx` uses `N=3` and 45 minutes: last night's series piled up 6 stops
in a row and with `0` the bot would have spent the rest of the day staring at
the wall. The interface phrase comes from the same data: if the pause exists,
it says how many minutes; if not, it says it lasts until the next session.

## Configure alerts from the interface

Settings → Advanced → **External Alerts**: Enable, optional URL and minimum
level. With an empty URL only the local file is used; when you type a URL it
also delivers by webhook, without stopping the file write. On save, the server
rebuilds the notifier live: no restart needed. The **Send test alert** button
delivers a real alert and says if it reached some channel or if the delivery
was partial; a "queued" is not a test.

The URL can also be set with `EZUR_ALERT_WEBHOOK_URL`, which takes priority
over the file. Without a URL there is nothing to configure: the `okx` profile
already leaves alerts active on the local channel.

The dead-man is not edited from that card: it goes in `alerts.deadman_url` of
the profile, because the watchdog sends it, not the web server.

## Environment variables

The prefix is `EZUR_`. The old `TERMINAL_*` names still work so previous
scripts do not break; if both are defined, `EZUR_*` wins.

| Variable | What for |
|---|---|
| `EZUR_PROFILE_DIR` | Folder with `config.json` and `terminal.db` (profile) |
| `EZUR_CONFIG_PATH` / `EZUR_DB_PATH` | Loose paths, when no profile is used |
| `EZUR_HOST` / `EZUR_PORT` | Where `run.py` listens (default `127.0.0.1:8765`) |
| `EZUR_OPEN` | `1` opens the browser on startup |
| `EZUR_EXPERIMENT_LEDGER` | Experiment JSONL ledger path |
| `EZUR_ALERT_WEBHOOK_URL` | Alert webhook; setting it already turns alerts on |
| `EZUR_DEADMAN_URL` / `EZUR_DEADMAN_INTERVAL_S` | Dead-man heartbeat URL and period; they win over the profile |

## What it does not do

- It does not send orders to a broker: there is no adapter and LIVE is blocked by design.
- It does not promise profit. The G5 gate rejects anything without positive
  expectancy, and today it rejects all three included strategies.
- It does not auto-adjust parameters: any change is explicit and is recorded.
