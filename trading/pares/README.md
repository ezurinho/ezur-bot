# Pares

> Moved here from the archived `ezurinho/pares` repository. The full git history lives in this folder of ezur-bot.

Pares is a research tool for crypto pairs: a reproducible data lake, a quality gate and a paper-only walk-forward.
It is not a trading bot. It has no live order path and it never sends an order.

Release [0.2.61](https://github.com/ezurinho/pares/releases/tag/v0.2.61) (2026-12-15) shows the first two lines of what changed under the update strip, from the release body or the running version's own changelog, and keeps the 0.2.59 build contents: it carries `pares.exe`, `Pares-0.2.59-windows-x64.zip`, `LICENSE`, `RELEASE_NOTES.txt` and `SHA256SUMS.txt`. Unzip it and run `pares.exe serve`, or check the files against `SHA256SUMS.txt` first.

## Install

Requires Python 3.12 or 3.13 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync --extra dev
```

The Windows build needs no Python: unzip `Pares-0.2.59-windows-x64.zip` and run `pares.exe serve`.

## Use

```bash
uv run pares backfill --from 2023-01-01 --timeframe 1h
uv run pares verify-data
uv run pares screen --from 2023-01-01 --days 180
uv run pares walkforward --windows 12
uv run pares serve
```

`backfill` is resumable. The lake and reports live in `data/`, outside git. The dashboard runs at `http://127.0.0.1:8088`. `uv run pytest` runs the tests, `uv run ruff check .` runs the lint gate and `uv run pares --version` prints the release. The other commands are `instruments`, `stability`, `positive-control`, `evidence` and `carry`. `uv run pares update-check` reads the latest public release and compares it; `--force` skips the six-hour cache and `--json` prints the same status as one JSON object.

## Features

- Data health band: quality, latest candle, walk-forward day and saved screen, each with a plain word.
- Setup score out of five saved facts, with the first gap in words. **Check my setup** returns the same score.
- Evidence verdict: positive windows at 1x and 5x cost, with `evidence holds`, `cost fragile`, `no edge`, `cost unknown`, `thin sample` or `no study`.
- Focus pair from the saved screen, with beta, half-life, BH q and EG p.
- Walk-forward chart and table, the cost split by symbol, the longest losing run and the worst window.
- Coverage calendar: one cell per UTC day, and a missing day stays missing.
- Paper stamp in the topbar, numbered sections and a flat skin with no gradient or shadow, readable at 360 px.

## Flags

- `backfill`: `--timeframe`, `--from`, `--to`, `--markets`, `--symbols`, `--max-symbols`, `--funding`, `--no-funding`, `--venue`, `--config-dir`.
- `verify-data`: `--timeframe`, `--cross-venue`, `--no-cross-venue`, `--json`, `--config-dir`.
- `instruments`: `--venue`, `--config-dir`.
- `screen`: `--from`, `--days`, `--market`, `--venue`, `--min-corr`, `--fdr-q`, `--min-obs`, `--symbols`, `--exclude`, `--snapshot`, `--universe-filter`, `--no-universe-filter`, `--top`, `--save`, `--no-save`, `--config-dir`.
- `serve`: `--host`, `--port`, `--config-dir`, `--allow-remote`, `--public-host`.
- `positive-control` accepts `--beta`, `--half-life`, `--is-days`, `--kill`, `--no-kill`, `--oos-days`, `--seed`, `--spread-sd`, `--step-days` and `--windows`. `stability` accepts `--grid`, `--no-grid`, `--null-reps`, `--output`, `--placebo-reps`, `--power-pair`, `--power-reps`, `--report`, `--seed`, `--step` and `--windows`.
- `walkforward` adds `--bootstrap-block-days`, `--bootstrap-reps`, `--cost-scale`, `--is-days`, `--kill`, `--no-kill`, `--null-reps`, `--oos-days`, `--report`, `--seed`, `--step-days`, `--subuniverse` and `--windows`.

## Paper only

There is no live order path, and `live_enabled` cannot be turned on without explicit out-of-band approval. The tool does not claim an edge, does not invent missing data and does not give investment advice. The strategy rules, costs and universe are in `config/`: a change there changes the research result, not a position.

## Verify

Read [docs/VERIFY.md](docs/VERIFY.md) to check a setup or a paper study. Releases before round 47 were published by GitHub Actions; from round 47, ezurinho publishes each release.

MIT license.
