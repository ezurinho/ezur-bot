# ezur bot

ezur bot is a local paper-trading terminal for people testing a strategy against recorded or simulated market data, with a deterministic engine and a browser dashboard.

Release [0.1.28](https://github.com/ezurinho/ezur-bot/releases/tag/v0.1.28) carries `ezur.exe` and `SHA256SUMS.txt`. The exe is a single-file Windows build; on first start it copies the dashboard, gates and default profiles to `%LOCALAPPDATA%\ezur`. It is unsigned, so SmartScreen may warn.

## Run from source

```bash
python -m pip install -r requirements.txt
cd frontend
npm install
npm run build
cd ..
python run.py --profile profiles/demo
```

The dashboard starts at `http://127.0.0.1:8765`. The engine starts with the profile when `auto_start` is enabled; `python run.py --help` lists the host, port and profile flags.

With the operating paper profile:

```bash
EZUR_PROFILE_DIR=profiles/okx python run.py
```

The account lives in the profile's `terminal.db`, so stopping and starting the process does not erase history.

With Inno Setup 6, `installer/ezur.iss` builds a local `dist_installer/ezur-setup-0.1.28.exe`. The release download is still the single-file `ezur.exe`.

## Remove it

Close the app, delete `ezur.exe`, then delete `%LOCALAPPDATA%\ezur`. That folder holds profiles, logs and the paper database, so removing it deletes the recorded account. Back it up first if the paper history matters.

## What it does not do

- It is paper-only. There is no live order path, and the app never places real orders.
- The included strategy is an unvalidated reference, not a market edge.
- The dashboard has no authentication. Keep it on `127.0.0.1`; `--allow-remote` exposes it to the network.
- It does not download or install updates by itself.

Read the profile and gate files before changing a strategy or a cost assumption. A green backtest is not a promise about future returns.
