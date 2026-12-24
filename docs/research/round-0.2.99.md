# Round 0.2.99: can the honest 2020-2026 backtest make more money, and a clearer forward test card

Paper research only. No account, no key, no order. The sealed holdout from
2026-12-01 is untouched.

## What the web says about raising the honest annual return

- **Volume confirmation.** Breakouts on above-average volume have higher hit
  rates; the breakout bar should trade above its 20-period average
  (coinquant.ai/blog/breakout-trading-strategy-does-it-work-on-crypto-backtested,
  quanterlab.com/articles/breakout-volume-confirmation,
  arrowalgo.com/volume-oscillator-confirmation-strategy). On SOL 4h the
  volume filter raised return from +12.1% to +18.6% and cut drawdown from
  63.7% to 59.8%.
- **200-day moving average regime filter.** The Turtle on Trial study
  (papers.ssrn.com/sol3/papers.cfm?abstract_id=7573918) found the 200-day MA
  boundary acts as an exposure selector: profit above the line is strongly
  positive, below it strongly negative. A 200-day filter cut drawdowns in
  finlab.finance/en/blog/200-day-moving-average-market-filter but also cut
  return; the trade-off is risk, not free return.
- **Volatility cap.** Karassavidis 2025
  (papers.ssrn.com/sol3/papers.cfm?abstract_id=5821842) uses ATR scaling and
  a volatility filter on BTC/ETH trend following; skip entries when ATR is
  too high relative to price.
- **Structural stop.** Turtle rules put the stop at the opposite channel
  edge or 2N (cmelitegroup.com/knowledge-hub/trend-following/).
- **Trailing stop and breakeven.** Trailing stops beat fixed stops in
  buildalpha.com/stop-losses-complete-guide; a 2 ATR trailing stop won on a
  moving-average crossover. Moving to breakeven at a set R and a max-bars
  time stop are standard exits (tradesviz.com/blog/how-to-backtest-trading-strategy/).
- **Pyramiding.** Turtle adds at 0.5N steps; the current rule adds once at
  1R.
- **More symbols and diversification.** Man Group
  (man.com/insights/trend-following-optimal-market-mix) and Zarattini et al.
  (papers.ssrn.com/sol3/papers.cfm?abstract_id=5209907) show trend works
  better with a wider, liquid basket; the current rule only trades coins
  that pass the yearly filter plus the 4 core coins.

## What was tested (pre-registered)

The pre-registration is `docs/research/round-0.2.99-preregistration.md`; the
raw report is `docs/research/round-0.2.99-report.json`; the full tables are
in `docs/research/round-0.2.99-strategy.md`; the script is
`tools/run_299_research.py`.

- Window: 2020-01-01 to 2026-12-01, 28 coins, 25,000 USDT start, 5 bps taker
  per side, one tick slippage, next-open fills, real Binance funding for BTC,
  ETH, SOL and XRP. The sealed holdout is never opened.
- Baseline (the shipped construction): 998 trades, profit factor 2.06, net
  470,941.61, 7-year CAGR 53.23%, closed drawdown 16.91%, marked drawdown
  17.24%, no losing year; without the best trade net 363,688.05 (CAGR
  47.99%); 2024-2026 fresh start net 66,788.90, drawdowns 16.91% / 27.21%.
- Stage A (portfolio replay on the 0.2.76 single-symbol trades): 9 selection
  rules (baseline, top 6, top 8, min PF 1.5, min trades 60, core all 8
  active coins, core BTC and ETH, core BTC, ETH and SOL, no core) and 8
  construction combos (baseline, open risk 4% and 5%, 3 slots, short weight
  0.9, long weight 1.05, max correlation 0.1 and 0.2).
