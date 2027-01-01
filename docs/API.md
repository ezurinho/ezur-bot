# API

> The engine starts only when `config.auto_start` is `true` (default). With
> `false`, `POST /api/bot/start` is the only path to `running`.

Base: `http://127.0.0.1:8765/api`. No authentication: the terminal is local and
a single operator. All bodies are JSON.

## Status

| Method | Route | Returns |
|---|---|---|
| GET | `/health` | `{status, version}` and, if there is a engine, `engine` with status, mode, feed, age of the last candle and session |
| GET | `/ready` | operational readiness; `200` alone with a recent live candle |
| GET | `/status` | full snapshot of the v1 contract |
| GET | `/validation` | gate verdict + detail per gate |
| GET | `/holdout/status` | state derived from the holdout ledger; does not authorize or consume |

`/api/ready` returns `503` as long as the engine is not `running`, the
heartbeat or the feed has not delivered a **living candle**. The initial backfill does not
note: during the first `120 s` boot the response is
`waiting_first_bar` and the watchdog does not restart the process. Grace passed,
absence is declared `feed_no_data`, with an explicit `message` that also uses
the watchdog alert. The payload includes `startup` with `in_grace`,
`remaining_s` and `first_live_bar`, in addition to `limits_s`.

If the autostart refuses to operate, the payload adds `startup_block` with
`code` and `message`, and the ratio `startup_blocked`. The codes are
`config_invalid`, `equity_mismatch`, `promotion_blocked` and
`auto_start_failed`. The watchdog treats these cases as a deliberate stop:
warns once and **does not restart** the process.

## Engine

| Method | Route | Effect |
|---|---|---|
| POST | `/bot/start` | starts the engine and replays the feed; if the saved account does not match the trade book, rebuilds it from the book first and starts again |
| POST | `/bot/pause` | stops evaluating, maintains position and status |
| POST | `/bot/stop` | stops the engine |
| POST | `/emergency` | persistent emergency stop |
| DELETE | `/emergency` | turns the emergency off |
| POST | `/equity/rebuild` | rebuilds the saved account from the trade book and starts the bot again if it was blocked |

`POST /api/bot/{action}` with an unknown action returns `404`.

`POST /api/equity/rebuild` keeps a copy of the database in `backups/` first, then rewrites the curve, the saved state and the derived `pnl_net` from the closed trades. A clean account is left untouched. It returns `{rebuilt, ok, started, backup, issues, equity, error}`; when the book cannot be read it answers `ok: false` with the reason in `error` and writes nothing. At boot the app runs the same repair before the engine starts, so a mismatched account no longer blocks the start.

## Position and orders

| Method | Route | Effect |
|---|---|---|
| GET | `/orders` | known orders with their status and brackets (every coin of the portfolio) |
| POST | `/position/close` | closes the market with the last known price (every open coin of the portfolio); returns `{closed: false}` when nothing was open, else `{closed: true, closed_count}` |
| POST | `/orders/cancel` | cancel pending orders (every coin of the portfolio); returns `{cancelled, count}` |

Closing position during an emergency is allowed by design: stop
blocks entries, not exits.

`GET /api/status` (and the WebSocket snapshot) carries `positions` (one row per open coin: `symbol`, `side`, `units`, `entry_price`, `stop_price`, `target_price`, `opened_ts`, `unrealized`, `r_open`, `breakeven`, `trailing`) and `portfolio` (`enabled`, `symbols`, `selection`, `active_symbols`, `rebalance_date`, `open_positions`, `max_concurrent`, `open_risk`, `max_open_risk_pct`, `unrealized`, `members[]` with `symbol`, `status`, `has_position`, `has_pending`, `side`, `units`, `open_risk`, `unrealized`, `last_price`, `block_reason`, `selected`). When `portfolio.selection` is `walk_forward`, the engine reads `data/okx/walk_forward.json` and applies the coin list for the year at each January rebalance from closed trades only (`min_trades`, `min_pf`, `max_dd_pct`): a coin outside the list keeps managing an open trade but does not open a new one (rejection code `not_selected`). `portfolio.core_symbols` (default empty) are always in the list, even when they do not pass the bar; the shipped profile uses the core coins BTC, ETH, SOL and XRP. `position` stays the first open position for older clients. When `portfolio.enabled` is true and the profile has more than one coin, the engine runs one strategy per coin on one shared account: shared equity, day stats, open risk and open trade count; `max_concurrent` caps the open trades of the whole portfolio and `max_open_risk_pct` caps the total open risk. `max_correlation` (default 0, off) rejects a new trade when an open trade in the same direction moves with this coin: the engine compares the last 90 daily returns of the two coins and the gate returns `correlation` (gate `correlation`, message "another open trade in the same direction moves with this coin") when the correlation is above the limit. Open risk is the money at risk to the stop: a stop that trails past the entry locks profit and adds no open risk. The snapshot also carries `goal` (`target_per_year`, `start_capital`, `avg_year`, `capital_for_target`, `closed_dd_pct`, `marked_dd_pct`, `profit_factor`, `win_rate`, `trades`, `years`, `losing_years`, `rule`, `construction`, `brake`), the static numbers of the 24,000 a year goal card from the round 0.2.91 report (`server/goal.py`), and `paper_goal` (`start`, `target_trades`, `target_pf`, `trades`, `wins`, `losses`, `flat`, `gross_profit`, `gross_loss`, `profit_factor`, `has_losses`, `has_wins`, `win_rate`, `avg_r`, `avg_win`, `avg_loss`, `payoff_ratio`, `breakeven_win_rate`, `beats_breakeven`, `expectancy`, `net`, `max_drawdown`, `max_drawdown_days`, `drawdown_days`, `longest_loss_streak`, `longest_loss_streak_pnl`, `longest_win_streak`, `longest_win_streak_pnl`, `recovery_factor`, `r_histogram`, `pf_without_best`, `pf_without_top3`, `net_without_best`, `net_without_top3`, `cumulative_pf`, `r_std`, `t_stat`, `t_trades_needed`, `trades_per_day`, `eta_days`, `eta_date`, `avg_hold_hours`, `avg_win_hold_hours`, `avg_loss_hold_hours`, `days`, `trades_to_go`, `progress_pct`, `on_track`, `reached`, `status`), the paper forward test from `server/paper_goal.py`: closed paper trades since `2026-12-23T00:00:00+00:00`, goal 40 trades with a profit factor above 1.335 (`profit_factor` is null while there is no losing trade; `status` is `empty`, `below`, `on_track` or `passed`; `payoff_ratio` is `avg_win / avg_loss`, `breakeven_win_rate` is `avg_loss / (avg_win + avg_loss)` and `beats_breakeven` tells whether the real win rate is above it, both null without wins or losses; `expectancy` is the net money per closed trade; the hold hours come from `opened_ts` and `closed_ts` and are null when no row has a usable pair; `max_drawdown_days` is the longest time from the trade that took the curve under the high until the trade that got it back to the high (or until now), and `drawdown_days` is the wait right now while the money is still under the high, both in days and 0 while the money is at a high; `longest_loss_streak` and `longest_loss_streak_pnl` are the longest run of losing trades in a row and the money lost in it (the most negative run when two tie), `longest_win_streak` and `longest_win_streak_pnl` are the same for wins, a flat trade breaks both runs, and `recovery_factor` is `net / max_drawdown`, null while the money never fell; `r_histogram` is the shape of the test in R: five buckets (`under_-1`, `m1_to_0`, `0_to_1`, `1_to_2`, `over_2`) with `key`, `label` and `count`, rows without a usable `r_multiple` left out; `pf_without_best` and `pf_without_top3` are the profit factor after removing the best trade and the 3 best trades (null when no losing trade is left or no trade is left), `net_without_best` and `net_without_top3` are the net money of the same remaining trades, and `cumulative_pf` is the profit factor after each closed trade in close order (`trade` and `pf`, null before the first loss); `r_std` is the sample standard deviation of the trade R multiples (null under two trades with an R), `t_stat` is `avg_r` divided by its standard error `r_std / sqrt(n)` (null without a spread) and `t_trades_needed` is the total number of trades needed for `t_stat` to reach 2.0 at this average and spread (null once the line is reached, without a positive average or without a spread); `trades_per_day` is the closed trades divided by the days since the start, `eta_days` is the days left at that pace and `eta_date` is the UTC date the test closes at that pace, all null without trades or elapsed time and `eta_days` and `eta_date` null once the test is full). The snapshot also carries `paper_events`: the newest paper opens and closes, newest first, up to 8 rows (`kind` `opened` or `closed`, `ts`, `symbol`, `side`, `units`, `price`, `stop_price`, `target_price`, `pnl_net`, `r_multiple`, `exit_reason`); the home log and the in-app toasts read it. The soft drawdown brake (`risk.soft_brakes`, `risk.max_drawdown_pct`, `risk.soft_brake_floor`, `risk.soft_brake_halt_multiple`) scales the risk budget from full size at half the limit down to the floor at the limit and blocks new trades past `limit x halt_multiple` of drawdown from the peak closed equity; `server/portfolio.py` `replay()` models the same brake with `drawdown_limit_pct`, `drawdown_floor` and `drawdown_halt_multiple` and counts the halted trades in `skipped.drawdown`.

