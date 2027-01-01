# Round 0.40.0: unseen-coin holdout, look-ahead and recursive analyzers, train-only search

Date: 2027-01-01. Previous round: [round-0.39.0.md](round-0.39.0.md) (walk-forward
validation, accepted combined profile). This round adds no strategy change: it
tests the 0.39.0 profile on coins nobody used for the 0.39.0 ideas, adds the two
Freqtrade analyzers this repo was missing, and adds a general train-only
parameter search.

## 1. Unseen-coin holdout (`server/oos.py`, `config/walk-forward-holdout.json`)

The 0.39.0 walk-forward chose the ideas on 5 coins (BTC, ETH, FIL, SOL, XRP) and
the sealed holdout from 2026-12-01 stays closed. So the only clean unseen data
left for the 0.39.0 ideas is the **other 9 OKX 4h coins**: ADA, AVAX, BNB, DOGE,
DOT, ETC, LINK, LTC and NEAR. The shipped profile (the accepted combined idea)
and the frozen baseline (`config/walk-forward-baseline.json`) run on those 9
coins over the same test window (2024-01-01 to 2026-12-01), split into three
yearly folds so one fold fits the runner time limit (each fold is its own
portfolio window with fresh 25,000 equity; the total sums the folds and keeps
the worst fold drawdown).

Costs are the shipped ones: 5 bps taker per side, one tick of slippage, the
half spread and real OKX contract sizes from `data/okx/contract_specs.json`.
No funding CSV exists for these 9 coins, so funding is 0.00; that flatters both
profiles equally.

| Profile | PF | Trades | Win rate | Net | Max DD | Fees | Funding |
|---|---|---|---|---|---|---|---|
| Shipped (combined) | 1.197 | 341 | 31.7% | 2,413.97 | 2,001.23 (8.0%) | 506.97 | 0.00 |
| Frozen baseline | 1.174 | 518 | 29.9% | 4,946.29 | 5,436.90 (21.75%) | 1,170.34 | 0.00 |

Folds (shipped): 2024 PF 0.95 (114 trades, -193.87), 2025 PF 1.122 (121 trades,
+465.38), 2026 PF 1.47 (106 trades, +2,142.45). Folds (baseline): 2024 PF 1.103
(174 trades, +883.00), 2025 PF 1.222 (179 trades, +2,045.55), 2026 PF 1.189
(165 trades, +2,017.74).

**Verdict: weak.** The shipped profile's profit factor on the 9 unseen coins is
1.197, below the 1.335 gate bar (and below the 5-coin test PF 2.634). It does
beat the frozen baseline on profit factor (1.197 against 1.174), cuts the
drawdown (8.0% against 21.75%), the fees (506.97 against 1,170.34) and the
number of trades (341 against 518), and it is positive overall and in 2 of 3
folds, but the edge is thin and 2024 was a losing year. The same frozen rule
(40 trades, PF at least 1.335, positive net, PF above the baseline) fails on the
profit factor and net (2,413.97 against 4,946.29).

Caveats, stated plainly:

- The 9 coins were part of the older 28-coin research for the base strategy
  (channel_trend 4h), so they are unseen for the 0.39.0 ideas but not for the
  base strategy parameters.
- No funding CSV for these coins: funding is 0.00 on both sides.
- Each fold is a separate 25,000 account, so the total compounds nothing and
  the max drawdown is the worst fold, not a single continuous curve.
- The sealed holdout (2026-12-01 to 2027-05-31) stays closed.

Nothing new was accepted from the used 5-coin window and no profile changed.
The honest reading: the 0.39.0 combined profile is better than the frozen
baseline on unseen coins but does not clear the gate bar there; the paper
forward test (40 trades, PF above 1.335) remains the real gate.

`GET /api/gate` and `python -m server.oos gate` now carry a `holdout` block
(coins, window, PF, trades, net, drawdown, fees, funding, baseline PF, verdict)
and the verdict line adds "unseen-coin holdout PF 1.197 on 341 trades (weak)".
The repo agent check `oos_validation` still guards the 5-coin result; the
holdout has its own `check_holdout` validator (`python -m server.oos holdout`
writes and validates `config/walk-forward-holdout.json`).

## 2. Look-ahead and recursive-indicator analyzers (`server/strategy_audit.py`)

Freqtrade ships two analyzers this repo did not have. Both are now real checks
with tests, a CLI and a repo agent check:

- **Look-ahead analyzer** (`lookahead_analysis`): replays the strategy bar by
  bar with the engine's data shape (the primary sees only closed bars; peers
  and the macro context are passed whole, like the single-symbol backtest), then
  replays it again on data cut at 60%, 80% and 95% of the bars. Every output at
  or before the cutoff must match the full run. A strategy that reads the last
  macro point, a peer's last bar or any other future data changes its output
  when the future bars are removed and fails with the first timestamp.
- **State check** (`state_analysis`): replays twice with the same strategy
  instance; the output must not depend on past calls.
- **Recursive-indicator analyzer** (`convergence_analysis`): replays the
  strategy on the full history and on suffixes that drop the first 120, 240 and
  360 bars; the outputs at the last bars must not change with the start of the
  history. `indicator_convergence` does the same at the library level for 89
  indicator probes with fixed parameters and compares values with a relative
  tolerance of 0.1% (absolute 1e-6).
- **Canaries**: the audit also runs a strategy that peeks at the last macro
  point and a strategy seeded with the first bar of its history; the audit
  fails when the analyzer does not catch them, so a green audit means the
  check is alive.

Results on the shipped `channel_trend` profile:

