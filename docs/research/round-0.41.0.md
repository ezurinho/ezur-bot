# Round 0.41.0: real funding on the unseen-coin holdout, nested walk-forward, full-engine audit and serial search

Date: 2027-01-01. Previous round: [round-0.40.0.md](round-0.40.0.md)
(unseen-coin holdout, look-ahead and recursive analyzers, train-only search).
This round ships no strategy change. It gives the 9 unseen holdout coins real
Binance funding CSVs, re-runs the holdout, adds a nested walk-forward that
chooses the base params inside each train window only, audits the order path of
the real engine for look-ahead, adds a serial refine mode to the parameter
search, and shows the new blocks in the gate and the dashboard.

## 1. Unseen-coin holdout with real funding and per-coin diagnostic (`server/oos.py`, `config/walk-forward-holdout.json`)

The 0.40.0 holdout charged no funding on the 9 unseen OKX 4h coins because no
funding file existed for them. This round adds the real Binance funding CSVs
for all 9 coins (ADA, AVAX, BNB, DOGE, DOT, ETC, LINK, LTC, NEAR), fetched
from `data.binance.vision` from each listing month to 2026-11-30, with their
manifests (`data/funding/{SYM}USDT_funding_binance.csv` and `.manifest.json`).
`holdout_settings` now points `execution.funding_files` at those files (a coin
without a file would pay no funding) and `coin_breakdown` adds a per-coin
diagnostic block. The window (2024-01-01 to 2026-12-01), the three yearly
folds, the costs (5 bps taker per side, one tick, the half spread, real OKX
contract sizes) and the frozen rule are unchanged.

| Profile | PF | Trades | Win rate | Net | Max DD | Fees | Funding |
|---|---|---|---|---|---|---|---|
| Shipped (combined) | 1.421 | 328 | 31.7% | 5,179.61 | 1,991.99 (7.97%) | 507.79 | -306.09 |
| Frozen baseline | 1.313 | 506 | 29.8% | 9,154.48 | 5,439.38 (21.76%) | 1,203.04 | -710.11 |

Folds (shipped): 2024 PF 1.68 (103 trades, +2,679.15, DD 1,428.02), 2025 PF
1.105 (120 trades, +399.15, DD 1,254.07), 2026 PF 1.461 (105 trades,
+2,101.31, DD 1,991.99). Folds (baseline): 2024 PF 1.576 (163 trades,
+5,356.35, DD 3,836.73), 2025 PF 1.208 (179 trades, +1,917.95, DD 2,850.68),
2026 PF 1.176 (164 trades, +1,880.18, DD 5,439.38).

**Verdict: confirmed.** The frozen rule (at least 40 trades, PF at least 1.335,
positive net, PF above the baseline) now passes on the 9 unseen coins: PF 1.421
over 328 trades, net 5,179.61, against the baseline PF 1.313 over 506 trades.
No profile change ships and nothing is tuned from this result.

Per-coin breakdown, diagnostic only (shipped profile; no choice uses it):

| Coin | Trades | PF | Net | Funding |
|---|---|---|---|---|
| ADA | 45 | 1.864 | 1,158.00 | -20.81 |
| AVAX | 45 | 0.326 | -1,168.83 | -33.82 |
| BNB | 40 | 2.218 | 1,553.82 | -32.38 |
| DOGE | 39 | 3.164 | 3,167.79 | -77.88 |
| DOT | 38 | 0.653 | -369.12 | -15.09 |
| ETC | 30 | 0.911 | -100.40 | -19.44 |
| LINK | 33 | 2.238 | 1,649.65 | -67.78 |
| LTC | 31 | 0.337 | -1,451.87 | -26.16 |
| NEAR | 27 | 1.949 | 740.56 | -12.74 |

What changed against 0.40.0, stated plainly:

- Real funding adds the funding cash flow on every trade and turns on the
  shipped default funding filter (`risk.max_funding_bps_8h` 3.0) on these 9
  coins, which were not in the per-coin `funding_filter_bps` map. The filter
  cuts the number of trades (341 to 328) and the losses, and the shipped
  profile's PF rises from 1.197 to 1.421 while the baseline's rises from 1.174
  to 1.313.
