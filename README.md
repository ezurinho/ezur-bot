# ezur bot

ezur bot is a local paper-trading terminal. It runs a deterministic engine against recorded or simulated market data and shows the result in a browser dashboard. It never places a real order.

## Trading subprojects

`trading/pares` and `trading/motor` hold the two trading projects that used to live alone: the quality-gate/lake dashboard and the walk-forward strategy runner. Both came in with their full git history, tests and docs. The old repositories stay archived at [ezurinho/pares](https://github.com/ezurinho/pares) and [ezurinho/motor-ia-estrategias-btc](https://github.com/ezurinho/motor-ia-estrategias-btc). The root gates do not collect or lint their trees; each one runs its own suite, and the root CI has a `trading` job for both. The nested workflow copies were removed because GitHub only runs workflows from the repository root.

Release [0.1.73](https://github.com/ezurinho/ezur-bot/releases/tag/v0.1.73) (2026-12-14) carries `ezur.exe`, `LICENSE`, `RELEASE_NOTES.txt` and `SHA256SUMS.txt`. The exe is one Windows file. On first start it copies the dashboard, gates and default profiles to `%LOCALAPPDATA%\ezur`. The Direction view names the better side by profit factor.

**Start** pairs the flat **Risk budget** card with a **Session clock** and adds an **Open risk** guard to the open position card. The guard shows the money at risk, its share of equity and its share of today's loss budget, with a 4 px meter and a plain state: `Below`, `Aligned` or `Above the profile risk`. The budget card also shows a **loss runway**: how many full-risk losses fit in the room left today, the money one loss risks and its percent. A room under one risk unit says so; a blocked budget hides the strip. A three-step **loss ladder** under the runway shows the room after one, two and three full-risk losses; a step at the limit says `blocked`. A flat account says what the next trade can risk. The clock shows the next engine-day reset at 00:00 UTC, the same time in local time, and the age and holding band of an open position, or says `No open position`. After 15 seconds without a state it says `State old`. A broken local link shows a clear error and a **Retry** button, not an endless skeleton. The cards are flat: one-pixel rules, solid fills, no gradient, no shadow and no hover lift. **Check my setup** has 13 lines, including open risk and the session clock. Read [docs/VERIFY.md](docs/VERIFY.md) for the exact checks. The three Round 56 ideas and their sources are in [docs/ROUND56.md](docs/ROUND56.md).

The app is unsigned, so Windows SmartScreen may warn.

## Screenshots

| Desktop 1440x900 | Narrow 360x800 |
|---|---|
| ![ezur bot desktop](docs/screenshots/ezur-bot-1440x900.png) | ![ezur bot narrow](docs/screenshots/ezur-bot-360x800.png) |

## Run from source

```bash
python -m pip install -r requirements.txt
cd frontend
npm install
npm run build
cd ..
python run.py --profile profiles/demo
```

The dashboard starts at `http://127.0.0.1:8765`. The engine starts with the profile when `auto_start` is enabled. The paper account lives in the profile's `terminal.db`, so stopping the process does not erase the history.

With the operating paper profile:

```bash
EZUR_PROFILE_DIR=profiles/okx python run.py
```

The browser walk opens Start in Chromium, reads the risk budget and the session clock at 1440 and 360 px, and downloads the daily report:

```bash
python -m pytest tests/test_ui_browser.py -q
```

Run `start.bat` once to create the environment. After that, double-click `start_paper.vbs` for an unattended run: it starts the same profile with no console window and no browser window, keeps one process, and appends to `data/run/engine.log` (rotated at 5 MB). The last feed cycle is written to the profile's `health.json` and served read-only at `http://127.0.0.1:8765/health/feed`: last candle, its age, the poll latency, the errors in a row, the quote rounds that fell back, the rounds that emitted no new candle, the rounds where the instruments shared no minute, how many times the stream was rebuilt with the last wait, and the longest span of history the venue never returned. A record older than 15 minutes is served as `stale`, so a killed process cannot keep saying `ok`.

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

With Inno Setup 6, `installer/ezur.iss` builds a local `dist_installer/ezur-setup-0.1.73.exe`. The release download is still the single-file `ezur.exe`.

## Updates

**Check my setup** compares the installed version with the latest GitHub release, and `ezur.exe --check-update` prints the same answer in a terminal. `GET /update` serves that comparison from a six-hour cache; a failed check reports the reason and never invents a version. The version chip opens a short **what's new** line: the first bullet of the release body, or, when that body is empty or the check is offline, the first bullet for the running version in the shipped `CHANGELOG.md` (`local_notes` in `GET /update`). Escape closes the notes and returns the focus to the chip. In the packaged `ezur.exe`, the card's **Install** action (`POST /update/install`) re-reads the release, downloads `ezur.exe`, verifies its SHA-256 against the digest the GitHub API publishes, starts the new build and stops the old process. A source checkout has no in-app install; `git pull` is the upgrade. `EZUR_UPDATE_CHECK=0` disables the check and `EZUR_UPDATE_URL` points it at another manifest.

## Remove it

Close the app, delete `ezur.exe`, then delete `%LOCALAPPDATA%\ezur`. That folder holds the profiles, logs and paper database, so removing it deletes the recorded account. Back it up first if the history matters.

## What it does not do

- It is paper-only. There is no live order path.
- The included strategy is an unvalidated reference, not a market edge.
- The dashboard has no authentication. Keep it on `127.0.0.1`; `--allow-remote` exposes it to the network.
- It updates from the release page only when you press the version chip. The app downloads `ezur.exe` beside the current file, checks the sha256 from the GitHub API and restarts. A failed check leaves the current exe in place.

Read the profile and gate files before you change a strategy or a cost assumption. A green backtest is not a promise about future returns.

Releases before round 47 were published by GitHub Actions. From round 47, ezurinho publishes each release.
