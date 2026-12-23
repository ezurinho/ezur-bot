# Round 0.2.84: when the test ends below target, the weekdays and the hold time, and the R word

This round has no new backtest. The strategy, the profile and the 2027 coin list
stay as they were in round 0.2.80. This round closes three small gaps left on
the Simple home and in the alerts: the bot told you when the paper test passed
but said nothing when it finished below target, the What worked card cut the
year by coin and by exit only, and the Average R on the Paper test card was the
one number there with no plain words in the glossary.

## What the web research said

We read public guides on trading journal reports, breakdowns, strategy decay
and silent bot failures before choosing what to build:

- **Journal breakdowns** (candlelog.com, docs.luxalgo.com, tradezella.com):
  journals slice the same closed trades by symbol, exit, weekday and hold time
  to show where the edge exists and where it breaks down. The day-of-week
  report groups by the day the trade closed with the trade count and the net
  money; the hold time report groups by duration buckets (TradeZella calls it
  Trade Duration). LuxAlgo lists day of week, hold time, symbol and side as the
  breakdown slices.
- **Stops and decay** (anny.trade, midas-club.com, ouinex.com): a strategy is
  supposed to be reviewed against the rules it was written with, not against
  the mood of the last week. Detecting decay means comparing the live record
  with the expected record and deciding on a review; a test that ends below its
  bar is exactly the moment that review is due.
- **Silent failures** (felix.trade, praxis.jesseboudreau.com,
  turbinefi.com): a green process is not proof the strategy is working; alert
  on the state that needs a decision instead of waiting for an error. The
  paper test has two end states, passed and below target, and only one of them
  used to send a message.

## What the bot was missing

- `alerts.paper_goal` sent one alert when the paper forward test passed. When
  40 trades closed below target, nothing was sent: the status chip changed on
  the home but no message arrived, so the end of the test could pass unseen.
- The **What worked this year** card cut the year's trades by coin and by how
  the trade ended. It did not say which weekday closed the money nor how long
  the winners and losers were held, two of the slices journals show.
- The Paper test card shows **Average R** (`+0.07 R`) but the Words in plain
  English card did not explain what R means.

## What shipped in 0.2.84

- **Paper test end alert both ways** (`server/engine.py`,
  `_check_paper_goal_alert`): one alert when the test passes (`info`, message
  "Paper goal reached: 40 trades closed, profit factor 1.52 (target above
  1.335).", key `paper_goal_reached`) and one when 40 trades close below target
  (`warn`, message "Paper test finished below target: 40 trades closed, profit
  factor 0.33 (target above 1.335).", key `paper_goal_failed`). While every
  trade is flat the message says `profit factor no winning trade yet`. Both
  carry the same `meta` plus `reached`. Each fires once; a failed test that
  later climbs above target after more trades still sends the passed alert
  once. The portfolio parent sends it (members keep `alerts.paper_goal` off).
  `alerts.paper_goal` comment in `server/config.py` updated.
- **By weekday and by how long it was held** (`frontend/src/whatWorks.ts`):
  `whatWorks` now returns `byDay` and `byHold` next to `byCoin` and `byExit`.
  `byDay` groups by the UTC weekday the trade closed (`DAY_KEYS`, `DAY_ORDER`,
  `DAY_WORDS`: Monday to Sunday); `byHold` groups the hold time into buckets
  with `holdBucket(hours)` (`HOLD_ORDER`, `HOLD_WORDS`: under 4h, 4h to 1 day,
  1 to 3 days, over 3 days); trades without a usable `opened_ts` are left out
  of the hold rows. Rows sort by trade count, then net money, then weekday or
  bucket order. The What worked card now has four blocks in its 2x2 grid: By
  coin, By how the trade ended, By weekday and By how long it was held (the
  last block is left out when no trade has an open time).
- **Average R in the glossary** (`SimpleDashboard.tsx`): new row "Average R":
  "How much one trade made or lost against the money risked. +1R means the
  trade made back what was risked; -1R means it lost the full risk."
- **Tests**: new `tests/test_round284.py` (6 tests: below-target alert once
  with message, level and meta; flat trades say no winning trade yet; waits for
  40 trades and fires on the closing trade; turned off with
  `alerts.paper_goal`; portfolio parent sends it once and members never; a
  later pass still sends the passed alert). New
  `frontend/src/__tests__/simple-home-284.test.tsx` (6 tests); the glossary row
  count in `simple-home-280.test.tsx` moved from 10 to 11 on purpose.

## Limits

- The weekday is the UTC day the trade closed, the same clock the week squares
  use. It is not the local day in the user's time zone.
- The hold time uses `opened_ts` and `closed_ts`; a row with a missing or
  reversed open time is left out of the hold block.
- Weekday and hold rows carry the trade count for a reason: the year's sample
  is small and one trade can own a whole line; the hint on the card says so.
- Paper only: the bot never places a real order in this round.