- The 2025 fold is still below the bar (PF 1.105) and the per-coin spread is
  wide: DOGE PF 3.164 and BNB 2.218 against AVAX 0.326 and LTC 0.337. Five
  coins make money (ADA, BNB, DOGE, LINK, NEAR), four lose (AVAX, DOT, ETC,
  LTC).
- Caveats: the 9 coins were part of the older 28-coin base strategy research
  (unseen for the 0.39.0 ideas, not for the base strategy params); each fold is
  its own 25,000 account, so the total compounds nothing and the max drawdown
  is the worst fold; the sealed holdout from 2026-12-01 stays closed.
- The per-coin table is a diagnostic, not a selection: no coin is dropped and
  no profile changes.

`holdout_settings` accepts `funding`, `run_holdout` passes the funding files
into every window and the cache key, `check_holdout` validates the per-coin
breakdown (labels match the coins, keys present, trades sum to the total), and
the gate summary carries `funding_files` and `by_coin`.

## 2. Nested walk-forward (`server/nested.py`, `config/walk-forward-nested.json`)

The 0.39.0 walk-forward compared 2 values per idea on one train window and
then shipped the combined profile. A cleaner test asks: if the base strategy
params are chosen inside each train window only, does the choice beat the
frozen baseline on the next unseen period? `server/nested.py` does that with 4
pre-registered base-param candidates:

- `shipped_base`: the shipped profile overrides, no base-param change.
- `fast_channel`: channel 20, filter 150, slope 10 bars, bandwidth above 3.0%,
  ATR above 0.5% of close, SMA(50) separation 0.5%, fast SMA 50.
- `slow_wide`: channel 40, filter 200, slope 20 bars, bandwidth above 2.0%,
  ATR above 0.9%, separation 0.3%, fast SMA 50.
- `loose_trend`: channel 30, filter 200, slope 5 bars, bandwidth above 2.0%,
  ATR above 0.2%, separation 0.2%, fast SMA 20.

Each fold has a two-year train window and the next unseen period as test:
2024 fold train 2022-01-01 to 2024-01-01, test 2024; 2025 fold train
2023-01-01 to 2025-01-01, test 2025; 2026 fold train 2024-01-01 to
2026-01-01, test 2026-01-01 to 2026-12-01. The candidate with the best train
profit factor (net as tie-break) is frozen and runs once on the test window;
the frozen baseline profile (`config/walk-forward-baseline.json`) runs on the
same test window. Each fold is judged with the same frozen rule (at least 40
trades, PF at least 1.335, positive net, PF above the baseline), and the
combined test result across the folds is judged with the same rule against the
combined baseline. `check_nested` validates the grid, the windows, the train
choice, the metrics and the verdict.

Train windows (PF, trades, net):

| Fold | shipped_base | fast_channel | slow_wide | loose_trend | Chosen |
|---|---|---|---|---|---|
| 2024 | 2.959 (146, 12,638.43) | 2.043 | 2.701 | 2.830 | shipped_base |
| 2025 | 4.166 (137, 26,186.76) | 3.363 | 3.967 | 4.144 | shipped_base |
| 2026 | 2.584 (155, 11,405.36) | 2.480 | 2.529 | 2.523 | shipped_base |

All three folds chose the shipped base params (`grid[0]`): the alternative base
params never won a train window on profit factor.

Test results (judged once):

| Fold | Nested PF | Trades | Net | Max DD | Fees | Funding | Baseline PF | Baseline trades | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| 2024 | 3.898 | 67 | 9,195.95 | 1,144.36 (4.58%) | 187.94 | -377.62 | 4.258 | 110 | rejected |
| 2025 | 1.586 | 87 | 1,633.50 | 871.00 (3.48%) | 172.87 | -49.85 | 1.314 | 148 | accepted |
| 2026 | 2.711 | 68 | 5,330.64 | 1,226.40 (4.91%) | 207.46 | -35.31 | 3.008 | 114 | rejected |