- Stage B (new single-symbol backtests on the 8 coins that ever pass the
  rule: BTC, ETH, SOL, XRP, AVAX, ETC, FIL, NEAR): 10 variants — volume
  above its 20-bar average (`vol_10`), volume above 1.2 times its 20-bar
  average (`vol_12`), skip entries when ATR is above 4% of price
  (`atr_max_4`), 200-day SMA trend filter (`filter_days_200`), structural
  stop at the opposite channel edge (`stop_structural`), trailing 3 ATR
  (`trail_3`), trailing 6 ATR (`trail_6`), breakeven at 0.5R
  (`breakeven_05`), time stop after 200 bars (`hold_200`), pyramid add at
  0.5R (`pyramid_05`).
- Acceptance bars: 7-year CAGR above 53.23%; closed drawdown not deeper than
  16.91%; marked drawdown not deeper than 17.24%; no losing year; at least
  300 trades; without the best trade net above 363,688.05 with the same
  drawdown limits and no losing year; 2024-2026 fresh net above 66,788.90
  with drawdowns 16.91% / 27.21% and no losing year; the real engine matches
  the replay within 5% or the gap is explained.

## Results

## Results

No variant passed the pre-registered bars. The strategy, the profile, the
validation file, the walk-forward file and the 2027 coin list stay as in
round 0.2.98.

- **Stage A1 (selection rules)**: none of the 9 rules passed. Top 6 by prior
  profit factor: 968 trades, net 315,378.04, CAGR 45.21%, drawdowns 16.91% /
  17.27%. Top 8: the same as the baseline. Min PF 1.5: 1,040 trades, net
  391,867.76, CAGR 49.48%, drawdowns 20.85% / 20.95%. Min trades 60: 1,016
  trades, net 421,509.02, CAGR 50.95%, drawdowns 16.91% / 17.24%. Core all 8
  active coins: 1,224 trades, net 402,863.51, CAGR 50.04%, drawdowns 24.27% /
  24.38%. Core BTC and ETH: 782 trades, net 302,032.46, CAGR 44.38%,
  drawdowns 16.38% / 16.08%. Core BTC, ETH and SOL: 908 trades, net
  370,620.96, CAGR 48.37%, drawdowns 16.91% / 17.22%. No core: 617 trades,
  net 151,888.33, CAGR 32.25%, drawdowns 16.38% / 18.57%.
- **Stage A2 (construction combos)**: none of the 8 combos passed. Open risk
  4%: 986 trades, net 381,150.35, CAGR 48.92%, drawdowns 16.21% / 17.24%.
  Open risk 5%: 997 trades, net 444,583.52, CAGR 52.04%, drawdowns 16.91% /
  17.24%. 3 slots: 864 trades, net 297,500.00, CAGR 44.10%, drawdowns 16.66%
  / 17.24%. Short weight 0.9: 998 trades, net 482,967.65, CAGR 53.76%,
  drawdowns 16.97% / 17.21% (closed drawdown 0.06 points over the bar). Long
  weight 1.05: 997 trades, net 502,497.69, CAGR 54.59%, drawdowns 17.66% /
  17.90%. Max correlation 0.1: 379 trades, net 128,913.12, CAGR 29.65%,
  drawdowns 10.76% / 11.39%. Max correlation 0.2: 382 trades, net 141,486.58,
  CAGR 31.11%, drawdowns 10.76% / 16.55%.
