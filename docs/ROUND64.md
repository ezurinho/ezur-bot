# round 64 — Monte Carlo bootstrap, position size and the wide update chip

## features

- `GET /api/stats/monte-carlo` resamples the closed history with replacement:
  `python server/monte_carlo.py` is a pure function, `build_monte_carlo(rows,
  initial_capital=..., runs=500, horizon=len(trades), seed=1, ruin_pct=20)`.
  Each run draws `horizon` closes (default: one full replay of the record) from
  the finite `pnl_net` sample and tracks the final result and the deepest
  drawdown. The answer carries `rows`, `trades`, `measured`, `unmeasured`,
  `runs`, `horizon`, `seed`, `initial_capital`, `ruin_pct`, `small_sample`,
  `final_net` (p05/p25/p50/p75/p95), `drawdown_pct` (p50/p95/worst),
  `loss_probability`, `ruin_probability` (`null` without capital) and a note
  that it is a stress map, not a forecast. The same seed and the same history
  give the same numbers; a close without a finite `pnl_net` is skipped and
  counted. Query limits: `runs` 1..5000, `horizon` 1..1000, `seed` 0..2^31-1,
  `ruin_pct` > 0 and ≤ 100 (`422` otherwise).
- The **Monte Carlo** card sits on Statistics · Performance under the streaks
  card: five flat cells (median final, 5th to 95th final, median max drawdown
  with the 95th and the worst, chance of loss, chance of ruin at the capital
  cut), a `resample` button that moves the seed, the `small sample` note below
  five closes and the server note. A missing figure prints `—`, never a zero.
- **Position size** on Start (basic and advanced): risk budget divided by the
  stop distance. Equity and `risk_per_trade_pct` come from the snapshot; the
  operator types entry (blank uses the live price), stop and an optional
  target. The card shows units, money at risk, notional, stop distance in money
  and percent, and the reward in money and R:R when a target is given. Invalid
  input returns the reason (`stop equals entry`, `entry must be above zero`,
  ...) instead of guessing a size. Nothing is saved and no order is placed.
- Top bar fix: below 1500 px the stale-candle `fresh-chip` gives up its room
  before the update chip. With the chip reading `v0.1.80 → v0.1.81` the 1440 px
  bar no longer overflows (measured 0 px at 1024, 1280, 1366, 1440, 1920 and
  390 px).

## verification

```bash
python -m ruff check server tests research_engine installer run.py scripts
python tools/check_english.py
python scripts/check_docs_index.py
python scripts/check_docs_placeholders.py
python tools/check_readme_truth.py
python -m pytest -q
python -m pytest tests/test_monte_carlo.py -q
python -m pytest tests/test_ui_browser.py -k "monte_carlo or english_and_whole" -q
cd frontend && npm run build && npm run test
```

Headless Chromium on the demo profile: the start page sizes a long at stop 95
from the live price and shows the reward cell at target 110; the top bar with a
mocked `available` update holds 0 px overflow at 1440; Statistics · Performance
renders five Monte Carlo cells inside the card; `resample` moves the note to
`seed 2`; at 390 px the page has no sideways scroll. Renders:
`docs/renders/start-sizer-{1024x768,1280x800,1366x768,1920x1080,390x844}.png`
and `docs/renders/stats-montecarlo-{1024x768,1280x800,1366x768,1920x1080,390x844}.png`.

## tests

- `tests/test_monte_carlo.py`: 10 tests — empty history, seed determinism,
  ordered percentiles and non-negative drawdown, all-wins and all-losses
  histories, null ruin without capital, unmeasured rows skipped and counted,
  run/horizon bounds, endpoint over the stored history and query validation.
- `frontend/src/__tests__/monte-carlo.test.tsx` and
  `position-size.test.tsx`: 17 tests — formatting dashes, sign and percent,
  range text, the five cells, small-sample note, empty state, resample click,
  sizing arithmetic, short side, reward/R:R, every refusal reason and the card
  in the DOM.
- `tests/test_ui_browser.py`: new walk for the sizer and the Monte Carlo card,
  plus the update-available top bar check.

## limits

The bootstrap replays the record with replacement: correlated trades and a
changing market are not modelled, and the answer is only as good as the sample
it draws from. The position sizer is arithmetic on the configured risk budget:
it does not round to an instrument lot size, because the terminal does not
carry one. Paper only; no real money.