Combined test result: nested OOS PF 2.780, 222 trades, win 30.2%, net
16,160.09, max DD 1,226.40 (4.91%), fees 568.28, funding -462.78; frozen
baseline OOS PF 2.813, 372 trades, win 32.5%, net 49,396.40, max DD 3,276.86
(13.11%), fees 1,996.56, funding -1,249.10. Folds passed: 1/3. **Verdict:
rejected** (PF 2.780 is above the 1.335 bar and the net is positive, but it is
not above the baseline 2.813). No profile change ships.

Honest reading: the shipped base params held up as the best train choice in
all three windows, and the nested result is close to the baseline on profit
factor (2.780 against 2.813) with a third of the drawdown (4.91% against
13.11%), lower fees and far fewer trades (222 against 372). But the frozen rule
asks for a profit factor above the baseline, and the edge does not clear it.
The baseline is the profile as it shipped before the 0.39.0 walk-forward round
(0.38.0), with bigger positions and more trades.

## 3. Full-engine look-ahead audit (`server/strategy_audit.py`)

The 0.40.0 look-ahead analyzer replayed the strategy through `evaluate`, not
through the full order engine. `engine_lookahead_analysis` now runs the real
portfolio engine on a synthetic market (`ENGINE_COINS`: BTC plus peers, a
funding CSV per coin) twice: on the full bars and on bars cut at a cutoff, with
`server.market.macro.macro_series` truncated at the same cutoff. Every trade
closed at or before the cutoff and the equity prefix must match exactly; the
first mismatch fails the audit. A canary strategy (`EngineLeakCanary`) bends its
stop with the last macro point so the truncated run changes the fills; the
audit fails unless the analyzer catches it (`engine_caught`), so a green engine
audit means the check is alive.

- Fast mode (repo agent check, 402 bars, 1 cutoff at 0.75, 4.7 s): the engine
  made 6 closed trades and the trades and equity match on full and truncated
  data; the engine canary is caught. `run_audit` ok now requires the engine
  audit and the engine canary.
- Full mode (2962 bars with the shipped warmup, 53.97 s): 6961 look-ahead
  outputs match at 3 cutoffs, 2962 state outputs repeat, 180 recursive outputs
  match, 88 of 89 indicator probes converge (`price_volume_trend` stays
  recursive), the engine audit (760 bars, cutoffs at 50%, 70% and 85%) matched
  32 closed trades and the equity curve, and all three canaries are caught.

The audit also keeps the 0.40.0 checks: in fast mode, 945 look-ahead bar
outputs, 402 state outputs, 120 recursive outputs and 87 of 89 indicator
probes converge (`klinger` and `price_volume_trend` depend on the history
start).

## 4. Serial parameter search (`server/param_search.py`)

`run_parameter_search` gains a `serial` mode: first a coarse random or grid
pass (`--count N`, `--seed S`), then up to `--refine K` one-parameter neighbor
moves around the best coarse candidate (deduped against the candidates already
run, each neighbor inside the declared space). `check_search` validates the
coarse and refine counts, that the refine moves sit around the best coarse
candidate and that each refine candidate changes exactly one parameter.
`refine_candidates` and `neighbor_values` are the public helpers.

Real run (`--mode serial --count 4 --seed 41 --refine 4`, train 2022-01-01 to
2024-01-01, test 2024-01-01 to 2025-01-01 = the 2024 fold inside the used
5-coin window, baseline fold PF 4.258 over 110 trades):

- Coarse random candidates (seed 41): grid[0] train PF 1.687 (123 trades, net
  6,285.74); grid[1] PF 2.428 (159 trades, 10,665.97, best coarse: channel 20,
  filter 150, slope 5, bandwidth above 4.5%, ATR above 0.2%, separation 0.2%,
  fast SMA 50, vol target 0.30, max cost 0.10 R, 3-loss pause 480 minutes, 2%
  daily cap); grid[2] PF 2.337 (185 trades, 19,730.60); grid[3] PF 2.176 (249
  trades, 22,556.49).
