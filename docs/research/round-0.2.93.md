# Round 0.2.93: the risk room and the honest prior

Paper research only. No account, no key, no order. No new backtest: the
strategy, the profile and the 2027 coin list stay as in round 0.2.91.

## What the web says a risk card and a paper test should show

- Prop firm compliance dashboards (tradesviz.com/blog/prop-firm-compliance-tracking,
  passtraq.com, deliriumoftraders.com): the drawdown buffer gauge shows the
  room left before a drawdown violation in money and percent, and the daily
  loss limit tracker shows the room left today. A limit the screen does not
  show is a limit the trader cannot respect.
- Pass probability simulators (propsurvival.com/calculators/prop-firm-simulator,
  propfirmbacktester.com): the pass chance is a projection against the rules,
  not a promise, and a bigger sample beats a small one.
- State of trade journaling 2026 (tradesviz.com/blog/state-of-journaling-2026):
  what do you show a trader who does not have enough data yet? Small samples
  are noise; the honest answer is to say so and to use the bigger sample you
  have.
- What to track in a trading journal (ardentworkshop.com/blog/what-to-track-in-a-trading-journal,
  traderwaves.com/blogs/track-trading-mistakes-free-trade-tracker): what you
  planned, what happened, and the rule you broke. The screen should show the
  plan next to the result.

## What shipped

- **The snapshot now sends the drawdown stop, the position limits and the peak
  equity (`server/snapshot.py`, `server/schemas.py`, `server/engine.py`,
  `server/portfolio_engine.py`)**: `risk.limits` carries `max_drawdown_pct`,
  `max_concurrent_positions`, `soft_brakes` and `halt_multiple`, and the risk
  block carries `peak_equity` (the best equity the account has seen, the line
  the drawdown stop is measured from). Before this round the "Is it safe?"
  card asked for `max_drawdown_pct` and `max_concurrent_positions` but the
  snapshot never sent them, so the drawdown stop and the open trade limit
  never showed on the real app.
- **The "Is it safe?" card tells the truth about the daily stop
  (`SimpleDashboard.tsx`)**: the daily stop now uses the same limit the engine
  uses (initial capital times the daily percent, 500 on 25,000 at 2%) instead
  of 2% of the current equity (741 on 37,025). The Today card and the safe
  card now say the same number.
- **The drawdown room line (`frontend/src/riskRoom.ts`, `SimpleDashboard.tsx`)**:
  `drawdownRoom(equity, peakEquity, limitPct)` works out how far the account
  is under its best and how much room is left before the drawdown stop, and
  `drawdownRoomLine` says "The account is at its best: 20% room before the
  drawdown stop." ("The account is 3% under its best: 17% room before the
  drawdown stop."; "The account is 20% under its best: past the 20% drawdown
  stop."; "No drawdown stop is set." without a stop). Shown as
  `data-safe-drawdown` in the safe card.
- **The test-numbers chance line (`frontend/src/paperGoal.ts`,
  `SimpleDashboard.tsx`)**: `paperGoalTestChanceLine(goal, test)` projects the
  chance to pass at the 2020-2026 test numbers (its win rate and its payoff,
  at the current average loss): "At the 2020-2026 test numbers (won 30%,
  payoff 4.74), the chance to pass is about 89%." ("the test would pass even
  if every trade left loses." when safe; "even winning every trade left would
  not be enough." when impossible; null without test numbers or a path). It
  sits next to the current-win-rate chance line as the bigger-sample prior.
  Shown as `data-paper-goal-test-chance`; the copy summary includes it.
- **Words in plain English (`SimpleDashboard.tsx`)**: the "What the test
  needs" row now says the chance lines are guesses: one from the trades
  closed so far, one from the 2020-2026 test numbers.
- **Tests**: new `tests/test_round293.py` (3 tests); new
  `frontend/src/__tests__/simple-home-293.test.tsx` (7 tests).

## Limits

- The drawdown room line reads the snapshot: `peak_equity` is the best equity
  the engine has saved; a fresh start begins at the initial capital.
- The test-numbers chance line assumes the next trades win at the 2020-2026
  test win rate and have the test payoff at the current average loss. The
  2020-2026 numbers are in-sample research, not a live forward record.
- Both chance lines are guides, not promises. Paper fills are not real fills.
- The sealed holdout from 2026-12-01 is untouched.
