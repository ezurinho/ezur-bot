# Round 0.2.90: is the edge real yet? — the t-statistic of the average trade

This round has no new backtest. The strategy, the profile and the 2027 coin list
stay as they were in round 0.2.80. This round adds the honesty check that says
whether the paper test's average trade is above zero by more than luck can
explain: the t-statistic, and how many trades are still needed to reach the
usual 2.0 line.

## What the web research said

We read public guides on the t-test, expectancy and small samples:

- **Is my edge real? The t-test** (traderinput.com, lesson 9.3, read December
  2026): "The most important test for a trader asks a simple question: is my
  average trade above zero, or could luck have produced it? The t-test answers
  it with one ratio: the average divided by its standard error." The lesson
  says: "Around 2 or more is significant at 5% (two-sided) for large samples."
  Its worked example: "Your last 60 trades averaged +0.215R. Is that proof of
  an edge? Not yet. With a spread of 1.45R per trade, an average of +0.215R
  over 60 trades is only 1.15 standard errors above zero: luck does that 13% of
  the time. t = 1.15, one-sided p = 0.13. At this average it would take about
  181 trades to reach t = 2." And: "No: 'not proven' is not 'no edge'. The 95%
  interval of the average runs from −0.16R to +0.59R: an edge is still quite
  possible."
- **Expectancy from your own trades** (traderinput.com, lesson 7.1): "Twenty
  trades: 8 winners averaging +2.08R, 12 losers averaging −0.95R. Is that a
  proven edge? It is a good start: +0.26R a trade, +5.2R in all... The edge is
  +0.26R a trade, but give or take 0.38R. It would take about 172 trades like
  these to tell it from luck."
- **Measuring Edge** (marketmonarch.co): "Edge = E[net P&L per trade]... You
  never observe edge, you estimate it from a finite sample, so every estimate
  comes with an error bar. Reporting edge without uncertainty is reporting a
  guess." The formula: "t = E / (s / √n) = (E / s) × √n. E is the average net
  P&L per trade, s its standard deviation, and n the number of trades."
- **Expectancy and Edge Math** (lmdstoic.com, lesson 10): "A t-statistic near
  or above 2 is the standard threshold for 'the edge is statistically
  distinguishable from zero'. A t of 1 with the same expectancy would mean..."
- **Profit factor lies on small samples** (i-maxprofit.com): "Thirty trades
  and a profit factor of 2.1 mean nothing... Under 50 trades — profit factor is
  an anecdote, not a metric. Look at it, do not lean on it." The same post
  lists the honest checks for a small sample: the distribution, the streaks,
  reshuffles and rule adherence.
- **Trade journal metrics** (bifu.co, August 2026): "A good metric should lead
  to a decision... Metrics that do not change decisions should be kept
  secondary." The t-statistic earns its place because it says whether the
  paper test has run long enough to mean anything yet.

## What the bot was missing

- The **Paper test** card showed the average R, the profit factor and the
  expectancy, but nothing said how sure those numbers are: with 12 trades a
  good average R can still be luck, and the card did not say so.
- Nothing said how many trades the test still needs before the average trade
  is above zero by more than luck can explain.
- The Words in plain English card had no row for the t-statistic.

## What shipped in 0.2.90

- **t-statistic in the paper goal block** (`server/paper_goal.py`): the block
  now carries `r_std` (the sample standard deviation of the trade R multiples;
  null under two trades with an R), `t_stat` (`avg_r` divided by its standard
  error `r_std / sqrt(n)`; null without a spread) and `t_trades_needed` (the
  total number of trades needed for `t_stat` to reach 2.0 at this average and
  spread; null once the line is reached, without a positive average or without
  a spread). The snapshot, `GET /api/paper-goal` and `GET /api/brain` carry the
  same block; `docs/API.md` lists the new fields.
- **t-statistic line on the Paper test card** (`frontend/src/paperGoal.ts`,
  `SimpleDashboard.tsx`): new `paperGoalEdgeTLine(goal)` says "The average
  trade is +0.28R. With 12 trades the t-statistic is 0.97: not enough to say
  the edge is real yet (2.0 is the usual line). At this spread, about 52
  trades are needed to reach it." ("above the usual 2.0 line, so the edge is
  likely real." once `t_stat` reaches 2.0; "the test is not in profit yet."
  when the average R is zero or negative; "At this spread it would take many
  more trades to reach it." when the count is 1000 or more; null under two
  trades or without a t-statistic). Shown as `data-paper-goal-tstat` after the
  dependence line.
- **Words in plain English** (`SimpleDashboard.tsx`): a new "t-statistic" row
  (`data-glossary-row="t-statistic"`): how many standard errors the average
  trade sits above zero; around 2 or more means luck alone would rarely
  produce it, under 2 the sample is still small. The glossary row count in
  `simple-home-280.test.tsx` moved from 16 to 17 on purpose.
- **Docs**: `docs/research/round-0.2.90.md`, `docs/README.md` (125 docs),
  `docs/API.md` (paper_goal `r_std`, `t_stat`, `t_trades_needed`), CHANGELOG
  0.2.90, README (badge text, release line, research status, notes line, Simple
  home, limits); version 0.2.90 in `server/__init__.py`, `pyproject.toml`,
  `frontend/package.json` + `package-lock.json`, `installer/ezur.iss`.
- **Tests**: new `tests/test_round290.py` (5 tests: small sample, above the
  line, null without two trades or a spread, rows without an R skipped, API and
  snapshot carry the fields). New
  `frontend/src/__tests__/simple-home-290.test.tsx` (3 tests: the line and its
  cases, hidden cases, card and glossary).

## Limits

- The t-statistic uses the trade R multiples of the closed paper trades since
  the test start; rows without an R are left out. It assumes the trades are
  independent draws from one process, which a trend-following test only
  roughly is.
- The 2.0 line is the usual large-sample rule of thumb: with a small sample
  the true critical value is a little higher, and "not proven" is not "no
  edge".
- `t_trades_needed` is a projection at the current average and spread; both
  move as new trades close.
- Paper only: the bot never places a real order in this round.
