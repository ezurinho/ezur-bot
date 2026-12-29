# Interface and Laboratory Research — 11/23/2026

GitHub data taken on 2026-11-23 from the API (`stargazers_count`,
`pushed_at`, license). Nothing in this table is from memory.

| Project | ★ | Last push | License | Language | What does it contribute to ezur |
|---|---:|---|---|---|---|
| freqtrade/freqtrade | 57 173 | 2026-11-23 | GPL-3.0 | Python | Block backtest report, *enter/exit tag stats*, summary with Sharpe/Sortino/Calmar/SQN |
| OpenBB-finance/OpenBB | 75 651 | 2026-11-18 | NOASSERTION | Python | Consistency of data providers and “research” layer separate from trading |
| microsoft/qlib | 50 506 | 2026-11-04 | MIT | Python | Strict separation between dataset, model and evaluation |
| nautechsystems/nautilus_trader | 31 752 | 2026-11-23 | LGPL-3.0 | Rust | Research↔live parity with the same strategy implementation |
| mementum/backtrader | 23 783 | 2024-08-19 | GPL-3.0 | Python | Historical reference; frozen since 2024, not copied |
| hummingbot/hummingbot | 21 357 | 2026-11-20 | Apache-2.0 | Python | Multi-venue market making; limited native backtesting |
| quantopian/zipline | 20 264 | 2024-02-13 | Apache-2.0 | Python | Frozen; its lesson is the data *pipeline*, not the code |
| tradingview/lightweight-charts | 17 946 | 2026-11-18 | Apache-2.0 | TypeScript | What we already use for candles |
| polakowo/vectorbt | 9 917 | 2026-11-11 | NOASSERTION | Python | Vectorized parameter sweep; useful outside tick loop |
| ghostfolio/ghostfolio | 9 763 | 2026-11-22 | AGPL-3.0 | TypeScript | Portfolio UI: Benchmark, Allocation, Exposure X-ray |
| jesse-ai/jesse | 8 828 | 2026-11-17 | MIT | Python | Benchmark batch, *rule significance testing*, Monte Carlo |
| ranaroussi/quantstats | 7 906 | 2026-11-02 | Apache-2.0 | Python | Metrics report with benchmark and drawdown |
| Drakkar-Software/OctoBot | 6 973 | 2026-11-21 | GPL-3.0 | Python | Multi-device visual interface and backtesting from the UI |
| Superalgos/Superalgos | 5 816 | 2026-11-14 | Apache-2.0 | JavaScript | Strategy visualization as a graph |
| hudson-and-thames/mlfinlab | 4 973 | 2023-10-02 | NOASSERTION | Python | Purged CV; frozen, concept cited |

## Findings that change decisions

### 1. Batch comparison is the pattern, not the exception

Jesse documents *Benchmark* as “run batch backtests, compare across
timeframes, symbols, and strategies. Filter and sort results by key performance
metrics” (`README`, Benchmark section). vectorbt exists entirely for that. ezur
only knew how to run one strategy at a time from the CLI: the
laboratory with a comparison table is not an ornament, it is the function these
tools consider central.

**Adopted:** `POST /api/backtest/compare` + Lab view. **Not adopted:**
parameter optimization by brute force inside the server (vectorbt does
it better and outside the tick loop).

### 2. The verdict is separated from the metrics

Freqtrade prints a `SUMMARY METRICS` block with Sharpe, Sortino, Calmar and SQN
(`docs/backtesting.md`), and still leaves the decision to the operator. Jesse adds
significance tests and Monte Carlo **before** paper trading. The lesson
for ezur: gates G1–G14 are already that verdict; what was missing was
showing them along with the result, not in another document.

**Adopted:** gates with ✓/✗ and reason on the same backtest card, and
`verdict` in the history row. **Not adopted:** Monte Carlo and *rule
own significance* (requires N runs; the harness can launch them, but today
there is no candidate strategy that deserves that expense — it is declared).

### 3. Run traceability

Nautilus insists on “identical strategy implementations between research and
live deployment”; to affirm it, the run must be identified. In
ezur `run_id` was the prefix of the dataset hash: two strategies on the
same CSV shared an identifier.

**Adopted:** unique `run_id` per run, `dataset_id` as content hash,
`config_hash` of the effective settings and `run_group` for comparisons.
**Not adopted:** state persistence in Redis (Nautilus) — here the state is
SQLite and already survives restarts.

### 4. Portfolio interface teaches exposure, not just profitability

Ghostfolio (9,763 ★) organizes the screen around mapping, benchmark, and
"X-ray" exposure. ezur teaches P&L but not *how much of the result comes from a
single instrument or single day*. `stats.by_side` and `top5_share` already exist in
the backend and they were not seen.

**Adopted:** R histogram for real buckets and visible concentration in
Statistics. **Not adopted:** benchmark against index — current profile is a
only crypto pair 24/7 and comparing it against SPY would be a made up comparison.

### 5. Frozen things are not copied

backtrader (last push 2024-08-19), zipline (2024-02-13) and mlfinlab (2023-10-02)
still have stars and still appear on lists. They do not enter: the criterion
is activity, not popularity.

## What is being implemented tonight (and why)

| Function | Origin of the idea | Destination file |
|---|---|---|
| single `run_id` + `config_hash` + `run_group` | Nautilus / audit | `server/backtest.py`, `server/experiments.py` |
| Compare N strategies on a dataset | Jesse Benchmark, vectorbt | `server/api.py`, `Lab` view |
| Gates next to the result | Freqtrade summary + ezur G1–G14 | `Lab` view |
| Histogram of R and concentration | Ghostfolio/QuantStats | `pages/Stats.tsx` |
| Shortcuts and palette help with actions | terminal pattern | `components/Shortcuts.tsx` |
| Test alert from UI | real operation | `POST /api/alerts/test` |

## What we decide not to do

- Copy the QuantStats HTML report: it is a disguised PDF and cannot be
  filter. Live tables are preferred.
- Copy the Superalgos strategy graph: nice, but a Python plugin
  with tests it is more honest than a canvas that has to be interpreted.
- Copy Jesse's MCP assistant: there is already an agent in this terminal; double
  the AI layer inside the product does not improve the measurement.
