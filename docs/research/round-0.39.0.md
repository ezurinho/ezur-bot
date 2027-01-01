# Round 0.39.0: honest out-of-sample walk-forward validation, real fees and funding

Paper research only. No account, no key, no order. This round adds a
reproducible walk-forward check to ezur-bot: every idea is chosen on a train
window and judged once on a test window with the shipped costs (5 bps taker
per side, one tick of slippage, the half spread and the real Binance funding
CSVs for BTC, ETH, SOL and XRP). The result is saved in
`config/walk-forward.json`, the repo agent fails when it is missing or breaks
its own rule, and the real-money gate now shows the closed paper trades and
the out-of-sample profit factor together.

- Command: `python -m server.oos run` (writes `config/walk-forward.json`), `python -m server.oos show`, `python -m server.oos gate`
- Module: `server/oos.py`; result: `config/walk-forward.json`; baseline profile: `config/walk-forward-baseline.json` (the 0.38.0 shipped profile, frozen so a rerun stays reproducible after the accepted ideas ship)
- Window: train 2020-01-01 to 2024-01-01, test 2024-01-01 to 2026-12-01, three yearly folds (2024, 2025, 2026); 5 coins (BTC, ETH, FIL, SOL, XRP); `channel_trend` 4h
- Rule: the best train profit factor (net as tie-break) is frozen on train; an idea is accepted only when the test window has at least 40 trades, a profit factor of at least 1.335, a positive net and a profit factor above the baseline
- Repo agent: new `oos_validation` check (21 checks total), `flag_oos_validation` action (base 0.9) and `verify_oos_validation` fallback (base 0.01, twelve verify actions)
- Gate: `python -m server.oos gate` and `GET /api/gate`

## Baseline (0.38.0 shipped profile, frozen)

| Window | PF | Trades | Win rate | Net | Max DD | Fees | Funding |
|---|---:|---:|---:|---:|---:|---:|---:|
| Train 2020-2024 | 2.132 | 250 | 34.0% | 32,154.35 | 5,338.67 (21.35%) | 1,768.87 | -1,676.13 |
| Test 2024-2026 | 2.453 | 370 | 32.7% | 71,515.65 | 7,296.93 (29.19%) | 3,613.57 | -1,542.08 |

Test folds: 2024 PF 4.258 over 110 trades, net 26,141.31; 2025 PF 1.367
over 148 trades, net 6,738.90; 2026 PF 2.693 over 112 trades, net 38,635.44.
All three folds are positive, but 2025 is thin (PF 1.367).

## What was tested

| Idea | Grid (chosen value in bold) | Train PF | Test PF | Test trades | Test net | Test win rate | Test max DD | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Regime filter: BB width above 3% or 5%, ATR% above 0.5% or 0.8%, slope 10 or 20 bars, SMA(50) separation 0.5% or 1.5% | **grid 0: BB width above 3%, ATR% above 0.5%, slope 10, SMA separation 0.5%**; grid 1: 5%, 0.8%, 20, 1.5% | 2.844 (grid 0) vs 2.041 (grid 1) | 2.605 | 223 | 37,386.40 | 30.5% | 3,745.00 (14.98%) | **accepted** |
| Volatility target 30% or 60% (the shipped profile uses 48%; the portfolio target sets `risk.sizing` to `vol_target`) | **grid 0: 30%**; grid 1: 60% | 2.288 vs 1.968 | 2.674 | 373 | 39,065.21 | 32.2% | 3,320.77 (13.28%) | **accepted** |
| Circuit breakers: pause after 2 or 3 losses in a row (240 or 480 min) and cut the daily loss gate from 2% to 1% | **grid 0: 2 losses, 240 min, 1% daily**; grid 1: 3 losses, 480 min, 1% daily | 2.162 vs 2.162 (the 1% daily cap dominates; the streak brake never fires in train) | 2.493 | 368 | 69,035.15 | 31.8% | 6,909.12 (27.64%) | **accepted** |
| Fee-aware minimum edge: round-trip cost at most 4% or 2% of R (`max_cost_r`) | grid 0: 0.04; **grid 1: 0.02** | 1.907 vs 1.909 | 2.164 | 268 | 16,689.64 | 32.8% | 2,222.07 (8.89%) | rejected: PF 2.164 not above the baseline 2.453 |
| Triple barrier: close at market after 42 or 84 bars (`max_hold_bars`) | grid 0: 42; **grid 1: 84** | 1.893 vs 2.135 | 2.313 | 373 | 55,196.98 | 32.7% | 6,209.17 (24.84%) | rejected: PF 2.313 not above the baseline 2.453 |
| Combined: the accepted ideas together (regime filter grid 0 + 30% volatility target + circuit breakers grid 0) | single value | 2.959 | 2.634 | 223 | 19,251.21 | 30.0% | 1,793.10 (7.17%) | **accepted and shipped** |

Test folds of the accepted ideas:

- **Regime filter**: 2024 PF 3.922, 67 trades, net 15,918.29; 2025 PF 1.566,
  88 trades, net 4,610.00; 2026 PF 2.74, 68 trades, net 16,858.11. Fees
  1,475.99, funding -899.72.
