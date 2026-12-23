# Round 0.2.88: steady days and the finish line — consistency, the day ride and the paper test pace

This round has no new backtest. The strategy, the profile and the 2027 coin list
stay as they were in round 0.2.80. This round adds the numbers that say whether
the year is steady and when the paper test should close: the share of the
year's net that came from the best day (the consistency rule prop firms use),
the average green and red day with the longest red day streak, and the pace of
the paper test with the date it closes at that pace.

## What the web research said

We read public guides on consistency rules, trading journals and how long to
paper trade before choosing what to build:

- **Consistency rule** (calculatorai.app, help.onefunded.com, h2tfunding.com,
  tradeify.co): prop firms cap how much of the profit one day may carry. The
  formula is the same everywhere: "best day's profit ÷ profit base × 100".
  CalculatorAI lists the limits read on the firms' own pages in October 2026:
  Topstep Trading Combine 55%, Topstep Express Funded 40%, FTMO 1-Step 50%,
  FTMO Instant 30%, Apex Performance under 50%, Take Profit Trader Test 50%.
  OneFunded shows the whole calculation on the dashboard: "Best Day Profit —
  your largest net closed profit in a single UTC day", "Winning Days Profit —
  the total profit from all your profitable days" and "Current Profit Ratio —
  Best Day Profit divided by Winning Days Profit". CalculatorAI also shows
  the flip side: "Profit you need for your best day to fit = best day ÷ limit"
  and "Still to make = profit you need − profit you have". The lesson for a
  journal: the best day's share of the net says whether the year is steady or
  one lucky session carries it.
- **Average green and red day, longest red streak** (nextpips.com, read in
  round 0.2.87; tradeanalysis.io, tradersabyss.com, help.tradezella.com): the
  daily P&L summary carries the green and red day share, the average green
  and red day, the best and worst day and the longest red streak. The best and
  worst day shipped in 0.2.87; the averages and the red streak did not.
- **Count trades, not weeks** (tesseratrades.com, updated November 2026):
  "Paper trade an algo until it has taken at least 30 trades and covered every
  session and weekday it trades... The answer is a number of trades, not
  weeks: a strategy that trades twice a day gets there in three weeks, one
  that trades twice a week takes about four months." The paper test already
  counts 40 trades; what it did not say is how fast it is filling and when it
  should close at that pace.
- **Journal mistakes** (tradejournallab.com, updated November 2026;
  cmelitegroup.com, October 2026; journalplus.co, December 2026): a journal
  that only records results cannot tell a good decision from a lucky one;
  tags and a short stable list of categories are what turn a pile of trades
  into lessons, and consistency needs written rules scored yes or no. The bot
  is automated and already tags every trade with its exit reason, side, coin
  and hold time, so the missing piece is the steady-days view, not manual tags.

## What the bot was missing

- The **What worked this year** card said how much of the year's net came
  from the best trade, but not how much came from the best day: it could not
  say whether the year was steady or one day carried it.
- The **What worked this year** card named the best and worst day and the
  green and red day counts, but not the average green day, the average red
  day or the longest run of red days.
- The **Paper test** card said "12 of 40 trades" and "28 trades to go", but
  not how fast the test is filling nor when it should close at that pace.
- The Words in plain English card had no row for consistency.

## What shipped in 0.2.88

- **Consistency line in What worked** (`frontend/src/yearRide.ts`,
  `SimpleDashboard.tsx`): new `yearConsistency(trades, nowMs)` returns the
  days, the year's net, the best day and the best day's share of the net
  (`bestSharePct`, null when the year is not in profit). New
  `yearConsistencyLine(cons)` says "The best day made 42% of the year's net.
  Under 50% is steady." ("Over 50% means one day carries the year." above
  half; "The best day made -10.00. The year is not in profit yet, so there is
  no share to show." when the year is down; null under two days). Shown in the
  What worked card as `data-what-works-consistency` after the day stats line.
- **Day ride line in What worked** (`frontend/src/yearRide.ts`,
  `SimpleDashboard.tsx`): `yearDays` now also returns `avgGreen`, `avgRed` and
  `longestRedStreak` (the longest run of red days in date order). New
  `yearDaysRideLine(days)` says "Average green day +1,234.12, average red day
  -186.51. Longest red streak: 1 day." ("Average green day +60.00. No red day
  yet." without a red day; "Average red day -15.00. Longest red streak: 2
  days." without a green day; null under two days). Shown as
  `data-what-works-dayride` after the day stats line.
- **Paper test pace** (`server/paper_goal.py`, `frontend/src/paperGoal.ts`,
  `SimpleDashboard.tsx`): the paper goal block now carries `trades_per_day`
  (closed trades divided by the days since the start), `eta_days` (days left
  at that pace) and `eta_date` (the UTC date the test closes at that pace);
  all null without trades or elapsed time, and `eta_days` and `eta_date` null
  once the test is full. New `paperGoalPaceLine(goal, nowMs)` says "12 trades
  in 17 hours. At this pace, 40 trades close around Dec 25." ("today" when
  the date is today; "in the first hour" under an hour; "in 3 days" after two
  days; falls back to the start date and the trade count when an older server
  sends no pace fields). Shown in the Paper test card as
  `data-paper-goal-pace` after the recovery factor line.
- **Words in plain English** (`SimpleDashboard.tsx`): a new "Consistency" row
  (`data-glossary-row="consistency"`): the share of the year's net that came
  from the best day; under 50% means no single day carries the year. The
  glossary row count in `simple-home-280.test.tsx` moved from 14 to 15 on
  purpose.
- **Docs**: `docs/API.md` lists the new paper goal fields; `docs/README.md`
  adds this note; README release line, research status, Simple home and
  limits updated; the install badge text now matches the current setup exe.
- **Tests**: new `tests/test_round288.py` (5 tests: pace counts, null without
  trades or time, null when full, slow test, API and snapshot carry the
  fields). New `frontend/src/__tests__/simple-home-288.test.tsx` (5 tests:
  consistency and the 50% line, day ride averages and red streak, pace line
  with fallbacks, pace line in the card, day ride and consistency in the
  card).

## Limits

- The consistency share uses the UTC day the trade closed, the same clock as
  the day stats and the week squares; it needs at least two days and a year in
  profit to show a share.
- The day ride averages count only green days and only red days; a flat day
  is neither and breaks a red streak.
- The pace is a projection from the trades closed so far: a fast first day
  moves the close date a lot, and the card says "at this pace", not a promise.
- Paper only: the bot never places a real order in this round.
