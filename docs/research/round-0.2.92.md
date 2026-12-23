# Round 0.2.92: the path to passing the paper test

Paper research only. No account, no key, no order. No new backtest: the
strategy, the profile and the 2027 coin list stay as in round 0.2.91.

## What the web says a paper test and a journal should show

- Paper trading simulators and journals (tradewink.com/compare/best-paper-trading-simulators,
  traderlog.co/resources/best-trading-journal-software-features,
  swingfolio.com/blog/what-to-track-in-a-paper-trading-journal,
  traderjournal.app/trading-tools/what-to-look-for-trading-journal-app,
  tradinganalysis.ai): a paper test is only useful when it says what is
  missing to pass, not just the score so far. Journals add tags, notes and
  analytics, and the good ones keep the trade-level detail behind every
  number.
- Journal metrics (supertrader.me/blog/trading-journal-metrics): expectancy,
  profit factor and drawdown are the core numbers, and a small sample is a
  guess, not a verdict.
- Prop firm challenge calculators (alamtoolkit.com/p/prop-firm-challenge-calculator.html):
  the pass chance is a projection from the trades closed so far, often a
  Monte Carlo or a binomial draw from the current win rate.
- Journal patterns (tradereveal.com/blog/how-to-spot-patterns-in-trading-journal):
  slice by one dimension at a time and remember that small groups lie.
- Goals trackers (tradepoa.com/trading/journals/trading-goals-tracker):
  goals and milestones are tracked automatically, not typed by hand.

## What shipped

- **The need line (`frontend/src/paperGoal.ts`, `SimpleDashboard.tsx`)**:
  `paperGoalPath(goal)` works out how many wins the trades left need to reach
  the 1.335 profit factor at the current average win and average loss, and
  `paperGoalNeedLine(goal)` says it in plain words: "To pass at 40 trades, the
  next 28 trades need at least 7 wins at the current average win and loss.
  That is 25% of the trades left; the test wins 33% now." When even losing
  every trade left keeps the test above target: "Even if every trade left
  loses, the test stays above 1.335." When even winning every trade left is
  not enough: "Even winning all 28 trades left is not enough at this average
  win and loss: the test needs bigger wins or smaller losses." Shown as
  `data-paper-goal-to-pass` in the edge box.
- **The chance line (`frontend/src/paperGoal.ts`, `SimpleDashboard.tsx`)**:
  `binomialTail(n, k, p)` gives the chance of at least `k` wins in `n` trades
  at win rate `p`, and `paperGoalPassChanceLine(goal)` says "At the current
  win rate, the chance to pass at 40 trades is about 87% (a projection from
  12 trades)." ("over 99%" and "under 1%" at the edges; null when the test is
  safe, impossible, done or has no trades). Shown as `data-paper-goal-chance`.
- **Copy summary (`SimpleDashboard.tsx`, `styles.css`)**: a "copy summary"
  button (`data-paper-goal-copy`) copies a short plain-text summary of the
  paper test (count, profit factor, win rate, net, average R, the need line,
  the chance line and "Paper money only. Not a promise.") and shows a small
  note (`data-paper-goal-copy-note`: "summary copied", "clipboard not
  available" or "could not copy").
- **Words in plain English (`SimpleDashboard.tsx`)**: a new "What the test
  needs" row (`data-glossary-row="test-needs"`) explains the need line and
  says the chance line is a guess from the trades closed so far. The glossary
  row count moved from 17 to 18 on purpose.
- **English in the internals (`server/datasets.py`, `server/holdout.py`,
  `server/selection.py`, `server/trial_ledger.py`,
  `research_engine/runner/run_strategy.py`,
  `research_engine/runner/selection_cycle.py`)**: the last Spanish strings in
  error messages, short-series reasons and the DSR source label are now plain
  English ("rule not supported", "prev_hash does not match", "chain_hash does
  not match", "universe or series too short", "OOS series too short", "group
  ...", "full universe").
- **Tests**: new `tests/test_round292.py` (5 tests); new
  `frontend/src/__tests__/simple-home-292.test.tsx` (9 tests); the glossary
  row count in `simple-home-280.test.tsx` moved from 17 to 18 on purpose.

## Limits

- The need line and the chance line are projections from the trades closed so
  far: they assume the next trades win at the current win rate and have the
  current average win and average loss. One big trade moves both a lot.
- The chance line assumes each trade is an independent draw with the same win
  rate. Real trades are not independent: trends cluster and a quiet market can
  change the win rate.
- The chance is a guide, not a promise. Paper fills are not real fills.
- The 2020-2026 numbers are in-sample research, not a live forward record. The
  sealed holdout from 2026-12-01 is untouched.