- **Volatility target 30%**: 2024 PF 4.347, 110 trades, net 14,742.72; 2025 PF
  1.332, 150 trades, net 2,951.20; 2026 PF 3.131, 113 trades, net 21,371.29.
  Fees 1,717.58, funding -865.53. The net is smaller than the baseline because
  the size is smaller (30% target instead of 48%), while the profit factor is
  higher and the drawdown is less than half (3,320.77 against 7,296.93).
- **Circuit breakers**: 2024 PF 3.819, 110 trades, net 23,314.83; 2025 PF
  1.349, 147 trades, net 5,784.93; 2026 PF 2.866, 111 trades, net 39,935.38.
  Fees 3,390.28, funding -1,492.11.
- **Combined (shipped)**: 2024 PF 3.898, 67 trades, net 9,195.95; 2025 PF
  1.548, 88 trades, net 2,209.41; 2026 PF 2.713, 68 trades, net 7,845.84. Fees
  738.82, funding -498.13. It beats the baseline on profit factor and cuts
  the test max drawdown from 29.19% to 7.17% and the test fees from 3,613.57
  to 738.82, at the cost of a much smaller net (19,251.21 against 71,515.65)
  because it trades less and sizes smaller.

## What shipped

The accepted combined overrides are now in the shipped paper profile
(`profiles/okx/config.json`), in the 4h trend preset
(`config/okx-4h-trend.json`) and in the validation config
(`config/okx-validation.json`):

- strategy params: `bbw_mode` `above`, `bbw_min` 3.0, `atr_pct_min` 0.5,
  `filter_slope_bars` 10, `ma_sep_fast` 50, `ma_sep_min` 0.5;
- `portfolio.vol_target` 0.30 (was 0.48);
- `risk.no_trade_after_consecutive_losses` 2, `loss_streak_cooldown_min` 240,
  `max_daily_loss_pct` 1.0 (was 0 and 2.0).

The baseline profile stays frozen in `config/walk-forward-baseline.json` so
`python -m server.oos run` keeps reproducing the same table. The result's
`gate.pf_oos` is the out-of-sample profit factor of the shipped profile
(2.634 over 223 trades, from the accepted combined idea); `gate.baseline_pf_oos`
keeps the bar every idea had to beat (2.453 over 370 trades).

## Real-money gate

`python -m server.oos gate` and `GET /api/gate` read the paper book read-only
and report the trades done and left to the gate, the paper profit factor and
the out-of-sample profit factor:

- Target: 40 closed paper trades since 2026-12-23 with a profit factor above 1.335.
- Paper book right now: 1 of 40 trades closed, 39 left; the one trade is ETH
  long, net -118.72, closed by the stop on 2026-12-28. Paper profit factor 0.0
  (no winning trade yet), win rate 0.0%, net -118.72.
- OOS PF of the shipped profile: 2.634 over 223 out-of-sample trades.

The forward test on the shared book started on 2026-12-23 with the 0.38.0
profile, so its trades belong to that profile; the new profile applies to new
profiles and the next profile load. The gate does not turn real money on.

## Comparison with other bots

`docs/COMPARACION-BOTS.md` compares ezur-bot with Freqtrade, Hummingbot,
Jesse, OctoBot, Superalgos, backtesting.py and vectorbt.pro on 19
capabilities (fees, funding, walk-forward, look-ahead check, recursive
analysis, Monte Carlo, parameter search, regime filter, ATR sizing, circuit
breakers, trailing stop, time limit, multi-exchange, multi-symbol portfolio,
paper, live, dashboard and data). What ezur-bot has: the validation side
(real fees and funding, a pre-registered split, a result check that rejects
look-ahead, the paper gate and the repo agent check) and the risk controls.
What it lacks: live trading and exchange adapters (it is paper by design),
many exchanges (OKX candles and Binance funding CSVs only), a recursive
indicator analyzer and a look-ahead analyzer for arbitrary strategy code, a
general optimizer (the grids have 2 values per idea) and a vectorized engine.

## Limits

- The test window 2024-2026 overlaps the data the 0.38.0 baseline profile was
  chosen on, so the baseline out-of-sample profit factor is not a clean
  out-of-sample result for the base strategy. The split is honest for the
  idea choice (the grid value is picked on train only) and for the combined
  confirmation (one value, judged on test with the same rule).
- Funding only for BTC, ETH, SOL and XRP; FIL charges no funding. Fills are
  next open, taker fee 5 bps per side, one tick of slippage and the half
  spread; there are no maker fills, no partial fills and no order book impact.
- 5 coins and one strategy; the 28-coin research base was not re-run.
- The grids are small (2 values per idea) and the ideas were pre-registered
  in `server/oos.py`; this is a validation of five ideas, not a search.
- The forward paper book is small (1 trade) and its profit factor means
  nothing yet; paper fills are not real fills.
- The engine is deterministic on the same candles and costs; the cached
  windows under `.build/walk_forward` let a rerun skip work, and
  `--no-cache` recomputes every window.
