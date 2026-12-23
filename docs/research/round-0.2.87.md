# Round 0.2.87: where the edge comes from — by side, the shape of the test in R, the best and worst day, and the daily summary

This round has no new backtest. The strategy, the profile and the 2027 coin list
stay as they were in round 0.2.80. This round adds the slices and the daily
report line the research kept pointing at: long against short trades, the
shape of the paper test in R multiples, the best and worst day with the green
and red day counts, and the paper test progress in the daily summary.

## What the web research said

We read public guides on trading journal breakdowns, R-multiple distributions,
daily P&L statistics and daily reports before choosing what to build:

- **By side** (tradersync.com, docs.luxalgo.com, help.altrady.com,
  tradeassay.com): journals slice the same closed trades by side: "one bar for
  LONG and one for SHORT", with the trade count, win rate and profit factor
  behind each bar. LuxAlgo lists side next to weekday, hold time and symbol;
  Altrady calls it one of the breakdown reports that show "which markets,
  directions, and times of day carried your wins and losses".
- **R-multiple distribution** (webhelp.tradingdiarypro.com, tradingblox.com,
  mytradr.app, edgewonk.zendesk.com): the histogram of trade outcomes in R
  "shows how your wins and losses distribute relative to your risk". mytradr:
  "A right-skewed distribution is ideal — most losses clustered around -1R
  with a tail of winners extending to 2R, 3R, or beyond. If you see losses
  beyond -1R, your stop-loss discipline needs attention." Edgewonk: the x-axis
  shows the R intervals and the y-axis how many trades fall in each.
- **Best and worst day, green and red days** (tradeanalysis.io,
  tradersabyss.com, nextpips.com, help.tradezella.com): the P&L calendar
  summary carries the net result, the trading days, the green, red and
  breakeven days, and the best and worst day. NextPips: "Summarise daily P&L
  into green and red day share, average green and red day, best and worst days
  and the longest red streak."
- **Daily reports** (journalplus.co, daytraders.com): a daily summary should
  say where the plan stands, not only what closed today. The weekly report
  already ends with the paper goal line; the daily one did not.

## What the bot was missing

- The **What worked this year** card cut the year by coin, exit, weekday and
  hold time, but not by side: it could not say whether longs or shorts paid.
- The **Paper test** card showed the average R but not the shape of the test
  in R: how many trades ended under -1R, between -1R and 0, 0 to 1R, 1R to 2R
  and over 2R.
- The **What worked this year** card had the best and worst month, but not the
  best and worst day nor how many days were green or red.
- The **daily summary** alert named the session's trades, the open position and
  the equity, but not where the paper forward test stands; only the weekly
  report did.

## What shipped in 0.2.87

- **By side in What worked** (`frontend/src/whatWorks.ts`,
  `SimpleDashboard.tsx`): `whatWorks` now returns `bySide` next to `byCoin`,
  `byExit`, `byDay` and `byHold` (`SIDE_ORDER`, `SIDE_WORDS`: Long, Short,
  Other; a trade without a long or short side counts as Other). The What
  worked card has a fifth block "By side" (`data-what-works-sides`,
  `data-what-works-side` keys `long`, `short`, `other`) with the trade count
  and the net money on each row.
- **R histogram on the Paper test card** (`server/paper_goal.py`,
  `frontend/src/paperGoal.ts`, `SimpleDashboard.tsx`, `styles.css`): the paper
  goal block now carries `r_histogram`: five buckets (`under_-1` "under -1R",
  `m1_to_0` "-1R to 0", `0_to_1` "0 to 1R", `1_to_2` "1R to 2R", `over_2`
  "over 2R") with the number of trades in each; rows without a usable
  `r_multiple` are left out. New `paperGoalRHistogram(goal)` orders the
  buckets and hides the block when no trade has a usable R. The Paper test
  card shows the bars (`data-paper-goal-rhist`, `data-rhist-bucket`,
  `data-rhist-count`): red for the two losing buckets, green for the rest,
  the count on top and the bucket label below. New `.home-rhist*` CSS before
  the RGB block.
- **Best and worst day** (`frontend/src/yearRide.ts`, `SimpleDashboard.tsx`):
  new `yearDays(trades, nowMs)` groups this year's closed trades by UTC day
  and `yearDaysLine(days)` says "Best day: +80.00. Worst day: -30.00. 2 green
  days, 1 red day." ("Only one day so far: +200.00." with one day; "no red
  day" when every day is green). Shown in the What worked card as
  `data-what-works-daystats` after the months line.
- **Daily summary names the paper goal** (`server/engine.py`,
  `_send_daily_summary`): the message now says `paper goal 12/40 trades, PF
  1.80` before the next step, and the `meta` carries `paper_goal`. The plain
  line is shared with the weekly report through `_paper_goal_text(goal)`.
  `docs/API.md` updated.
- **Tests**: new `tests/test_round287.py` (5 tests: R histogram buckets, empty
  histogram, API and snapshot carry it, daily summary names the paper goal,
  daily summary says no trades yet). New
  `frontend/src/__tests__/simple-home-287.test.tsx` (5 tests: by side, year
  days and line, R histogram order and empty, R histogram in the card, by side
  block and day stats in the card).

## Limits

- The R histogram uses the `r_multiple` saved on each trade; a row without it
  is left out, so the bars can add up to fewer trades than the card count.
- The side slice counts a trade without a long or short side as Other.
- The day stats use the UTC day the trade closed, the same clock as the week
  squares and the weekday rows.
- Paper only: the bot never places a real order in this round.
