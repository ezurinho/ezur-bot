# ezur bot

[![Install ezur-setup-0.2.68.exe](https://img.shields.io/badge/Install-ezur--setup--0.2.68.exe-2ea44f?style=for-the-badge&logo=github)](https://github.com/ezurinho/ezur-bot/releases/latest/download/ezur-setup-0.2.68.exe)
[![Download ezur.exe](https://img.shields.io/badge/Download-ezur.exe-1f6feb?style=for-the-badge&logo=github)](https://github.com/ezurinho/ezur-bot/releases/latest/download/ezur.exe)

ezur bot is a local **paper-trading** terminal. It runs a deterministic engine on public crypto candles, shows the result in a browser dashboard, and never places a real order.

Release 0.2.68 moves break-even 1R into the default 4h BTC preset after a pre-registered out-of-sample test on a wider OKX universe and an independent Binance 4h check, with the real numbers below.

## Research status

This is a research lab, not a proven bot. No strategy here has shown a large enough edge to trust with real money.

- **Default 4h BTC profile** (`channel_trend` plus break-even 1R): out-of-sample PF 2.30 over 60 trades (2024-01-01 to 2026-12-01, OKX data), +6,395 USDT. It stays positive at +600 USDT without the 5 best trades. At double fees PF 2.00 over 58 trades, +3,937 USDT, and -611 USDT without the 5 best trades.
- **Break-even 1R is now in the default preset** (`risk.breakeven_at_r: 1.0`, the stop moves to entry at +1R). It beat the old preset out of sample on OKX BTC (PF 1.67 over 44 trades) and on an independent Binance 4h BTC check (PF 2.22 over 62 trades, +6,117 USDT, +421 USDT without the 5 best trades). The pooled 11-symbol OKX universe went from PF 1.49 over 475 trades to PF 2.00 over 694 trades.
- **What did not help**: SMA slope filters, ATR volatility caps, time stops, opposite-signal exit, trailing stops, partial exits, pyramiding and the earlier 4R / no-Monday / structural-stop plan.
- **Limits**: the sample is small and paper only. The six new alt files trade tiny size because the profile copies the BTC contract settings, so the edge is on BTC and ETH; SOL and XRP are near zero or worse. The sealed holdout from 2026-12-01 is still untouched.

Read the full note in `docs/research/round-0.2.68.md`. The reference strategy is unvalidated: `docs/ESTRATEGIA_REFERENCIA.md`.

## Install

- **Windows setup (recommended)**: download `ezur-setup-0.2.68.exe` and run it. It installs per user in `%LOCALAPPDATA%\Programs\ezur` and adds Start Menu and desktop shortcuts. Settings, logs and the shared paper book stay in `%LOCALAPPDATA%\ezur`.
- **Single file**: download `ezur.exe` and run it directly. The app is unsigned, so SmartScreen may warn.
- **Source**: `python -m pip install -r requirements.txt`, then `cd frontend && npm install && npm run build && cd ..`.

The release page also carries `SHA256SUMS.txt` and `SHA256SUMS.txt.sig`. Check a download with `sha256sum -c SHA256SUMS.txt` (Git Bash) or `Get-FileHash ezur.exe -Algorithm SHA256` (PowerShell). The app checks the signature with the public key in `server/update.py` before it installs anything.

## Use

```bash
python run.py --shared --open
```

For the double-click launcher, run `start.bat` once first (it sets up `pythonw`), then double-click `start_paper.vbs`. It starts hidden and opens no browser; use `start.bat` for the visible window and logs.

`--shared` uses the same account folder as the exe: `%LOCALAPPDATA%\ezur\profiles\okx` (`EZUR_HOME` moves the root). The first start copies the repo paper book there if it is missing. The dashboard opens at `http://127.0.0.1:8765`; the **Auto Trading** page is **Simple** by default (feed time and age, risk mode, today's result, preset progress) and has an **Advanced** toggle for every number, equity curve, recent trades and change history. Both the exe and a source run read the same candles from `%LOCALAPPDATA%\ezur\market` (override with `EZUR_MARKET_DIR`).

The risk card switches between 24h, 7d and all history, and the alerts card sets drawdown alert percentages. **Check my setup** compares the installed version with the latest release and lists open risk, the session clock and feed health.

### Fresh public data

- `feed.provider: "public"` polls closed candles at the strategy timeframe from Binance Vision (`data-api.binance.vision`), then Kraken, then Coinbase, then OKX. No key and no account are needed.
- The last fetched bars are merged into `BTC_4h.csv` and `BTC_4h.meta.json` in the shared market folder; the metadata records source, fetch time, rows and SHA-256.
- If every source fails, the bot replays the saved cache. The engine then treats old cached bars as stale and blocks new entries. A 4h candle is fresh until 3 minutes after the next close, delayed until 15 minutes after, and stale after that.
- On upgrade, an existing profile still using the old OKX one-minute feed on a timeframe above 1m is switched to the public feed once, with a `.before-public-feed.bak` backup next to `config.json`. Strategy, risk and execution settings are not changed.
- **Real-data test (2026-12-22)**: started the server on a temporary profile with `EZUR_HOME` and `EZUR_MARKET_DIR` in a temp folder. Binance Vision returned 240 closed BTC 4h bars, `BTC_4h.csv` (18,043 bytes) and its metadata were written, `/api/brain` answered `feed ok · last candle 51 min ago` with the last closed candle at 08:00 UTC, and the real API served it. The engine stale-entry block and timeframe freshness limits were covered by tests with fixed clocks. Offline cache fallback was tested with a fake failing fetcher. Kraken, Coinbase and OKX parsers were checked against real endpoint shapes; full end-to-end server runs used Binance Vision only.

### Break-even 1R in the default profile (BTC 4h)

Since 0.2.68 the default paper profile (`profiles/okx/config.json`) uses `risk.breakeven_at_r: 1.0`: once a trade is up 1R, the stop moves to the entry price plus one tick. Strategy parameters, risk per trade, fees and paper-only flags are unchanged. `profiles/okx-breakeven/config.json` keeps the same settings as a ready-made side-by-side paper profile with its own book:

```bash
python run.py --profile profiles/okx-breakeven --port 8766 --open
```

The pre-registration, the 11-symbol OKX report and the Binance 4h re-check are in `docs/research/round-0.2.68.md`; earlier candidates (the user's plan with 4R target / no-Monday / fixed $2,500 risk / 40-unit cap / 856 sessions, 1h and 1d data, partial exits, pyramiding, re-entries, walk-forward) are in `docs/research/round-0.2.65.md`.

### Daily preset instead of 4h

For a new paper profile on daily bars:

```bash
mkdir -p profiles/daily-1d && cp config/okx-daily.json profiles/daily-1d/config.json
python run.py --profile profiles/daily-1d --port 8767
```

## Features

- **Channel breakout with confirmation** (`channel_trend`): Donchian breakout, SMA trend filter, optional SMA slope (`filter_slope_bars`), ATR floor/cap (`atr_pct_min`, `atr_pct_max`), RSI, ADX and volume filters, ATR stop, optional 4R target and Monday skip (`excluded_weekdays: [0]`).
- **Risk tools**: fixed-percent or fixed-dollar risk (`fixed_risk_amount`), unit cap (`max_units_per_trade`), break-even at R, R trailing stop, partial exit at R (`partial_exit_at_r`, `partial_exit_fraction`), pyramiding (`pyramid_at_r`, `pyramid_add_fraction`, `max_pyramid_adds`), re-entry after a stop on reclaim (`reentry_after_stop`, `reentry_window_bars`) and opposite-signal exit.
- **Auto Trading**: Simple and Advanced views; feed state with last-candle clock and age; auto risk preset that tunes itself from closed trades; progress bars for preset sample and forward bar; today's paper result; equity sparkline; recent forward trades; change history.
- **Record and Statistics**: trade journal with notes and tags, monthly P&L calendar, week/month review, Monte Carlo, walk-forward lab, streak and behaviour stats, CSV exports.
- **Review tab**: trade excursions (best and worst move while each trade was open, share of the move kept on winners, stopped trades that were up first), cost stress (net result at 1x, 1.5x, 2x and 3x fees, break-even fee multiple, extra slippage of 1, 5 and 10 bp per side) and a buy-and-hold comparison with return and max drawdown.
- **Alerts and safety**: local alerts, drawdown alerts, heartbeat and stale-feed alerts, startup checks, `127.0.0.1` binding, paper-only live block (`live.live_enabled = false`).
- **Automatic updates**: the server checks GitHub for a new release 45 seconds after start and every 6 hours after that. It downloads `ezur.exe`, checks the Ed25519 signature of `SHA256SUMS.txt`, the SHA-256 digest and the size, then swaps the exe and restarts. A watchdog restores the old exe and marks the version bad if the new build does not answer `/api/health`. Updates older than the highest installed version are refused. `GET /api/update` shows the check result, the release notes, the asset SHA-256 and the automatic updater state. `EZUR_AUTO_UPDATE=0` turns the automatic install off (the version chip still installs by hand); `EZUR_UPDATE_CHECK=0` turns the check off; `EZUR_UPDATE_INTERVAL_S` and `EZUR_UPDATE_FIRST_DELAY_S` change the timing; `EZUR_UPDATE_URL` points to another manifest.

## Quickstart from source

```bash
python -m pip install -r requirements.txt
cd frontend && npm ci && npm run build && cd ..
python run.py --profile profiles/demo --port 8765
```

## Docker

```bash
docker compose build
docker compose up
# dashboard at http://127.0.0.1:8765, data in the ezur-data volume
```

The image publishes the port on `127.0.0.1` only; the terminal has no login.

## Command-line options

`python run.py`:

- `--host ADDRESS` binds one address (default `127.0.0.1`).
- `--allow-remote` allows a non-loopback bind. The dashboard has no authentication.
- `--port PORT` sets the dashboard port (default `8765`).
- `--profile DIR` selects a profile folder.
- `--shared` uses the shared paper profile that the exe uses.
- `--open` opens the dashboard in a browser.
- `--version` prints the version.
- `--help` prints the options.

`ezur.exe`:

- `--port PORT` sets a fixed port (`0` picks a free port).
- `--self-test` starts the app, checks the API and exits.
- `--no-window` runs the server without a window.
- `--check-update` checks for a newer release and exits (exit 1 if the check cannot run).
- `--updated` starts the new exe after an in-app update and removes the old one.
- `--debug` writes debug details to the log.
- `--help` prints the options.

## What it does not do

- It is paper-only. There is no live order path and no real money.
- The default strategy is a research candidate, not a promise of profit.
- The dashboard has no authentication. Keep it on `127.0.0.1`.
- Free public candle sources can be blocked or late; the feed then falls back to the saved cache and blocks new entries while it is stale.
- To remove it, close the app, delete `ezur.exe`, then delete `%LOCALAPPDATA%\ezur` (back up the folder first if the paper history matters).

MIT license. Research notes and sources are listed in `docs/README.md`. A green backtest is not a promise about future returns.