## Configuration

| Method | Route | Effect |
|---|---|---|
| GET | `/config` | validated live configuration |
| PUT | `/config` | applies a partial patch; `422` if invalid |
| POST | `/config/reset` | returns to the defaults |
| GET | `/strategy/schema` | strategy list + plugin parameter scheme |

`risk.min_reward_risk` (default `0`, off) rejects a signal whose target pays less than that many times the stop distance: `reward_too_small`, gate `reward to risk`, with the limit and the measured ratio. A signal without a target passes the gate. The value travels in `risk.limits.min_reward_risk`.

`GET /api/risk/auto` returns the auto risk preset for the closed history (nothing is saved). `POST /api/risk/auto` applies it as a normal risk patch and returns `{"preset": ..., "config": ...}`.

Position sizing lives in `risk`: `sizing` is `fixed_fractional` (default), `vol_target` or `kelly`. `vol_target` scales the risk budget by `clamp(target_vol_annual / realized 30-day volatility, 0.25, 2.0)` (`target_vol_annual` default 0.30, `vol_lookback_days` default 30). `kelly` uses the closed R multiples: budget = equity x `kelly_fraction` x full Kelly percent, falls back to fixed risk until `kelly_min_trades` (default 20) closed trades, and rejects a signal with `kelly_no_edge` when the edge is zero or negative. `short_risk_factor` (default 1.0, above 0 and at most 2) scales the risk on short trades and `max_gross_leverage` (default 0, off) caps the total notional at that multiple of equity. The decision message names the sizing mode that set the budget.

`PUT /config` accepts `{"patch": {"risk": {"max_trades_per_day": 4}}}`. Changing
`strategy.id` rebuilds the plugin hot; invalid parameters for that plugin
return `422` and the engine continues with the previous strategy. Changing an
instrument rebuilds the feed and restarts the replay so the new symbol has
data; the candle history in memory is discarded.

## History

| Method | Route | Parameters |
|---|---|---|
| GET | `/trades` | `limit`, `offset`, `mode`, `side`, `start`, `end` |
| GET | `/trades/export.csv` | same filters as `/trades` |
| GET | `/trades/{trade_id}/replay` | `padding` (0..20, default 3): candles around one closed trade, bar by bar, with the move in R at each bar; `404` for an unknown trade |
| GET | `/events` | `limit`, `level` |
| GET | `/stats` | — |
| GET | `/stats/reset/preview` | — |
| POST | `/stats/reset` | `{include_backtests: bool}` |

`/stats` returns `closed`, `by_hour`, `by_weekday`, `by_month`, `by_side`,
`by_day`, `hold_buckets`, `equity`, `equity_marks` and `year`. `hold_buckets` are six fixed
holding-time bands with count, win rate, net result and expectancy. `equity` are the audited closures;
`equity_marks` are intraday brands and travel as a separate series, without joining the
curve. `year` is this year's closed trades: `year`, `trades`, `pnl_net`, `start_equity`, `return_pct`, `wins` and `losses`. Breakdowns use the session time zone, and `closed` includes
`r_median` and `r_distribution` with fixed R buckets.

## Journal

