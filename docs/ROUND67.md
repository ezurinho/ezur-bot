# Round 67 — Monte Carlo lot rounding, stationary block bootstrap, 1024 px bar (0.1.84)

## What shipped

- `server/monte_carlo.py` adds `lot_size = 1` (1..1000000): every counted trade
  is replayed with its units floored to whole lots (`units // lot_size *
  lot_size`) and its PnL scaled by the same fraction; a trade under one lot is
  skipped and pays nothing; a row without a usable size keeps the recorded
  result and is counted in `unscalable_trades`. The bootstrap tracks both
  equity paths on the **same draws** and returns a `lot_rounding` block:
  `lot_size`, `active`, `rounded_trades`, `skipped_trades`,
  `unscalable_trades`, `skipped_draw_pct`, `mean_final_unrounded`,
  `mean_final_rounded`, `mean_final_delta`, `final_net_rounded`,
  `drawdown_pct_rounded`, `loss_probability_rounded`,
  `ruin_probability_rounded` and a note. At `lot_size = 1` the rounded path is
  identical to the unrounded one.
- `block = 1` (1..100, default 1): above one, the stationary bootstrap
  (Politis–Romano) replays runs of consecutive closes in chronological order
  (sorted by `closed_ts` then `id`, cyclic wrap): with probability `1/block` a
  new run starts at a random close, otherwise the run moves to the next close
  in time. `method` becomes `stationary-block-bootstrap` and the payload gains
  `block`. `block = 1` keeps the i.i.d. draw, same RNG path as before.
- `GET /api/stats/monte-carlo` takes `lot_size` (default: the primary
  instrument's `lot_size` from the profile) and `block`; out-of-range values
  are `422`. The card adds a `block` select and a `lot size` input, a note
  naming the replay, and a sixth cell (`lot rounding`) with both means and the
  floored/skipped counts only when the lot changes a trade.
- Top bar fix: in advanced mode at 1024 px with the wide `current → next`
  update chip and the equity loaded, the `SIMULATED` provider badge overflowed
  the bar by 17 px and clipped the theme picker; `[data-provider]` now hides
  from 1100 px down. Measured top bar internal overflow 0 px at 390, 480, 560,
  620, 740, 800, 900, 960, 1000, 1024, 1040, 1060, 1080, 1100, 1120, 1140,
  1160, 1180, 1200, 1240, 1280, 1366, 1440, 1500, 1600 and 1920 (2 px are left
  at exactly 760, without a page scroll).

## Verification

```bash
python -m ruff check .
python -m pytest -q                        # 1685 passed, 5 skipped (full suite)
python -m pytest tests/test_monte_carlo.py -q
python -m pytest tests/test_ui_browser.py -q
cd frontend && npm run typecheck && npm run build && npm test
python tools/check_english.py
python scripts/check_docs_index.py
python scripts/check_docs_placeholders.py
python tools/check_readme_truth.py
```

- `tests/test_monte_carlo.py`: 18 tests — the ten previous ones plus lot size 1
  equals the unrounded path, a coarser lot floors and skips, a lot that skips
  every trade leaves a flat rounded path (means 0, drawdown 0, loss 0, ruin 0),
  rows without units stay as recorded, `block=1` vs `block=10` on a clustered
  history (deeper p95 drawdown, method name, determinism), the block draw
  ignores the order the store returned, block/lot bounds, and the API query
  options with `422` on `lot_size=0`, `lot_size=1000001`, `block=0`,
  `block=101`.
- `frontend/src/__tests__/monte-carlo.test.tsx`: 13 tests — the new helpers
  (`lotMeanText`, `lotDetailText`), five cells without a lot change, six cells
  with the rounded expectation, the block/lot controls calling back with
  numbers and strings, and the block note only with handlers.
- `tests/test_ui_browser.py` (`test_position_sizer_and_monte_carlo_cards`):
  drives the lot input to `10` (sixth cell with `→` and `skipped`) and the
  block select to `5` (`block 5 trades` in the card), checks every `.mc-cell`,
  `.mc-field` and the model note stays inside the card, and repeats the same at
  390 px with no sideways scroll.
- Renders: `docs/renders/stats-montecarlo-lot-{1024x768,1280x800,1366x768,1920x1080,390x844}.png`
  and `docs/renders/stats-montecarlo-update-1366x768.png` (update chip open on
  its short changelog). DOM check at every size: 6 cells, 2 fields, 0 outside
  the card, 0 overlaps, 0 sideways overflow, theme `wraith`.

## Limits

- The lot replay scales the **recorded** PnL by the floored size fraction:
  fees, funding and slippage of a different size are not recomputed, and the
  net PnL is not snapped to a tick grid (fees are continuous). A skipped trade
  counts as a draw that pays nothing, which is the honest shape of "the size
  was below one lot" but not a re-entry.
- The block bootstrap keeps serial clustering of the recorded order; it still
  does not model regime shifts, correlations across instruments, or a market
  that changes. `block` is a mean block length, not an autocorrelation estimate.
- Paper only; the Monte Carlo remains a read-only stress map, not a forecast.
