# ezur bot

ezur bot is a local paper-trading terminal for people testing a strategy against recorded or simulated market data, with a deterministic engine and a browser dashboard.

Release [0.1.66](https://github.com/ezurinho/ezur-bot/releases/tag/v0.1.66) (2026-12-13) carries `ezur.exe`, `LICENSE`, `RELEASE_NOTES.txt` and `SHA256SUMS.txt`. The exe is a single-file Windows build; on first start it copies the dashboard, gates and default profiles to `%LOCALAPPDATA%\ezur`. Stats > **Clock** draws a flat 7 by 24 heatmap of closed paper trades by weekday and session hour. An empty slot stays empty, and the page names the best or worst slot only with five trades and the matching sign. The grid has a screen-reader table. **Start** now shows a result tape: one mark per measured close, a plus or a minus in each mark, and the current streak. **Check my setup** has a page test that reads saved state, copies the report and checks the release again; a state older than 15 seconds stays amber. `GET /api/stats` now reads the aggregate the engine already caches instead of rebuilding it on every read, and a breakdown row no longer runs the 10,000-resample bootstrap. The app is unsigned, so SmartScreen may warn. Read [docs/VERIFY.md](docs/VERIFY.md) for the exact steps. The three Round 52 ideas and their sources are in [docs/RESEARCH-R52.md](docs/RESEARCH-R52.md).

## Screenshots

| Desktop 1440x900 | Narrow 390x844 |
|---|---|
| ![ezur bot desktop](docs/screenshots/ezur-bot-1440x900.png) | ![ezur bot narrow](docs/screenshots/ezur-bot-390x844.png) |

## Run from source

```bash
python -m pip install -r requirements.txt
cd frontend
npm install
npm run build
cd ..
python run.py --profile profiles/demo
```

The dashboard starts at `http://127.0.0.1:8765`. Click a table header to sort the trade history and the operations table. A second click reverses the order. Missing values stay at the end. In the result-by-pair card, click a pair to see its realised equity curve under the bars. The date filter applies to both the bars and the curve. The daily net result card shows the last 14 local days; a day with no measured close stays empty. Stats > Performance also shows the drawdown recovery factor and one flat bar per drawdown episode. A dip that never reached its old peak stays marked as open. The result-by-pair card also names the best pair, the worst pair and the pair with the highest net result per unit of drawdown. A flat bar chart groups the filtered closes by local weekday. A single pair appears once as "Only one pair". The card warns about the longest losing streak in the current range. The engine starts with the profile when `auto_start` is enabled; `python run.py --help` lists the host, port and profile flags.

The browser test opens the dashboard in Chromium and clicks the daily report button. It checks the real downloaded file:

```bash
python -m pytest tests/test_ui_browser.py -q
```

With the operating paper profile:

```bash
EZUR_PROFILE_DIR=profiles/okx python run.py
```

The account lives in the profile's `terminal.db`, so stopping and starting the process does not erase history.

## Flags

`python run.py`:

- `--host ADDRESS` sets the bind address. The default is `127.0.0.1`.
- `--allow-remote` allows a non-loopback bind. The dashboard has no authentication.
- `--port PORT` sets the dashboard port. The default is `8765`.
- `--profile DIR` selects the profile folder.
- `--open` opens the dashboard in a browser.
- `--version` prints the version.
- `--help` prints the options.

`ezur.exe` (the desktop launcher):

- `--port PORT` sets a fixed port. `0` picks a free port.
- `--self-test` starts the app, checks the API and exits.
- `--no-window` runs the server without a window.
- `--check-update` checks for a newer release and exits. It exits 1 when the check cannot run.
- `--updated` starts the new exe after an in-app update and removes the old one.
- `--debug` writes debug details to the log.
- `--help` prints the options.

With Inno Setup 6, `installer/ezur.iss` builds a local `dist_installer/ezur-setup-0.1.66.exe`. The release download is still the single-file `ezur.exe`.

## Remove it

Close the app, delete `ezur.exe`, then delete `%LOCALAPPDATA%\ezur`. That folder holds profiles, logs and the paper database, so removing it deletes the recorded account. Back it up first if the paper history matters.

## What it does not do

- It is paper-only. There is no live order path, and the app never places real orders.
- The included strategy is an unvalidated reference, not a market edge.
- The dashboard has no authentication. Keep it on `127.0.0.1`; `--allow-remote` exposes it to the network.
- It updates from the release page only when you press the version chip: the app downloads `ezur.exe` beside the current file, checks the sha256 from the GitHub API and restarts. A failed check leaves the current exe in place.

Read the profile and gate files before changing a strategy or a cost assumption. A green backtest is not a promise about future returns.

Releases before round 47 were published by GitHub Actions. From round 47, ezurinho publishes each release.
