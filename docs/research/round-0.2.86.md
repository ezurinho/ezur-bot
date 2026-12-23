# Round 0.2.86: the bumpy ride — streaks, recovery factor, profit concentration, months and the underwater curve

This round has no new backtest. The strategy, the profile and the 2027 coin list
stay as they were in round 0.2.80. This round adds the journal numbers that say
how bumpy the ride was: the longest losing and winning streaks and the recovery
factor of the paper test, how much of the year's net came from the best trades,
the best and worst month, and the underwater curve under the account curve.

## What the web research said

We read public guides on trading journal metrics, losing streaks, recovery
factor, profit concentration and the underwater (drawdown) chart before
choosing what to build:

- **Streaks** (fxfoundations.com, tradernotion.com, treydly.com,
  tradingprobability.net, getfundednow.com, algochef.app): the longest losing
  streak is "psychologically important because it tells you what to prepare for
  emotionally" and "determines your required account size to survive normal
  variance". A 50% win rate still produces a run of seven losses fairly
  regularly over a few hundred trades. Journals show the longest losing and
  winning streak, and the money of the costliest losing run ("Largest
  Consecutive Loss").
- **Recovery factor** (forexmechanics.com, backtrex.com, setupbook.io):
  `Recovery Factor = Net profit / Maximum drawdown`; "always pair both with
  trade count and execution drag". It answers a different question from profit
  factor: how much the strategy made for each unit of its worst fall.
- **Profit concentration** (thetradingterminal.com): "Steps. A sudden jump
  caused by a single trade. If most of the climb comes from one or two steps,
  the rest of the curve is flatter than the end point suggests." The year's net
  can be carried by one trade, and the reader should see that share.
- **Months** (tradetideapp.com, mavtradeapp.com, fazencapital.com): the P&L
  calendar and monthly returns table are journal staples: best and worst month,
  green and red months, so the rhythm of the year is visible next to the weeks.
- **Underwater curve** (strateda.com, ordertune.com, pnl.plus,
  thetradingterminal.com): the drawdown chart "plots the percentage decline
  from the equity peak at every point in time. When the strategy hits a new
  equity high, the curve touches zero." The equity curve "highlights progress"
  while the underwater curve "shows you exactly how far below its previous peak
  the strategy sits at every moment, and for how long it stays there". "Max
  drawdown gives one number, while the chart shows the shape."

## What the bot was missing

- The Paper test card showed the deepest fall and how long the money stayed
  under its best day, but not how many losses came in a row nor how much the
  test made for each unit of its worst fall.
- The **What worked this year** card showed the year's net and its costs, but
  not whether one big trade carried the year nor which month was best or worst.
- The **Account curve** card showed the climb but not the dips: how far under
  its best day the curve sat at each point.
- The Words in plain English card had no row for recovery factor or losing
  streak.

## What shipped in 0.2.86

- **Paper test streaks and recovery factor** (`server/paper_goal.py`): the
  paper goal block now carries `longest_loss_streak` and
  `longest_loss_streak_pnl` (the longest run of losing trades and the money
  lost in it; the most negative run when two tie), `longest_win_streak` and
  `longest_win_streak_pnl` (the same for wins; the best run when two tie), and
  `recovery_factor` (`net / max_drawdown`, null while the money never fell). A
  flat trade breaks both runs. The snapshot, `GET /api/paper-goal` and
  `GET /api/brain` carry the same block; `docs/API.md` lists the new fields.
- **Paper test card** (`frontend/src/paperGoal.ts`, `SimpleDashboard.tsx`):
  two new lines in the edge box: `data-paper-goal-streaks` ("Longest losing
  streak: 3 trades in a row (-90.00). Longest winning streak: 2 trades in a
  row (+230.00)."; "No losing streak yet." / "No winning streak yet." when one
  side is missing) and `data-paper-goal-recovery` ("Recovery factor 2.50: net
  money divided by the deepest fall."; "Recovery factor: no fall yet, so there
  is nothing to divide by." without a fall; an older server without the field
  gets the same number from `net / max_drawdown`).
- **What worked card: concentration and months** (`frontend/src/yearRide.ts`,
  `SimpleDashboard.tsx`): new `yearConcentration(trades, nowMs)` and
  `yearConcentrationLine` say "The best trade made 67% of the year's net. The
  best 3 trades made 113%." (only the best trade under 4 trades; "The best
  trade made -5.00. The year is not in profit yet, so there is no share to
  show." when the year is down). New `yearMonths(trades, nowMs)` and
  `yearMonthsLine` group the year's closed trades by UTC month and say "Best
  month: January +80.00. Worst month: July -30.00. 2 green months, 1 red
  month." ("Only one month so far: December +200.00." with one month). Shown
  as `data-what-works-concentration` and `data-what-works-months` after the
  costs line.
- **Underwater strip under the account curve** (`frontend/src/brain.ts`,
  `SimpleDashboard.tsx`, `styles.css`): new `underwaterGeometry(points)` maps
  how far the curve sat under its best day at each point (zero at a new high,
  deeper when the fall is bigger) and `underwaterLine(geo)` says "Deepest fall
  from the best day: 40.00. Right now 30.00 under the best day." ("Right now
  it is at its best day." at a high; "The curve never went under its best
  day." without a fall). The Account curve card shows the red strip
  (`data-underwater`, `data-underwater-max`) and the line
  (`data-underwater-line`). New `.home-underwater*` CSS before the RGB block.
- **Words in plain English**: two new glossary rows: "Recovery factor" and
  "Losing streak" (`data-glossary-row` keys `recovery-factor` and
  `losing-streak`).
- **Tests**: new `tests/test_round286.py` (8 tests: streaks with money, ties
  keep the biggest run, flat trade breaks a streak, recovery factor with a
  fall, null without a fall, negative when the year is down, empty block, API
  and snapshot carry the fields). New
  `frontend/src/__tests__/simple-home-286.test.tsx` (11 tests: streaks line,
  recovery line, concentration, short and losing year, months, underwater
  geometry and line, paper test card, what worked card, account curve strip,
  glossary rows). The glossary row count in `simple-home-280.test.tsx` moved
  from 12 to 14 on purpose.

## Limits

- The streaks and recovery factor are for the paper forward test (closed paper
  trades since 2026-12-23). The concentration and months are for this year's
  closed trades. Both samples are small and one trade can move them a lot.
- A flat trade breaks a streak: "in a row" means consecutive wins or
  consecutive losses.
- The underwater strip uses the same last 20 closed trades as the account
  curve; it is not the whole year.
- Paper only: the bot never places a real order in this round.
