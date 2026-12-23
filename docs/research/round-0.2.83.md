# Round 0.2.83: paper against the old test, the drawdown wait, and the missing words

This round has no new backtest. The strategy, the profile and the 2027 coin list
stay as they were in round 0.2.80. This round closes three gaps the 0.2.82 note
listed: the paper forward test now says whether it still looks like the
2024-2026 test, the paper goal says how long the money stayed under its best
day (not only how deep the fall was), and the words the last round put on
screen are explained in the Words in plain English card.

## What the web research said

We read public guides on forward testing, drawdown duration and trading journal
glossaries before choosing what to build:

- **Paper against the backtest** (pomegra.io, systemly.ai, zealyon.com,
  thortradecopier.com, onebullex.com): paper results should stay within about
  20% of the backtest; when they do not, the system has a real problem. Compare
  on the numbers that do not depend on position size: profit factor and win
  rate. Money per trade depends on sizing, compounding and fills, so it is a
  weaker check on a short paper record.
- **Sample size** (onebullex.com, docs.pineconnector.com): the error in a
  measured win rate shrinks with the square root of the number of trades. A
  65% win rate over 20 trades is well within what a fair coin produces; over
  100 trades the margin is still about ten points either way. The guides say
  30+ closed trades before win rate and profit factor mean something.
- **Drawdown duration and time under water** (quantmemo.com,
  tradingprobability.net, getalpha.org, scichart.com, siros-research.com):
  depth tells how much capital was lost at the worst point; duration tells how
  long the capital stayed lost. Count from when the equity curve falls below a
  previous high until it makes a new high. A shallow but long drawdown wears
  patience out more than a deep but short one; check the current wait against
  the longest one.
- **Journal glossaries** (edgelogtrading.com, tapesheet.com,
  kyratrading.app, simpletradingjournal.online): journals report win rate,
  profit factor, expectancy, payoff ratio and breakeven win rate, and almost
  none define them on the screen that shows them. Breakeven win rate is
  `1 / (1 + reward-to-risk)`; payoff ratio is average win / average loss;
  expectancy is net money / closed trades. Win rate alone says nothing
  without the payoff beside it.

## What the bot was missing

- The 0.2.82 note said the bot did not compare the paper test with the
  backtest within the 20% band; the card only printed the 2024-2026 numbers as
  context.
- The paper goal carried the max drawdown in money, but not how long the money
  stayed under its best day, and the Simple home did not show the drawdown at
  all.
- The Paper test card used win rate, payoff, breakeven win rate and
  expectancy, but the Words in plain English card did not define them.

## What shipped in 0.2.83

- **Paper test against the old test** (`paperVsTest(goal, paper)` in
  `frontend/src/paperGoal.ts`): compares the profit factor and the win rate of
  the paper test with the 2024-2026 test on a 20% band. The box
  (`data-paper-goal-vs`) sits under the backtest line and shows two lines:
  "Profit factor 1.80 vs 2.14 in the test: 16% below, inside the 20% band." and
  "Win rate 33% vs 28% in the test: 18% above, inside the 20% band." The left
  edge is tinted (`data-paper-goal-vs-tone`): good when both numbers are
  inside the band, bad when the profit factor is more than 20% below the test,
  watch for any other miss. Under 30 trades a hint says "Only 12 trades so far:
  the band is a guide, not a verdict." The box stays hidden until the paper
  test has a profit factor (at least one win and one loss). A local copy of the
  backtest numbers (`DEFAULT_GOAL`) and the snapshot `goal` block both work.
- **Drawdown wait** (`server/paper_goal.py`): two new fields.
  `max_drawdown_days` is the longest time from the trade that took the curve
  under the high until the trade that got it back to the high; while the curve
  is still under, the wait runs until now. `drawdown_days` is the wait right
  now (0 while the money is at its best day). Both travel in the snapshot,
  `GET /api/paper-goal` and `GET /api/brain`. The edge box on the Paper test
  card now ends with the drawdown line (`data-paper-goal-dd`): "Deepest fall
  80.00. Money stayed under its best day for 9h at the longest." and, when the
  current wait is shorter than the longest one, "Right now it is 3h under its
  best day." With no fall yet it says "No drawdown yet: the money is at its
  best day."
- **Words in plain English**: four new rows in the glossary card: Win rate,
  Payoff, Breakeven win rate and Expectancy, in the same plain style as the
  other six.
- **Tests**: new `tests/test_round283.py` (6 tests: wait stops at the recovery,
  includes the current one, keeps the longest old one, zero without a fall,
  ignores trades before the start, `/api/paper-goal`, `/api/brain` and the
  snapshot carry the fields); new
  `frontend/src/__tests__/simple-home-283.test.tsx` (9 tests); the glossary
  row count in `simple-home-280.test.tsx` moved from 6 to 10 on purpose.

## Limits

- Small samples. Under 30 trades the comparison box says the band is a guide,
  not a verdict.
- Only profit factor and win rate are compared. The 0.2.80 report has no
  average win, average loss or hold hours, and money per trade depends on
  position size and compounding, so it is not compared.
- The drawdown wait uses the closed trades since the start of the paper
  window. A quiet spell under the high keeps growing until a new high closes
  it; one big trade can set or clear a fall.
- Paper fills are not real fills. Paper only: the bot never places a real
  order in this round.
