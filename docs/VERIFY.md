# Verify this build

1. Start `MotorIA-Registry.exe`.
2. Open `http://127.0.0.1:8787`.
3. Press **Check my setup** in the top bar.
4. The screen must show the installed version, newer release, browser, registry, what is missing and the last error.
5. `Browser: connected` and a run count mean the local page reads the registry.
6. If `Registry: not loaded`, the server is not serving `/api/state`; open the page from the running exe.

The check reads the local registry. It does not run a backtest and does not change a run.

The one step that needs your files: download the BTC 5m cache with `python research/load_data.py` before a full check. The quick check does not need it.
