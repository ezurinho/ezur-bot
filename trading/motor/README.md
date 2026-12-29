# Motor IA BTC

> Moved here from the [archived upstream repository](https://github.com/ezurinho/motor-ia-estrategias-btc). The full git history lives in this folder of ezur-bot.

Motor IA BTC is a local registry for BTC strategy research. It runs Python strategy specs, stores every result and shows the numbers in a dashboard.
It is paper-only research: there is no live order path, no broker connection and no real-money sizing.

Release 1.0.55 (2026-12-15) carries `MotorIA-Registry.exe`, `MotorIA-1.0.55-windows-x64.zip`, `LICENSE`, `RELEASE_NOTES.txt` and `SHA256SUMS.txt`. Download it from the [release page](https://github.com/ezurinho/motor-ia-estrategias-btc/releases/tag/v1.0.55).

## Install

Unzip the release and run `MotorIA-Registry.exe`. It serves the registry at `http://127.0.0.1:8787` and does not run a backtest.
The zip is the registry only. The runner needs a source checkout with Python 3.12, pandas, numpy and Node.js 22 for the JavaScript syntax check.

Serve the registry from a checkout:

```bash
python app/server.py --port 8787
```

The full check needs the market cache, about 50 MB and not in git. It reads the public monthly klines from Binance:

```bash
python research/load_data.py
```

## Use

Validate one spec without a backtest:

```bash
python runner/run_strategy.py --spec runner/specs/btc-trend-1d-donchian-40.json --dry-run
```

Run the sample fixture. It is synthetic and is never market evidence:

```bash
python runner/run_strategy.py --spec runner/specs/btc-mom-5m-ema-12-48.json --sample
```

Reproduce the sample numbers: two quiet runs, same digest, compared with the
committed pin `runner/sample_fingerprint.json`:

```bash
python runner/reproduce.py --bars 20000 --no-pin
python runner/reproduce.py --update
python runner/reproduce.py
```

`--sample-bars N` shortens the synthetic fixture (1000 to 120000 bars). The
result carries `result_digest`, a SHA-256 over data, metrics, stress,
robustness, benchmark, gates, verdict and equity; the clock, paths, Python
version and source hash stay out, so two runs on the same code match.

```bash
python runner/verify_all.py --quick
```

## Features

- Local registry with runs, strategies, gates and a browser dashboard.
- One engine for the spec, the data hash, the gates and the verdict.
- A flat dashboard at 1440 and 360 px, with a setup check.
- A count of the runs that clear every gate; a gate with no data is not a pass.
- An update strip with a six-hour cache; a failed check says `unknown`.
- Keyboard shortcuts: `?` opens the sheet, `/` searches runs, `t` switches the theme.
- **Copy summary** on a run page copies its verdict and numbers as plain text.

## Flags

The registry accepts `--port`, `--host`, `--allow-remote`, `--db`, `--version` and `--help`. The runner accepts `--spec`, `--sample`, `--sample-bars`, `--out`, `--cycle`, `--register`, `--dry-run`, `--quiet`, `--validation` and `--help`. The reproduction command accepts `--spec`, `--bars`, `--fingerprint`, `--update`, `--no-pin` and `--help`. The project check accepts `--quick` and `--help`. Full verification accepts `--quick`, `--report` and `--help`.

## Usage notice

The builds are unsigned, so Windows may warn. Keep the server on loopback: `--allow-remote` has no authentication.
There is no live trading path and the sample fixture is synthetic. Read `missing_artifacts` before treating a verdict as complete; a gate that could not run stays `null`.
Close the registry and delete the folder to remove it. In a read-only folder the database lives in `%LOCALAPPDATA%\MotorIA`.