- Fast mode (repo agent check, 402 bars, 0.7-0.9 s): 945 look-ahead bar
  outputs match at 3 cutoffs; 402 state outputs repeat exactly; 120 recursive
  outputs match on 3 suffixes; 87 of 89 indicator probes converge, the two
  non-convergent ones are `klinger` (short history) and `price_volume_trend`;
  both canaries caught.
- Full mode (`python -m server.strategy_audit run --full`, 2962 bars with the
  shipped 2402-bar warmup, 55.8 s): 6961 look-ahead outputs match; 2962 state
  outputs repeat; 180 recursive outputs match; 88 of 89 indicator probes
  converge; `price_volume_trend` stays recursive.

The two recursive indicators found are honest library findings:
`price_volume_trend` compares the cumulative PVT level with its SMA, so the
value depends on where the history starts; `klinger` accumulates the volume
force from the first bar, so it converges slowly on short histories. The
shipped profile uses neither (their modes are off), and the required probes for
the shipped filters (highest/lowest 30, ATR 14, SMA 50/200, ADX 14) all
converge exactly. A buggy strategy that reads the future or a badly seeded
indicator fails the audit in the tests.

The repo agent gets a 22nd check, `strategy_audit`, a `flag_strategy_audit`
action (base 0.86) and a `verify_strategy_audit` fallback (base 0.005, the
thirteenth verify action), so a strategy that peeks at the future or depends on
the history start fails the agent cycle.

## 3. General train-only parameter search (`server/param_search.py`)

The 0.39.0 walk-forward compared 2 values per idea by hand. `server/param_search.py`
is a general search instead: a space of dotted parameter paths to choices or
ranges (strategy, risk and portfolio knobs), grid or random mode with a seed,
the same `build_settings`, the same cached `run_window` and the same frozen
judge rule. Every candidate runs on the train window only; the value with the
best train profit factor (net as tie-break) is frozen and runs once on the test
window, then `judge_idea` accepts or rejects it against the frozen baseline.
`check_search` validates the result (train ends before test starts, chosen on
train, chosen overrides and train metrics match, one test judgment, verdict
follows the rule).

Real run (4 random candidates, seed 40, train 2022-01-01 to 2024-01-01, test
2024-01-01 to 2025-01-01 = the 2024 fold of the 5-coin test window, baseline
fold PF 4.258 over 110 trades):

- Train (2022-2024), 4 random candidates (seed 40): grid[0] PF 2.136, net 5,698.95, 144 trades, max DD 4.54%; grid[1] PF 1.938, net 7,836.13, 175 trades, max DD 5.18%; grid[2] PF 2.483, net 8,681.02, 132 trades, max DD 7.31%; grid[3] PF 2.663, net 12,403.61, 132 trades, max DD 8.89%.
- Chosen on train: grid[3], channel 40, filter 200, slope 20 bars, Bollinger bandwidth above 2.0%, ATR above 0.9% of close, SMA(50) separation 0.3%, volatility target 0.40, max cost 0.18 R, no loss-streak pause, 120-minute cooldown, 2% daily loss cap.
- Test (2024 fold, judged once): PF 3.961, win 27.42%, net 12,011.45, 62 trades, max DD 1,259.94 (5.04%), fees 205.06, funding -486.07. The frozen baseline 2024 fold is PF 4.258 over 110 trades (net 26,141.31).
- Verdict: **rejected** (PF 3.961 is above the 1.335 gate bar and positive, but not above the frozen baseline 4.258). Nothing ships.

The 2022-2024 train slice and the 2024 fold test were used because the runner
kills a process at about 110 seconds: the full 2020-2024 train window takes
87-102 seconds per candidate and the full 2024-2026 test window takes 87-120
seconds, so a multi-candidate search over them is not feasible in light mode.
The result is a live test of the search tool and a data point only: the test
fold is inside the used 5-coin window, so **nothing ships from it**. A change
would need the same train-only choice and a pass on the unseen-coin holdout.

## 4. Tests

- `tests/test_oos.py`: holdout settings on the 9 unseen coins (contract sizes,
  primary ADA, fixed list, deep copy), the coin item fallback, the fake-engine
  holdout run (6 windows, confirmed and weak verdicts, folds, fees and
  funding), `check_holdout` (lying verdict, wrong coins, sealed window, missing
  folds, rule mismatch), budget and cache resume, the gate block with the
  holdout summary, the holdout CLI and the committed `config/walk-forward-holdout.json`.
- `tests/test_strategy_audit.py`: synthetic market determinism, fingerprint,
  replay shape, look-ahead on the shipped strategy and the macro canary, peer
  peek without time slicing, stateful strategy, convergence on the shipped
  strategy and the recursive canary, short-suffix skip, indicator probes and
  bad seeds, `_values_close`, fast audit, CLI.
- `tests/test_param_search.py`: space expansion (choices and ranges), override
  grouping, grid order and cap, deterministic distinct random candidates,
  train-only choice and one test judgment, rejection paths, baseline fold
  selection, `check_search`, budget and cache resume, CLI.
- `tests/test_repo_agent.py`: 22 checks, 13 verify actions, the strategy audit
  check (passing, failing, raising), the flag action and the verify fallback.
- Full Python suite: 2970 tests: 2959 passed, 11 skipped, 0 failed (plus 181 frontend test files, 1199 tests passed).

## 5. Limits

- The unseen-coin holdout covers 9 coins with no funding data and 3 separate
  yearly accounts; it is a weak result, not a promise in either direction.
- The look-ahead analyzer replays the strategy through `evaluate`, not through
  the full order engine; the order path is covered by the backtest tests.
- The recursive analyzer flags two library indicators as history-dependent;
  they stay in the library with their modes off.
- The real search is small (4 candidates) and uses a 2-year train slice and the
  2024 fold for the runner time limit; the general tool is ready for a longer
  run outside light mode.
- Paper only: no real money until the 40-trade forward test passes.
