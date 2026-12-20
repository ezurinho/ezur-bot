# ezur bot

[![Download ezur-setup-0.2.18.exe](https://img.shields.io/badge/Download-ezur--setup--0.2.18.exe-2ea44f?style=for-the-badge&logo=github)](https://github.com/ezurinho/ezur-bot/releases/latest/download/ezur-setup-0.2.18.exe)

ezur bot is a local paper-trading terminal. It runs a deterministic engine on recorded or simulated market data and shows the result in a browser dashboard. It never places a real order.

Release [0.2.18] (2026-12-20) adds five optional `channel_trend` variants - take profit at 4R against the 6R base, `excluded_weekdays` (no Monday entries), a structural stop at the opposite channel edge, `atr_pct_min` and `min_breakout_atr` - and measures each one on two years of real OKX 4h candles (5 coins) with real and double costs, two yearly windows, a 2,000-draw bootstrap and a SHA-256 pre-registration. None beat the base (112 pooled trades, PF 1.819 real / 1.771 double), so every option stays off by default and breakeven and trailing stay off. The Brain panel now shows `forward vs base`: the real closed trades against the 40-trade, PF 1.335 bar a change must clear. The previous release makes the Brain say **what the Auto preset changed and why**. A new block in the Brain panel, visible in Simple and Advanced, lists every value that moved away from the base preset (`from base: risk 1% → 0.5% · 3 → 2 trades/day · daily cap 3% → 2% · brake after 2 losses · 60 min cooldown`) and the real numbers behind it: win rate, expectancy in R, profit factor over the closed trades, drawdown percent of capital, worst losing streak and R dispersion against their limits, plus the session hour. The same evidence is now served by `GET /api/brain` as `preset.base`, `preset.basis` and `preset.explained`, computed from the real closed book. The Brain header carries the `manual | auto` risk-mode switch in both layouts (it was only on Start before), and the release notes are now written from the version section of `CHANGELOG.md` instead of a fixed text. The previous release made the single engine rule hold for the command line too: a second start finds the running engine (lock file, address record, `/api/health` probe) and attaches to its dashboard instead of opening a second engine on the same book. The Brain stays visible in Simple and Advanced with its live charts: equity, drawdown and risk per trade drawn from the real engine data, next to every Auto change with its effect line. The previous release made the bot **full auto** and gave it **memory from old data**. It starts by itself and comes back alone after a restart or an update; if the candle feed dies it reconnects alone. The `Manual | Auto` selector on Start is saved and remembered: in Auto the bot re-tunes risk per trade, daily loss limit, trades per day, brake after losses and cooldown from the real closed history, and logs every change with the numbers in the Brain panel. A **Backtest** card on the dashboard shows the out-of-sample equity curve, drawdown, win rate, profit factor, Sharpe, bootstrap p-value and the result per year against buy and hold. The History lab now tests 5 pairs (BTC, ETH, SOL, BNB, XRP) on 1h candles from 2021 to 2025: 2,438 out-of-sample trades, PF 1.09, +174.85% after fees and slippage, max drawdown 33.7%, Sharpe 1.60, bootstrap p = 0.0195. The winning preset is saved in `config/history-memory.json` and applied by the live engine in Auto.

## Install

- Windows (recommended): download `ezur-setup-0.2.18.exe` and run it. It installs per user in `%LOCALAPPDATA%\Programs\ezur`, creates Start Menu and desktop shortcuts, appears in Windows search and Apps & Features, and uninstalls from there; settings, logs and the shared paper database stay in `%LOCALAPPDATA%\ezur\profiles\okx`. `ezur.exe` is the same app as a single file: download it and run it directly. The app is unsigned, so SmartScreen may warn. With Inno Setup 6, `installer/ezur.iss` builds the Setup from `dist_exe/ezur.exe`.
- Source: `python -m pip install -r requirements.txt`, then `cd frontend`, `npm install`, `npm run build`.

## Use

```bash
python run.py --profile profiles/demo
```

The dashboard starts at `http://127.0.0.1:8765`. With the operating paper profile: `EZUR_PROFILE_DIR=profiles/okx python run.py`. Run `start.bat` once, then `start_paper.vbs` for an unattended run that writes `data/run/engine.log`. `start_paper.vbs` and the exe share the same account folder, `%LOCALAPPDATA%\ezur\profiles\okx` (`EZUR_HOME` overrides it); the first start copies an existing `profiles/okx/terminal.db` or the old exe book there. Never run `start_paper.vbs` and the exe as two engines: the second one hands over to the first. **Check my setup** compares the installed version with the latest release and lists the open risk, the session clock and the feed health. The risk card switches between 24h, 7d and all history, exports the curve as CSV, and the alerts card lets you set the drawdown alert and critical percentages (defaults 5% and 10%).

## Features

- **Channel breakout with confirmation** (`channel_trend`, Strategy tab and backtests): after the Donchian breakout and the SMA trend filter, an optional second filter checks RSI (`rsi_period`, `rsi_min`, `rsi_max`), ADX trend strength (`adx_period`, `adx_min`) or volume against its average (`vol_period`, `vol_mult`). All three are off by default (`0`), so the existing presets behave exactly as before. The strategy publishes a `Confirmation` phase (`passed` or the reason it skipped, e.g. `ADX 18 below 25`) and the Brain panel repeats it in its sentence and chips. Presets: `config/okx-4h-trend.json` (channel 30, 3 ATR stop, 6R, SMA 200) and `config/okx-4h-trend-vol.json` (same plus volume at least 1.0x its 20-bar average). Optional variants, all off by default (measured in `docs/BACKTEST_REAL.md`, none beat the base): take profit at 4R (`rr: 4.0`), `excluded_weekdays: [0]` to skip Monday entries, `stop_mode: "structural"` to place the stop at the opposite channel edge, `atr_pct_min` to skip low-volatility bars, and `min_breakout_atr` to require a minimum breakout size in ATR. Each skip publishes its reason in the `Confirmation` phase.
- **Record by month and hold time**: the Record chart card adds `avg hold` (average time between open and close from the real timestamps) and `by month` chips with the net result and trade count of the last six months.
- Paper account saved in the profile's `terminal.db`; stopping the process keeps the history.
- **Strategy comparison** on Start (basic and advanced): `GET /api/strategies/comparison` compares every installed strategy on the seed dataset with the same backtest engine, fees and risk; the table shows trades, win rate, expectancy, drawdown, net P&L, an equity sparkline, the gate verdict and the failed gates, with `refresh` and `export csv`. Nothing is saved or recommended.
- **System alerts** on Start: `GET /api/dashboard/alerts` turns stale feed or heartbeat, engine errors, startup blocks, recent error events, drawdown above 5%/10% and failed alert deliveries into short rows, with a `check now` button and a quiet `all systems normal` line when nothing is broken; it refreshes every 20 seconds.
- **Alert history and acknowledgement**: `GET /api/dashboard/alerts` also saves a short history (first/last seen, resolved time, acknowledgement) and the card lists recent entries with an `export csv` button; every open alert has an `ack` button (`POST /api/dashboard/alerts/ack`) that marks it acknowledged without hiding it, and a fault that comes back opens a new entry.
- **Risk and drawdown** on Start (basic and advanced): `GET /api/dashboard/risk` returns the underwater drawdown curve from closed paper equity, current and maximum drawdown in percent and USD, peak/equity, open risk, daily loss used against the configured wall, trades used, the auto risk preset and the configured drawdown cap. The card has `refresh`, a flat drawdown chart and a status badge (ok/attention/critical) using the same 5%/10% thresholds as the alerts; nothing is saved or ordered.
- **Strategy comparison export**: the comparison card adds `export json` next to `export csv`, and `GET /api/strategies/comparison/export?format=csv|json` downloads the same table as CSV or canonical JSON (`ezur-bot.strategy-comparison.v1`, sorted keys) for reproducible offline review.
- **Auto preset** on Start and in Essential settings: previews the risk preset chosen from win rate, expectancy, drawdown, losing streak and result dispersion, with the reasons, and applies it with one click.
- **RGB** theme in Advanced: a real animated hue across accent, top rule and title, frozen under reduce-motion.
- Flat Start view: risk budget, loss runway, loss ladder, open-risk guard and session clock.
- **Download full report** on Start: engine state, equity, daily result, risk limits, open position and the recent closes with reasons, as `ezur-session-YYYY-MM-DD.txt`.
- **Record** filters trades by outcome (all / wins / losses), by journal tag and by a free-text search over symbol, reason, result, note or tag; `export csv` works in both basic and advanced views and now carries `note` and `tags` columns.
- **Journal insights** on Record: a per-tag table (trades, wins, win rate, net result, average R, expectancy) built from `GET /api/journal/insights`; click a tag to filter the list.
- **Journal tag rename** on Record: every insight tag row has a `rename` action backed by `POST /api/journal/tags/rename`; the new name is trimmed, lowercased and applied to every saved entry in one transaction, and merging into a tag an entry already carries leaves one copy. The insights table, the tag chips and the active filter follow the new name.
- **Monthly P&L calendar** on Record: each day with closes shows its net result and trade count (`GET /api/stats/calendar`); click a day to filter the table, move months with the arrows.
- **Week in review** on Record: this week against last week (net, trades, win rate, profit factor, best / worst trade, top exit reason, best / worst tag) with `copy week review` and `download .md`.
- **Journal export**: `export journal` downloads `ezur-journal.md` with the tag summary and each saved note and tags (`GET /api/journal/export.md`).
- **Monte Carlo** on Statistics (Performance tab): `GET /api/stats/monte-carlo` resamples the closed history with replacement (fixed seed for the same answer twice) and returns final-result percentiles (p05..p95), max-drawdown percentiles, the chance of ending in loss and the chance of ruin at 20% of the initial capital; the card shows five flat cells, a `resample` button, a `small sample` note below five closes and never prints a missing figure as zero.
- **Monte Carlo lot rounding**: the same route takes `lot_size` and replays every trade with its size floored to whole lots, scaling its PnL by the same fraction; a trade under one lot is skipped and pays nothing. The answer carries `lot_rounding` with the unrounded and rounded mean final result, the rounded percentiles, drawdown and loss/ruin odds, and the share of draws that hit a skipped trade; the card adds a `lot size` input and a sixth cell with both means.
- **Monte Carlo block bootstrap**: `block` (mean length in trades, 1..100; default 1) above one replays runs of consecutive closes in chronological order (stationary bootstrap) so streaks stay together; `method` becomes `stationary-block-bootstrap` and the card shows a `block` select (shuffle / 3 / 5 / 10 trades). At `block=1` the draw is the same i.i.d. bootstrap as before.
- **Walk-forward lab** on Statistics (Performance tab): `GET /api/stats/walk-forward` runs the deterministic walk-forward table over consecutive synthetic development windows with `windows`, `days`, `bars`, `strategy` and a `grid` such as `fast=5,9`; the card shows five summary cells (window span, best consistency, mean expectancy, worst window, closed trades), a ranked parameter-set table with a consistency meter, a window-by-window breakdown for the leading set and the sealed-holdout note. `run` re-queries with the chosen controls and `export json` downloads `ezur-bot-walk-forward-YYYY-MM-DD.json`; a malformed grid, unknown strategy or more than 12 combinations answers `422`. Nothing is recorded and no winner is chosen.
- **Position size** on Start: risk budget / stop distance from the snapshot equity and `risk_per_trade_pct` with the operator's entry (blank uses the live price), stop and an optional target; shows units, money at risk, notional, stop distance and reward/R:R, refuses an impossible input with the reason, and saves nothing.
- **Streaks and behaviour** on Statistics (Performance tab): `GET /api/stats/streaks` returns the current run, the longest winning and losing runs with their dates, and the win rate of the decisive close after a loss, after two losses and after a win (`null` on an empty sample). A flat close breaks a run and stays out of the rate-after sample; a close without a finite result is skipped and counted. A rate prints a `small sample` note below five closes.
- **Summary CSV** on Statistics: `GET /api/stats/summary.csv` (optional `start` / `end`) exports the overall record and every breakdown (side, weekday, UTC hour, month, holding-time band, journal tag) in one file; a missing ratio is an empty cell.
- **Month in review**: `GET /api/stats/month-review?month=YYYY-MM` summarises one UTC month (trades, win rate, profit factor, net result, average R, expectancy, best / worst day, top exit reason, best / worst tag) against the previous month, plus a `change` block with the deltas (`trades`, `measured`, `net_pnl`, `win_rate`, `avg_r`, `expectancy`; `null` when either month has nothing measured); `/api/stats/month-review.md` returns the same figures as markdown with a `Change vs previous:` line.
- **Minimum reward-to-risk**: `risk.min_reward_risk` (0 = off) rejects a signal whose target pays less than that many times the stop distance with code `reward_too_small`; the limit rides in the snapshot so the dashboard can name it.
- **Trade journal** on Record: a `journal` column adds or edits a note and up to 5 lowercase tags per closed trade. Entries live in SQLite (`GET/PUT/DELETE /api/journal[/{trade_id}]`, schema v7), survive reloads and appear in the full session report (`note: … · tags: …`).
- Direction view names the better side by profit factor.
- Read-only feed health at `http://127.0.0.1:8765/health/feed`; a record older than 15 minutes is `stale`.
- `GET /update` serves the version comparison from a six-hour cache and never invents a version; `EZUR_UPDATE_CHECK=0` disables the check and `EZUR_UPDATE_URL` points it at another manifest. The app updates only when you press the version chip. The chip shows up to three short what's new lines from the release body, or the first `CHANGELOG.md` bullet for the running version when the body is empty or the check is offline (`local_notes`). Escape closes the notes.


## Quickstart from source

```bash
python -m pip install -r requirements.txt
cd frontend && npm ci && npm run build && cd ..
python run.py --profile profiles/demo
```

Open `http://127.0.0.1:8765`. If the port already answers with a dashboard, `run.py` says it is already running instead of failing; if another program holds the port, it names the port and asks for `--port`.

## Docker

```bash
docker compose build
docker compose up
# dashboard at http://127.0.0.1:8765, data in the ezur-data volume
```

The image builds the dashboard with Node 22 and runs the API with Python 3.12. The compose file publishes the port on `127.0.0.1` only; the terminal has no login. Docker is not installed on every machine; the Dockerfile follows the same steps as the Quickstart.

## Command-line options

`python run.py`:

- `--host ADDRESS` sets the bind address. The default is `127.0.0.1`.
- `--allow-remote` allows a non-loopback bind. The dashboard has no authentication.
- `--port PORT` sets the dashboard port. The default is `8765`.
- `--profile DIR` selects the profile folder.
- `--open` opens the dashboard in a browser.
- `--version` prints the version.
- `--help` prints the options.

`ezur.exe`:

- `--port PORT` sets a fixed port. `0` picks a free port.
- `--self-test` starts the app, checks the API and exits.
- `--no-window` runs the server without a window.
- `--check-update` checks for a newer release and exits. It exits 1 when the check cannot run.
- `--updated` starts the new exe after an in-app update and removes the old one.
- `--debug` writes debug details to the log.
- `--help` prints the options.

## What it does not do

- It is paper-only. There is no live order path.
- The included strategy is an unvalidated reference, not a market edge.
- The dashboard has no authentication. Keep it on `127.0.0.1`.
- `trading/pares` and `trading/motor` keep their own suites; the root CI runs a `trading` job for both.
- To remove it, close the app, delete `ezur.exe`, then delete `%LOCALAPPDATA%\ezur`. Back up that folder first if the paper history matters.

## Moved here

- **motor-ia-estrategias-btc** now lives in [`trading/motor`](trading/motor) with its full git history. The old repository is archived.
- **pares** now lives in [`trading/pares`](trading/pares) with its full git history. The old repository is archived.

Each folder keeps its own README, tests and lint: run them from that folder, or let the root `trading` CI job run both.

Read the profile and gate files before you change a strategy or a cost assumption. A green backtest is not a promise about future returns. MIT license. Releases before round 47 were published by GitHub Actions; from round 47, ezurinho publishes each release.