| Method | Route | Parameters | Effect |
|---|---|---|---|
| GET | `/journal` | — | saved note and tags per trade id |
| GET | `/journal/{trade_id}` | — | one entry (`404` when the trade has no entry) |
| PUT | `/journal/{trade_id}` | `{note, tags}` | saves a note (up to 600 chars) and up to 5 lowercase tags; an empty note and empty tags remove the entry |
| DELETE | `/journal/{trade_id}` | — | removes the entry |
| POST | `/journal/tags/rename` | `{from, to}` | renames or merges one tag across every saved entry: both names are trimmed, lowercased and at most 24 characters; renaming into a tag the entry already carries leaves one copy; returns `{from, to, updated}`; `422` for an empty, too-long or unchanged name |
| GET | `/journal/insights` | `start`, `end` | per-tag groups plus `untagged`: trades, wins, losses, win rate, net result, average R and expectancy; `journaled` counts the trades with a saved entry |
| GET | `/journal/digest` | `start`, `end` | notes and results by UTC close day and by week (Monday to Sunday): `entries`, `days`, `weeks`, `totals` and `tags`; days and weeks are newest first |
| GET | `/journal/export.md` | `start`, `end` | markdown journal with the tag summary and each trade note and tags |
| GET | `/stats/calendar` | `month=YYYY-MM` | daily `trades`, `wins`, `losses`, `net_pnl` for every UTC close day in the month |
| GET | `/stats/month-review` | `month=YYYY-MM` | month summary: `trades`, `measured`, `wins`, `losses`, `flats`, `win_rate`, `profit_factor`, `net_pnl`, `gross_win`, `gross_loss`, `avg_r`, `expectancy`, `best_day`, `worst_day`, `top_exit_reason`, `best_tag`, `worst_tag`, `change` (deltas against the previous month: `trades`, `measured`, `net_pnl`, `win_rate`, `avg_r`, `expectancy`; `null` when either month has nothing measured) and `previous` (the month before, same summary keys); `422` on a malformed month |
| GET | `/stats/month-review.md` | `month=YYYY-MM` | the same month review as plain markdown, with a `Change vs previous:` line |
| GET | `/stats/monte-carlo` | `runs`, `horizon`, `seed`, `ruin_pct`, `lot_size`, `block` | bootstrap over the closed history with replacement: `rows`, `trades`, `measured`, `unmeasured`, `runs`, `horizon`, `seed`, `initial_capital`, `ruin_pct`, `small_sample`, `final_net` (p05/p25/p50/p75/p95), `drawdown_pct` (p50/p95/worst), `loss_probability`, `ruin_probability` (`null` without capital), `note`, `method` (`bootstrap` or `stationary-block-bootstrap`), `block` and `lot_rounding`; same seed and history give the same numbers; `runs` 1..5000, `horizon` 1..1000, `seed` 0..2^31-1, `ruin_pct` > 0 and <= 100, `lot_size` 1..1000000 (default: the primary instrument's lot), `block` 1..100 (default 1), `422` otherwise |
| — | `lot_rounding` block of `/stats/monte-carlo` | — | Integer-lot replay: `lot_size`, `active` (the lot floored or skipped at least one trade), `rounded_trades`, `skipped_trades`, `unscalable_trades` (rows with no usable size, kept as recorded), `skipped_draw_pct` (share of draws that land on a skipped trade), `mean_final_unrounded`, `mean_final_rounded`, `mean_final_delta`, `final_net_rounded` (p05..p95), `drawdown_pct_rounded` (p50/p95/worst), `loss_probability_rounded`, `ruin_probability_rounded` and `note`. Both paths use the same draws for a given seed. `block` above 1 replays runs of consecutive closes sorted by `closed_ts` then `id`, so the order the store returns does not matter. |
| GET | `/stats/walk-forward` | `windows`, `days`, `bars`, `strategy`, `grid` | deterministic walk-forward lab over synthetic development windows: `schema` (`ezur-bot.walk-forward.v1`), `request`, `strategy`, `windows` (`window`, `days`, `first_day`, `last_day`), `combinations` (each with `params`, `windows`, `trades`, `mean_expectancy_r`, `worst_window_pnl`, `consistency` and per-window `runs` with trades, expectancy, profit factor, net, drawdown, verdict and dates), `ranking` (parameter dictionaries best-first) and `note`; `experiments` is always empty; `windows` 2..6, `days` 1..20, `bars` 30..390, default `reference` and empty grid; `422` for a malformed grid, unknown strategy, more than 12 combinations or out-of-range values |
| GET | `/stats/streaks` | — | current run (`kind`, `count`, `started_ts`), `longest_win` and `longest_loss` with their dates, and `after_loss` / `after_two_losses` / `after_win` (`trades`, `wins`, `win_rate`; `null` when the sample is empty), plus `trades`, `measured`, `flats`, `unmeasured`, `first_ts` and `last_ts`; rows are read oldest first by `closed_ts` then `id` |
| GET | `/stats/summary.csv` | `start`, `end` | one CSV with `section,key,trades,measured,wins,losses,flats,win_rate,profit_factor,net_pnl,gross_win,gross_loss,avg_r,expectancy` for `overall`, `side`, `weekday`, `hour`, `month`, `hold` and `tag` groups cut by the UTC prefix of `closed_ts`; a missing ratio is an empty cell; `422` when `start` is after `end` |

## Data and backtesting

| Method | Route | Effect |
|---|---|---|
| GET | `/datasets` | CSV available in data directory |
| POST | `/data/validate` | validates alignment, gaps and symbols; rejects the holdout section |
| POST | `/backtest/run` | run a backtest, save result and record experiment; `stress` shares a single holdout permission |
| GET | `/backtest/runs` | listing with cursor (`has_more`, `next_cursor`) |
| GET | `/backtest/annual` | last saved annual backtest for this profile, or `{available: false}` |
| POST | `/backtest/annual` | run the saved profile over the bundled swap 4h history, year by year; optional `{dataset_path}`; stops at the sealed holdout date |

### reproducible backtest export

`python -m server.backtest --dataset data.csv --strategy reference --reproducible-out run.json`
writes a canonical JSON export: keys are sorted, whitespace is fixed and the
machine-specific dataset path is removed (the content hash stays in
`dataset_id`). The same dataset bytes and flags give byte-identical files and
the same `export_sha256`; copying or renaming the CSV does not change it. To
verify a file, remove `export_sha256` and hash the JSON dumped with sorted keys,
`separators=(",", ":")`, `ensure_ascii=false` and `default=str` with SHA-256.
| GET | `/experiments` | experiment ledger + summary per verdict |
| GET | `/funnel` | Evaluation Funnel: Stages, Survival Rate and Breakdown |

`POST /backtest/run` returns `run_id`, `metrics`, `trades`, `dataset_id`,
`verdict`, `validation` (full gate report) and `experiment_id`.

`POST /api/backtest/annual` runs the saved profile over `data/okx/{primary}_4h.csv` when the profile primary coin has a bundled file (else `data/okx/BTC-USDT-SWAP_4h.csv`), or the `dataset_path` given, with the window ending at 2026-12-01, so the sealed holdout stays untouched. It returns `available`, `primary`, `dataset`, `window`, `strategy`, `initial_capital`, `risk_per_trade_pct`, `breakeven_at_r`, `fee_taker_bps`, `metrics`, `years` (one row per year with `trades`, `win_rate`, `profit_factor`, `pnl_net`, `return_pct`, `max_drawdown`, `max_drawdown_pct`, `fees`, `start_equity`, `end_equity`), `total`, `average` (`years`, `trades`, `win_rate`, `profit_factor`, `pnl_net`, `return_pct`, `cagr_pct`), `best_year`, `worst_year`, `losing_years` and `monte_carlo` (`runs`, `trades_per_year`, `risk_pct`, `seed`, `return_pct` p5/p25/median/p75/p95, `max_drawdown_pct` median/p95, `chance_losing_year`, `chance_drawdown_over_20`, `chance_ruin`, `ruin_pct`; 2,000 draws of one year from the closed trades' return on equity). The report is saved as `annual-backtest.json` next to the profile config; `GET` returns it without running again. A missing dataset answers `404`; an invalid one answers `422`. From the terminal, `python -m server.annual` prints the same table for the saved profile and the bundled swap 4h history (flags: `--dataset`, `--config`, `--to`, `--json`).

By default (`"stress": true`) it re-runs the backtest two more times to measure
G8 (costs ×2) and G2 (determinism). With `"save": true` save the result.

If the requested leg overlaps the holdout, `EZUR_HOLDOUT_UNSEAL=1` is required,
a valid pre-registration and a reproducible seal. The run opens a single permit
and consumes it when finished; the second run returns `409` with `code`
`HO-005`. The response includes `holdout` with the attestation and
`diagnostics.holdout`. Comparing holdout strategies is always rejected
with `HO-009`, and `/data/validate` does not return the sealed section.

## Chart

| Method | Route | Parameters |
|---|---|---|
| GET | `/chart/history` | `tf` in `1m,5m,15m,30m`, `limit`, `symbol` (optional, defaults to the primary) |

## Real time

`WS /api/ws`

- When connected, it sends an immediate `{"type": "snapshot", ...}`.
- Then it forwards each snapshot emitted by the engine.
- One queue per customer: a slow customer does not block the engine or the others.

## Alerts

`GET /api/alerts` — state of the out-of-band notifier.

```json
{"enabled": true, "channel": "dual", "min_level": "warn",
 "local_configured": true, "url_configured": true,
 "dedupe_window_s": 60.0, "queued": 1, "sent": 1, "failed": 0,
 "local_sent": 1, "local_failed": 0, "webhook_sent": 1,
 "webhook_failed": 0, "dropped": 0, "deduped": 0, "filtered": 12}
```

Off returns `{"enabled": false, "reason": "alerts are disabled: ...",
"config_enabled": false}`: shutdown is not an error, but the reason is explicit.
Telegram (`alerts.telegram_bot_token` + `alerts.telegram_chat_id`) and Discord
(`alerts.discord_webhook_url`) add two channels; the environment variables
`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` and `DISCORD_WEBHOOK_URL` (or with the
`EZUR_` prefix) also work and enable alerts on their own. The snapshot adds
`telegram_configured`, `discord_configured`, `channels` and the counters
`telegram_sent`/`telegram_failed`/`discord_sent`/`discord_failed`.
With active alerts the local file always receives the alert; if there is webhook,
It is also delivered to that destination. `sent` counts the alert if it reached at least one
channel and `failed` if at least one failed; both can go up in one delivery
partial, and `local_failed`/`webhook_failed` tell which one failed. The transitions
`system` and `feed` do not go through the duplicate window: the same text after a
recovery is delivered again.

`alerts.daily_summary` (default true) sends one daily summary per session with the closed trades, wins, losses, P&L, best and worst trade, the open position, the equity and the paper goal line (`paper goal 12/40 trades, PF 1.80`); its category is `daily` and its `meta` carries `session`, `trades`, `wins`, `losses`, `pnl`, `best`, `worst`, `equity`, `paper_goal` and `position`.
`alerts.weekly_summary` (default true) sends one weekly report per ISO week
(`weekly_summary:<year-Wxx>` key) with the closed trades, wins, losses, P&L,
best and worst trade, the week's fees and funding (only when they are not
zero: `, fees 2.50`, `, funding -0.50`), the year so far and the equity. The
weekly report fires when a new session opens in a new ISO week and once at
boot for the last finished week (`_catch_up_weekly_summary`); its category is
`weekly` and its `meta` carries `week`, `start`, `end`, `trades`, `wins`,
`losses`, `pnl`, `best`, `worst`, `fees`, `funding`, `year_pnl`, `equity` and
`paper_goal`; the message ends with the paper goal line
(`paper goal 12/40 trades, PF 1.80`).

`alerts.paper_goal` (default true) sends one alert in the `goal` category when
the paper forward test ends either way. Passed: 40 closed paper trades since
`2026-12-23T00:00:00+00:00` with a profit factor above 1.335. The message is
`Paper goal reached: 40 trades closed, profit factor 1.52 (target above 1.335).`
(level `info`); the `meta` carries `trades`, `target_trades`, `profit_factor`,
`target_pf`, `win_rate`, `avg_r`, `net`, `max_drawdown`, `start` and `reached`
(`true`). Below target: 40 trades closed and the profit factor is still under
1.335. The message is `Paper test finished below target: 40 trades closed,
profit factor 0.33 (target above 1.335).` (level `warn`; `no winning trade yet`
while every trade is flat); `reached` is `false`. The engine saves the
`paper_goal_reached` or `paper_goal_failed` key so each alert never repeats, and
checks once at start in case the last trade closed while the app was off. A
failed test that later climbs above target after more trades still sends the
passed alert once.


## Live (OKX)

The engine is paper by default. `run.py --live` (or `EZUR_MODE=live`) starts it
with the OKX private adapter; it refuses to start unless `live.broker = "okx"`,
`live.live_enabled`, `live.live_confirmation` and `live.adapter_implemented`
are set and the keys are in `OKX_API_KEY`, `OKX_SECRET_KEY` and
`OKX_PASSPHRASE`. `live.dry_run` is `true` by default: orders are written to
`data/live_orders.jsonl` and never sent until it is turned off.

| Method | Route | What does it do |
|---|---|---|
| GET | `/api/live/status` | mode, broker, environment, `can_start`, `live_enabled`, `adapter_implemented`, `confirmation_set`, `dry_run`, `keys_present`, `kill_switch`, `kill_switch_file`, `limits` (max order notional, max position notional, max daily loss, max orders per day, allowed symbols, leverage, margin mode, attach TP/SL), the broker `status` (`orders_today`, `realized_today`, `position_notional`, `pending_orders`, `reconciled`, `reconciled_at`, `last_error`, `limits`), `funding` (`rate_bps_8h`, `next_utc`, `filter_bps_8h`, `source`, `file`; `null` when the coin has no funding file) and `recent_orders` (the last ten lines of the live audit log, newest first) |
| POST | `/api/live/kill` | turns the kill switch on: writes the kill switch file; no live order is sent while it exists |
| DELETE | `/api/live/kill` | turns the kill switch off: removes the kill switch file |
| POST | `/api/live/arm` | body `{"confirm": true}`: turns real money on. Checks the OKX keys (`live.api_key_env`, `live.secret_key_env`, `live.passphrase_env`, `EZUR_` prefix) and the kill switch file; if something is missing it returns `{armed: false, missing: [...], restarting: false, mode}` and writes nothing. Otherwise it writes `auto_start: true` and `live` (`broker: "okx"`, `adapter_implemented: true`, `live_enabled: true`, `live_confirmation: "real money on"`, `dry_run: false`) into the profile, sets `EZUR_MODE=live` and asks the supervisor to restart; returns `{armed: true, missing: [], restarting, written, mode}` |
| POST | `/api/live/disarm` | turns real money off: writes `live_enabled: false` and `dry_run: true` into the profile, sets `EZUR_MODE=paper` and asks the supervisor to restart; returns `{armed: false, restarting, written, mode}` |

The Simple home **Real money** card calls these two routes. The app re-reads the mode from the environment at start, so the restart lands in the right mode; the safety limits and the kill switch stay in front of every order.

## Errors

| Code | When |
|---|---|
| `404` | non-existent engine action or strategy |
| `409` | startup refused (emergency active, LIVE without adapter) or holdout sealed/consumed |
| `422` | payload or invalid configuration |

## Lab

| Method | Route | What does it do |
|---|---|---|
| GET | `/api/datasets` | available CSV files (`data/` or `EZUR_DATA_DIR`) |
| GET | `/api/backtest/strategies` | plugins with default version and parameters |
| POST | `/api/backtest/run` | a run; `stress` measures G8 and G2 with two extra runs |
| POST | `/api/backtest/compare` | same dataset, N strategies, one verdict per row; never about holdout |
| GET | `/api/backtest/runs` | last saved runs (summary, not the entire payload) |
| GET | `/api/backtest/annual` | last saved annual report (`available: false` when missing) |
| POST | `/api/backtest/annual` | runs the annual report and saves it next to the profile config |
| POST | `/api/alerts/test` | delivers an alert and responds `sent` or the reason |
| GET | `/api/presets` | twelve measured presets (conservative, trailing, balanced, aggressive, vol_target, eth, sol, xrp, etc, near, fil, dca) with their numbers, losing years, capital for 24,000 USDT a year and the config patch |
| POST | `/api/presets/apply` | body `{"id": "balanced"}`; applies the preset through the validated config path and returns `{preset, config}`; unknown id is `404` |
| GET | `/api/portfolio` | measured portfolio replay from the round 0.2.76 report: `available`, `window` (`start`, `end`, `holdout`), `start_capital`, `target_per_year`, `note`, `variants[]` (id, name, summary, slots, risk_pct, trades, profit_factor, pnl_net, avg_year, cagr_pct, max_drawdown_pct, peak_drawdown_pct, losing_years, capital_for_24k), `passing` (coin symbols), `coins[]` (symbol, trades, win_rate, profit_factor, pnl_net, max_drawdown_pct, avg_year, cagr_pct, losing_years) and `walk_forward_coins` (`rows[]` with year, passing, trades, pnl, profit_factor, start_equity, end_equity; `total_pnl`, `end_equity`, `return_pct`, `years`, `cagr_pct`); read-only, nothing is saved |

`run_id` identifies **the execution** (uuid), `dataset_id` is the hash of the CSV and
`config_hash` the one with the effective settings. `run_group` groups comparisons.

## Dashboard panels (0.1.82)

| Method | Route | What does it do |
|---|---|---|
| GET | `/api/strategies/comparison` | Read-only comparison of every installed strategy on the seed dataset `data/BTC_1m.csv`: dataset name/id/rows/note, active strategy and rows with strategy_id, active, trades, metrics (win_rate, profit_factor, expectancy_r, max_drawdown, pnl_net, ...), gate verdict, failed/not_measured gates and an equity sparkline. Cached by dataset path, size/mtime, config fingerprint and strategy list; nothing is saved to the ledger. |
| GET | `/api/dashboard/alerts` | Plain-language system faults: `status` (ok/attention/critical), `summary`, `checked_at`, `alerts[]` (id, severity, title, detail, value, acked) and `checks` (engine_status, ready, feed status and age, recent_errors, drawdown_pct, notifier counters). Also records the alert history and returns the newest 10 entries as `history[]` (id, severity, title, detail, first_seen, last_seen, resolved_at, acked_at, count). A paused or stopped engine raises no alert. |
| POST | `/api/dashboard/alerts/ack` | Acknowledge open alert(s): body `{"id": "drawdown"}` or `{}`/no id for all open entries. Returns `{acked, id, acked_at}`; the alert stays active and visible, only the history entry gets `acked_at`. `id` longer than 80 chars is a `422`. |
| GET | `/api/strategies/comparison/export?format=csv\|json` | Download the strategy comparison as CSV (same columns as the card: strategy_id, active, trades, win_rate_pct, expectancy_r, max_drawdown, pnl_net, verdict, failed_gates) or canonical JSON (`format: ezur-bot.strategy-comparison.v1`, sorted keys, fixed separators). Invalid format is `422`; missing dataset is `503`. |
| GET | `/api/dashboard/risk` | Read-only risk and drawdown panel: `status` (ok/attention/critical), `equity`, `peak_equity`, `current_drawdown_pct`, `max_drawdown_pct`, `max_drawdown_usd`, `recovery_pct` (gain needed from latest equity to regain the peak), `underwater` (boolean), `worst_periods[]` (up to three peak-to-trough episodes: depth_pct, peak_equity, trough_equity, peak_ts, trough_ts, recovered, duration_s, recovery_s; computed inside the selected window), `curve[]` (ts, equity, peak, drawdown_pct; up to 64 sampled points), `risk` (open_risk, daily_pnl, daily_trades, daily_loss_limit/used/pct, risk_per_trade_pct, max_daily_loss_pct, max_trades_per_day, max_drawdown_limit_pct, initial_capital, consecutive_losses) and `auto_preset` with its reasons. Uses the closed equity curve plus current state; nothing is saved or ordered. |



## Dashboard panels (0.1.83)

- `GET /api/dashboard/risk?window=24h|7d|all` (default `all`): same risk payload plus `window`, `windows`, `range_start`; the curve, peak and max drawdown are recomputed inside the selected window. Invalid window returns 422.
- `GET /api/dashboard/risk/export?format=csv|json&window=24h|7d|all`: downloads the curve (`ts,equity,peak,drawdown_pct`) or canonical JSON `ezur-bot.risk-drawdown.v1`. Read-only, local origin guard applies.
- `POST /api/dashboard/alerts/thresholds` with `{"drawdown_alert_pct": 5, "drawdown_critical_pct": 10}`: validates `0 < alert <= 50`, `0 < critical <= 100`, `critical > alert` (400 with the reason otherwise), persists in the store kv and returns `{"saved": true, "thresholds": {...}}`. `GET /api/dashboard/alerts` returns `thresholds` and uses them for the drawdown alert severity; `GET /api/dashboard/risk` uses them for `status` and the displayed alert percentage.

## Brain, panic and autostart (0.1.89)

- `GET /api/brain` -> `{decision: {sentence, tone, action, reasons, panic, bucket}, panic, manual_panic, today: {trades, wins, losses, pnl, sentence, day}, preset, risk_now, stats, paper_goal}`. `decision.sentence` is the one-line answer to "what is the bot doing and why".
- `GET /api/paper-goal` -> the paper forward test block (`start`, `target_trades`, `target_pf`, `trades`, `wins`, `losses`, `flat`, `gross_profit`, `gross_loss`, `profit_factor`, `has_losses`, `has_wins`, `win_rate`, `avg_r`, `avg_win`, `avg_loss`, `payoff_ratio`, `breakeven_win_rate`, `beats_breakeven`, `expectancy`, `net`, `max_drawdown`, `max_drawdown_days`, `drawdown_days`, `longest_loss_streak`, `longest_loss_streak_pnl`, `longest_win_streak`, `longest_win_streak_pnl`, `recovery_factor`, `r_histogram`, `pf_without_best`, `pf_without_top3`, `net_without_best`, `net_without_top3`, `cumulative_pf`, `r_std`, `t_stat`, `t_trades_needed`, `trades_per_day`, `eta_days`, `eta_date`, `avg_hold_hours`, `avg_win_hold_hours`, `avg_loss_hold_hours`, `days`, `trades_to_go`, `progress_pct`, `on_track`, `reached`, `status`): closed paper trades since `2026-12-23T00:00:00+00:00`, goal 40 trades with a profit factor above 1.335. The block also carries `pf_without_best`, `pf_without_top3`, `net_without_best`, `net_without_top3` and `cumulative_pf` (profit dependence: what the profit factor and the net become without the best trade and without the 3 best trades, and the profit factor after each trade), `r_std`, `t_stat` and `t_trades_needed` (is the edge real yet: the spread of the trade R multiples, the t-statistic of the average trade and the trades needed to reach the usual 2.0 line), and `trades_per_day`, `eta_days` and `eta_date`: the pace of the test and the UTC date it closes at that pace.
- `GET /api/gate` -> the real-money gate block (`target_trades`, `target_pf`, `trades_done`, `trades_left`, `paper_profit_factor`, `paper_win_rate`, `paper_net`, `reached`, `pf_oos`, `oos_trades`, `oos_win_rate`, `oos_net`, `holdout`, `nested`, `accepted_ideas`, `verdict`): closed paper trades since `2026-12-23T00:00:00+00:00` counted toward the 40-trade gate with a profit factor above 1.335, plus the out-of-sample profit factor of the shipped profile from `config/walk-forward.json` (the accepted combined idea, else the baseline; `pf_oos`, `oos_trades`, `oos_win_rate`, `oos_net`) and the `accepted_ideas` list. `holdout` is the unseen-coin holdout block from `config/walk-forward-holdout.json` (`coins`, `window`, `pf_oos`, `trades`, `win_rate`, `net`, `max_drawdown`, `max_drawdown_pct`, `fees`, `funding`, `funding_files` (coins with a real Binance funding CSV), `by_coin` (per-coin diagnostic list with `symbol`, `trades`, `profit_factor`, `net` and `funding`; never used to pick a coin), `baseline_pf_oos`, `baseline_trades`, `baseline_net`, `baseline_max_drawdown_pct`, `verdict` `confirmed` or `weak`, `reason`), or `null` when the file is missing; `nested` is the nested walk-forward block from `config/walk-forward-nested.json` (`pf_oos`, `trades`, `net`, `fees`, `funding`, `max_drawdown_pct`, `baseline_pf_oos`, `baseline_trades`, `folds_passed`, `folds_total`, `folds` with `fold`, `chosen_id`, `pf`, `trades`, `baseline_pf` and `verdict`, `verdict` `accepted` or `rejected`, `reason`), or `null` when the file is missing; the verdict line adds the holdout and nested profit factors, trade counts and verdicts. `trades_left` is the trades still missing to the gate and `verdict` is the one-line status. It reads the paper book read-only and never places orders.
- `GET /api/paper-replay` -> the paper replay block (`available`, `computing`, `cached`, `key`, `window`, `note`, and when ready `symbols`, `trades`, `net`, `return_pct`, `profit_factor`, `win_rate`, `max_drawdown`, `max_drawdown_pct`, `fees`, `funding`, `years`, `losing_years`, `goal`, `computed_at`): the same portfolio engine, strategy, risk, portfolio construction, brake and costs on the 2026 candles before the sealed holdout (2026-01-01 to 2026-12-01), scored with the same 40-trade paper goal. In-sample, not a promise: the forward test stays the gate. The result is cached in `paper_replay.json` in the profile folder and keyed by the settings and the window. `POST /api/paper-replay` starts it in the background (`force=true` runs it again) and returns the same block plus `started`.
- `GET /api/paper-test` -> the paper test page in one block: `start`, `goal` (the same paper goal block as `/api/paper-goal`), `trades` (every paper trade since the test started, open and closed, oldest first: `status` `open` or `closed`, `symbol`, `side`, `units`, `entry_price`, `exit_price`, `stop_price`, `target_price`, `opened_ts`, `closed_ts`, `pnl_net`, `r_multiple`, `exit_reason`, plus `unrealized` and `r_open` on open rows), `equity` (closed paper trades only: `ts` and `net` in dollars, starting at `0` on the test start), `shadow` (the shadow block below) and `buy_hold` (the buy and hold yardstick: `available`, `start`, `end`, `symbols`, `initial`, `coins` with `symbol`, `start_price`, `end_price` and `return_pct`, `equal_weight_pct`, `equal_weight_net`, `btc_pct`, `equity` with `ts` and `net` in dollars from the test start to the last closed bar, `note` and `computed_at`; the same starting capital split equally across the profile coins at the test start and held to the last closed bar; it is a yardstick, not a trade, and never counts for the 40-trade gate), `last_bar` (the newest closed candle time in ISO UTC, or `null`) and `next_check` (when the engine checks the next candle, ISO UTC, or `null`). The shadow starts in the background on the first call when it is missing or stale.
- `GET /api/paper-test/trades.csv` -> every paper test trade since the start as a CSV file (`text/csv`, `Content-Disposition: attachment; filename="ezur-paper-test-trades.csv"`), columns `status,symbol,side,units,entry_price,exit_price,stop_price,target_price,opened_ts,closed_ts,pnl_net,r_multiple,exit_reason,unrealized,r_open`.
- `GET /api/paper-shadow/trades.csv` -> every shadow trade since the start as a CSV file (`text/csv`, `Content-Disposition: attachment; filename="ezur-paper-shadow-trades.csv"`), same columns as the paper test CSV.
- `GET /api/paper-shadow` -> the shadow of the paper test (`available`, `computing`, `cached`, `key`, `start`, `end`, `symbols`, `note`, and when ready `trades`, `open`, `net`, `profit_factor`, `win_rate`, `avg_r`, `max_drawdown`, `max_drawdown_pct`, `equity`, `rows`, `computed_at`): the same strategy, risk, portfolio construction, brake and costs on the same 4h candles from the paper test start (`2026-12-23T00:00:00+00:00`) to the last closed bar, run with the portfolio engine loop directly (no holdout guard, because the window is inside the sealed holdout). It is a shadow, not the test: it never counts for the 40-trade gate and never touches the live book. It reads the live market cache (`%LOCALAPPDATA%/ezur/market`) when it has the 5 coin files, else the repo `data/okx`; the result is cached in `paper_shadow.json` in the profile folder and keyed by the settings, the window and the coin file stamps. `POST /api/paper-shadow` starts it in the background (`force=true` runs it again) and returns the same block plus `started`.
- `GET /api/research` -> the latest research round block (`available`, `round`, `generated_utc`, `window`, `hypotheses`, `tested`, `passed`, `baseline`, `chosen`, `decision`, `rules`, `strategy`, `proposals` (each with `name`, `passes`, `cagr7`, `why`, `family`, `source`), `engine_match`, `monte_carlo`, `note`, `source`): the newest `docs/research/round-*-report.json` turned into a small summary for the dashboard. `available` is false when no report is found. In-sample research, not a promise: the forward test stays the gate.
- `GET /api/research/history` -> every research round that tested families (`available`, `rounds` oldest first, `count`, `tested`, `passed`, `best_round`, `best_family`, `note`): each round has `round`, `generated_utc`, `tested`, `passed`, `ship`, `decision`, `reason`, `baseline_cagr7`, `best` (the family with the highest 7-year CAGR: `family`, `name`, `source`, `passes`, `cagr7`, `why`), `families` (every proposal of the round), `prior_trials` and `seeded`. It reads every `docs/research/round-*-report.json` with proposals. `available` is false when no report is found.
- `POST /api/panic` / `DELETE /api/panic` -> manual panic mode (blocks new entries through `engine.emergency_on/off`, never closes by itself).
- `GET /api/autostart` -> `{supported, enabled, command, expected}`; `POST /api/autostart {enabled}` writes or removes the HKCU Run entry `ezur`.
- `GET /api/restart` -> `{running, restarts, crashes, last_error}` from the in-process supervisor.
- `GET /api/update` -> `{current, latest, available, installable, url, notes, local_notes, asset_name, asset_url, digest, size, signature_ok, signature_error, blocked_reason, auto_update, auto_state, auto_error, auto_version, auto_last_check, checked_at, error}`: read-only and cached. `available` means a newer release exists; `installable` means it also passed the Ed25519 signature of `SHA256SUMS.txt`, the digest, the size and the rollback guards. `auto_state` is `idle`, `checking`, `downloading`, `done`, `blocked`, `deferred`, `error` or `off`.
- `POST /api/update/install` -> `{installed, version, target, staged, restart, watchdog}`: works for the packaged exe (swap + spawn `--updated`) and for a source run (verified `ezur.exe.staged` + in-place server restart). Refuses with `409` when the release is not installable (no valid signature, bad digest, bad version or rollback) and with `502` when the download, the digest or the launch fails. The old exe stays as `ezur.exe.old` until the new build answers `/api/health`; a watchdog restores it if the new build does not start.

## Diagnostics, Auto mode and the statistics lab (0.2.x)

| Method | Route | What it does |
|---|---|---|
| GET | `/health/feed` | The last feed cycle read from its file: `{status, ...}` aged against the present (`stale` past 15 minutes, `unknown` with no file). No engine call and no side effect; served outside `/api` so a watchdog can poll it. |
| GET | `/doctor` | Read-only **Check my setup** sweep: `{ok, checks: [{label, ok, value}]}` over the app files, the profile file, the paper database and its data folder. Never writes and never starts the engine. |
| GET | `/history-lab` | Read-only history lab memory written offline by `python -m server.history_lab`: `{available, generated_at, method, symbols, rounds, oos, curve, memory, preregistration_sha256, range, candles, preset}`. With no file it answers `{available: false, memory: null, preset: null}`. |
| GET | `/auto-mode` | Saved Manual/Auto risk mode: `{mode, live, changes[], risk_now{risk_per_trade_pct, max_trades_per_day, max_daily_loss_pct}}`, with a one-line `describe_change` per recent re-tune (newest 20). |
| POST | `/auto-mode` | Body `{"mode": "auto"\|"manual"}`. Saves the mode, sets `engine.auto_risk_live`, and in Auto applies the preset immediately (`applied`). Anything else is `422`. Returns the same shape as `GET` plus `applied`. |
| GET | `/stats/ratios` | Risk-adjusted ratios over the closed history from the initial capital: Sharpe, Sortino, Calmar and drawdown. Read-only. |
| GET | `/stats/capture?limit=100` | Share of gross profit held by the best `limit` closes (1..1000, default 100) and the result without them. Read-only. |
| GET | `/stats/exits` | Closed history grouped by exit reason: trades, win rate, net result and profit factor per reason. Read-only. |
| GET | `/stats/excursions` | MFE and MAE for every closed trade, read from the candles while the trade was open: `covered`, `uncovered`, `misaligned`, `no_risk`, `avg_mfe_r`, `avg_mae_r`, `winners` (avg capture, giveback, share that went red), `losers`, `stopped`, `rows[]` and `note`. A trade is covered only when its open and close fall on candle timestamps. Uses the engine candles first, then the shared public candle cache; `source` says which one. Read-only. |
| GET | `/stats/cost-stress` | Closed book under higher fees (`1x`, `1.5x`, `2x`, `3x`) and extra slippage (`+1`, `+5`, `+10` bp per side): `net_total`, `fees_total`, `net_before_fees`, `break_even_fee_multiple`, `scenarios[]`, `slippage_scenarios[]` and `note`. Read-only. |
| GET | `/stats/benchmark` | Closed book against buying and holding the primary symbol from the first trade candle to the last: `available`, `reason`, `window`, `bot_return_pct`, `buy_hold_return_pct`, `difference_pct`, `outperformed`, both max drawdowns and `note`. Uses the engine candles first, then the shared public candle cache; `source` says which one. Read-only. |
| GET | `/stats/risk-sizing?runs=&horizon=&ruin_pct=&seed=` | Kelly fraction and risk of ruin over the closed R multiples: `measured`, `win_rate`, `payoff`, `expectancy_r`, `kelly_pct`, `half_kelly_pct`, `quarter_kelly_pct`, `current_risk_pct`, `levels[]` (risk_pct, ruin_probability, loss_probability, median_final_multiple, p05/p95_final_multiple, median/p95_max_drawdown_pct, expected_growth_pct), `runs` 1..5000, `horizon` 1..1000, `ruin_pct` > 0 and <= 100, `seed` 0..2^31-1, `422` otherwise. Same seed and history give the same numbers. Read-only. |
| GET | `/stats/walk-forward/keys?strategy=reference` | Numeric parameter keys a grid can vary for that strategy, with bounds: `{schema: "ezur-bot.walk-forward-keys.v1", strategy, keys}`. Unknown strategy is `422`. |
| GET | `/stats/walk-forward/export?windows=&days=&bars=&strategy=&grid=` | The same walk-forward table as canonical JSON (sorted keys, fixed separators, LF end), byte-identical for identical requests. Same bounds as `/stats/walk-forward`: `windows` 2..6, `days` 1..20, `bars` 30..390. |
| GET | `/review/2025-15m` | The 2025 15m comparison read from the review artifacts; it never recalculates operations. Missing artifacts or dataset answer `404` with the reason. |

Every route here is read-only unless stated, keeps the local origin guard, and
never records a trade or changes the ledger.


## Research agent and attribution (0.4.0)

| Method | Route | What it does |
|---|---|---|
| GET | `/agent` | The AI research card: `available`, `round` (the latest round summary), `round_id`, `rounds[]`, `proposals[]` (name, rule, why, expected, params, status, result), `attribution` (trades, skipped, overall, top_wins, top_mistakes, skipped_top, note), `memory` (total, failed, passed, families, blocked_families, closest, prior_trials), `versions[]`, `active_version`, `running`, `progress{stage, detail}`, `schedule{mode, next_due, last_round}` and `note`. Read-only. |
| POST | `/agent/run` | Body `{"max_proposals": 1..3}` (default 3). Starts one agent round in the background and returns `{started, running, progress}`. One round at a time; a second call while one runs returns `started: false`. Paper mode only. |
| POST | `/agent/rollback` | Body `{"version_id": <int>}`. Returns the strategy params to a saved version (strategy params only, never risk settings) and returns `{active, agent}`. Unknown version is `422`. |
| GET | `/attribution` | The deterministic attribution summary over the saved journal: `available`, `trades`, `skipped`, `overall`, `groups`, `top_wins`, `top_mistakes`, `skipped_top`, `note`. Plain counts and averages, no AI. Read-only. |

## Repo agent (0.41.0)

| Method | Route | What it does |
|---|---|---|
| GET | `/repo-agent` | The repo agent row: `available`, `report_line`, `hit_rate`, `wins`, `tries`, `recent` (window, wins, tries, rate for the last 10 outcomes), `trend` (direction `warming`, `cooling` or `steady` when the recent rate is at least 0.05 above or below the lifetime hit rate, with `recent_rate`, `overall_rate` and `delta`), `explore` (tries, wins, rate of the history entries marked `explore`), `probe` (tries, wins, rate of the history entries marked `probe`, where a win is a recovered probe), `fix` (tries, wins, rate of the outcomes from failing checks) and `verify` (tries, wins, rate of the outcomes from verify actions), `per_kind` (wins, losses, tries, rate, recency_rate, streak, win_streak, confidence, last, recent with window, wins, tries and rate for the last 10 outcomes of that kind, contexts with wins, losses, tries, rate, recency_rate, confidence, streak, win_streak, last), `blocked[]` (kind, context, failures, since, until, cooldown_minutes, retry_in_s, cooling, plus `last_detail` and `last_ts` from the newest failing history entry when there is one), `last` (the newest history entry, with `verify` true or false, `probe`, `recovered` when a probe retry worked or `explore` when it was an exploration pick), `idle_cycles`, `memory_path` and `note`. Read-only: it reads `.agent/memory.json`. |
| POST | `/repo-agent/run` | Body `{"dry_run": false}` (default false). Runs one cycle: observe the real repo checks (23 checks, including the ruff lint check on the CI targets, the workflow references check, the commit attribution check, the out-of-sample validation check, the nested walk-forward check (train-only base-param choice, no look-ahead and the frozen rule on the saved result), the strategy audit check (look-ahead, state, recursive-indicator and full-engine order-path audit on the shipped strategy, with canaries) and the installer setup script check, each with `ms`, with a `summary` of `checks_ok`, `checks_total`, `failed`, `slowest_check` and `slowest_ms`, plus the `git` signal with `available`, `branch`, `head`, `dirty`, `ahead` and `behind`), decide the best candidate, act the safe fix and learn. Returns `{observation, candidates, available, chosen, result, memory, report_line, dry_run}`. Each candidate carries `rate` and `confidence` (a fallback verify candidate also carries `verify: true`); after selection the available candidates carry `rank` (the score plus the UCB exploration bonus for under-tried arms, kind and scope); `chosen.probe` is true when the action is a probe retry after a cooldown (with `probe_factor`, which drops with each extra failure) and `chosen.explore` is true when the agent rotates to an alternative after a successful action, when the UCB rank puts another arm on top than the plain score, or when the top action is blocked in its cooldown and a lower-ranked action is picked instead; after a successful verify action the agent rotates to the alternative that has waited longest, and after two wins in a row of the same verify action it ignores the score floor so the other verify actions still get a turn; the `memory` block carries `hit_rate`, `wins`, `tries`, `recent`, `trend`, `explore`, `probe`, `fix`, `verify`, `per_kind`, `blocked` and `last`. `409` when a cycle is already running or when the app runs from a packaged build without a source checkout. |