- Refine moves around grid[1]: channel 30 (grid[4] PF 2.728), filter 100
  (grid[5] PF 2.139), filter 200 (grid[6] PF 2.866, best: 155 trades, net
  12,299.75, max DD 6.43%), slope 10 bars (grid[7] PF 2.300).
- Chosen on train: grid[6] (filter 200). Test (2024 fold, judged once): PF
  3.556, win 27.63%, net 8,839.81, 76 trades, max DD 766.18 (3.06%), fees
  187.31, funding -377.24. Verdict: **rejected** (PF 3.556 is not above the
  frozen baseline 4.258). Nothing ships: the test fold is inside the used
  window, so this is a live test of the serial search tool and a data point
  only.

## 5. Gate, dashboard and repo agent

- `GET /api/gate` and `python -m server.oos gate` add a `nested` block
  (`pf_oos`, `trades`, `net`, `fees`, `funding`, `max_drawdown_pct`,
  `baseline_pf_oos`, `baseline_trades`, `folds_passed`, `folds_total`,
  `verdict`, `reason`, per-fold rows) and append "; nested walk-forward PF
  2.78 on 222 trades (rejected)" to the verdict line. The `holdout` block adds
  `funding_files` and the per-coin `by_coin` rows.
- The Simple home gate card shows the holdout funding line, the per-coin
  diagnostic list (`data-gate-holdout-coin` rows) and the nested block
  (`data-gate-nested` with verdict chip, line and note). New frontend tests in
  `frontend/src/__tests__/gate-410.test.tsx`.
- The repo agent gets a 23rd check, `nested_walk_forward` (reads
  `config/walk-forward-nested.json` and fails when a base param was not chosen
  on train only, the train window leaks into the test window or a verdict
  breaks the rule), a `flag_nested_walk_forward` action (base 0.88) and a
  `verify_nested_walk_forward` fallback (base 0.004, the fourteenth verify
  action). The strategy audit check now also covers the engine order path.
- The installer bundles `config/walk-forward-nested.json` and the 9 holdout
  funding CSVs.

## 6. Tests

- `tests/test_oos.py`: holdout funding files and settings, per-coin breakdown
  and validation, funding in the cache key, the gate `nested` block, the
  committed result.
- `tests/test_nested.py` (new): grid and folds, train-only choice, window
  checks, a fake-engine nested run, rejections, `check_nested` (lying verdict,
  look-ahead, wrong grid, profile change), budget and cache resume, the CLI
  and the committed result.
- `tests/test_strategy_audit.py`: engine audit on the shipped strategy, engine
  canary caught, funding leak monkeypatch (a funding schedule that reads
  future data fails the engine audit), fast audit engine assertions, CLI and
  the committed report.
- `tests/test_param_search.py`: serial counts, refine candidates, one-parameter
  neighbors, `check_search` rejections and the CLI.
- `tests/test_repo_agent.py`: 23 checks, 14 verify actions, the nested
  walk-forward check (passing, failing, raising), the flag action and the
  verify fallback.
- Full Python suite: see the final test count in the release commit (the
  numbers are recorded in `.agent/memory.json`); frontend suite and build
  pass.

## 7. Limits

- The holdout result now passes the rule with real funding, but the 2025 fold
  is below the bar (1.105), the coin spread is wide (AVAX 0.326 to DOGE 3.164),
  the 9 coins are not unseen for the older base strategy research, and the
  three folds are separate 25,000 accounts. The verdict is a validation, not a
  promise.
- The nested walk-forward uses 4 pre-registered base-param candidates and
  reuses the 5-coin 2024-2026 window; the shipped base params won all three
  train windows, so the nested test is close to the baseline but does not beat
  it on profit factor. No profile changes.
- The engine audit runs on a synthetic 420-bar market with a funding CSV per
  coin; it checks the order path for future data leaks, not the full 28-coin
  history.
- The serial search real run is one small fold inside the used window; nothing
  ships from it.
- Paper only: no real money until the 40-trade forward test passes.