- **Stage B (strategy variants)**: none of the 10 variants passed. Volume
  above its 20-bar average (`vol_10`): 969 trades, net 522,259.65, CAGR
  55.40%, drawdowns 19.73% / 19.96%. Volume above 1.2 times its 20-bar
  average (`vol_12`): 946 trades, net 473,967.99, CAGR 53.37%, drawdowns
  19.53% / 19.79%. ATR cap 4% (`atr_max_4`): 921 trades, net 492,992.59, CAGR
  54.19%, drawdowns 18.51% / 18.72%. 200-day SMA filter (`filter_days_200`):
  640 trades, net 203,994.20, CAGR 37.22%, drawdowns 15.54% / 16.14%, losing
  2025. Structural stop (`stop_structural`): 1,031 trades, net 135,781.22,
  CAGR 30.46%, drawdowns 13.02% / 13.11%. Trailing 3 ATR (`trail_3`): 1,145
  trades, net 133,682.45, CAGR 30.21%, drawdowns 20.36% / 21.11%. Trailing 6
  ATR (`trail_6`): 861 trades, net 947,794.74, CAGR 68.72%, drawdowns 16.58%
  / 19.66% (marked drawdown 2.42 points over the bar). Breakeven at 0.5R
  (`breakeven_05`): 1,059 trades, net 278,810.90, CAGR 42.87%, drawdowns
  13.93% / 15.23%. Time stop after 200 bars (`hold_200`): 1,014 trades, net
  527,385.71, CAGR 55.61%, drawdowns 17.05% / 17.25%. Pyramid add at 0.5R
  (`pyramid_05`): 1,012 trades, net 521,434.16, CAGR 55.37%, drawdowns 19.01%
  / 18.99%.
- **Real engine check**: 2024-2026 replay 63,274.82 / 444 trades against the
  engine 63,442.14 / 441 trades (net 0.26%, trades 0.68%, accepted); 2026
  only replay 17,694.86 / 142 trades against the engine 19,648.35 / 142
  trades (net 11.04%, trades 0.00%, accepted, explained by the live signal
  path).
- **Monte Carlo** (2,000 draws of one year, baseline): median +50.93% (p5
  +2.74%, p95 +201.05%), median max drawdown 7.59% (p95 13.97%), 3.8% chance
  of a losing year, 0% ruin.
- **Decision**: no strategy change ships. The round keeps the UI work only.
  The full tables are in `docs/research/round-0.2.99-strategy.md`.

## What shipped

## What shipped

- **Simple home paper test card (`frontend/src/paperReplay.ts`,
  `SimpleDashboard.tsx`, `styles.css`)**: the replay block now has a goal
  chip (`data-paper-replay-chip`: "clears the test" or "N trades to go"), a
  forward test line next to the replay (`data-paper-replay-vs`: "Forward test
  (the gate): 0 of 40 trades, profit factor —. Replay (in-sample): 142
  trades, profit factor 2.60 against the 1.335 bar.") and a costs line
  (`data-paper-replay-costs`: "Max drawdown 18.7% · Fees $854.78 · Funding
  -$131.70 · Coins BTC, ETH, FIL, SOL, XRP"). The old replay line and the
  honest note stay.
- **Auto Trading Full view (`AutoTrading.tsx`, `api.ts`)**: the replay card
  shows the same forward test line (`data-auto-replay-vs`) and two more
  cells in the numbers grid (win rate and net). The page reads
  `GET /api/paper-goal` for the forward test numbers.
- **Helpers (`frontend/src/paperReplay.ts`)**: `paperReplayChip`,
  `paperReplayCompare` and `paperReplayCosts`.
- **Tests**: new `tests/test_round299.py` (3 tests: the report, the profile
  stays on the tested rules, the docs index and changelog) and
  `frontend/src/__tests__/paper-replay-299.test.tsx` (6 tests: the helpers,
  the Simple home card and the Auto Trading card).
- **Docs**: README release line, research status, paper replay bullet;
  `docs/README.md` 140 docs (pre-registration, strategy note, round note);
  `CHANGELOG.md` 0.2.99; version 0.2.99.

## Limits

- The 7-year window includes 2020-2023, which were used in earlier rounds to
  pick the base rules, so this is still in-sample research, not a live
  forward record.
- The core list is the four coins with a real funding file (data
  availability, not a performance pick). Only BTC, ETH, SOL and XRP charge
  real funding.
- Stage B screens on the 8 coins that ever pass the rule; a passing variant
  is re-run on all 28 coins before it can ship.
- The marked-to-market drawdown is the pain while trades are open; the
  closed drawdown is the pain after they close. Both are shown.
- The sealed holdout from 2026-12-01 is still untouched.

Nothing here is a promise. The losing years are shown on purpose.
