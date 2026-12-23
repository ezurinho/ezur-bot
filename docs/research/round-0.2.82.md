# Round 0.2.82: the breakeven win rate, what worked this year, and what the bot still lacked

This round has no new backtest. The strategy, the profile and the 2027 coin list
stay as they were in round 0.2.80. This round adds the numbers that tell whether
the paper forward test has a real edge at its current win rate, and a plain
card that shows which coin and which exit made or lost the money this year.

## What the web research said

We read public guides on forward testing, trading journals, dashboards and bot
monitoring before choosing what to build:

- **Forward test against the backtest** (pomegra.io, systemly.ai): paper
  results should match the backtest within about 20%; if they do not, the
  system has a real problem. Paper trading is slower but free of hindsight.
  Slippage and fills in paper can be better than on a real venue.
- **Expectancy and win rate** (docs.pineconnector.com, algovistra.com,
  pnlledger.com, swingfolio.com): expectancy per trade is (win fraction x
  average win) minus (loss fraction x average loss), or the total R divided by
  the number of trades. Win rate alone says nothing. Use at least 30 trades.
- **Breakeven win rate** (tradelyze.io, tradepiko.com, signaltrack.io,
  tradernotion.com): breakeven win rate = 1 / (1 + reward-to-risk) = average
  loss / (average win + average loss). At 2:1 you need 33.3% wins; at 3:1 only
  25%. Anything above that threshold makes money.
- **Journal cards** (mindexa.space, cruxjournal.com, expectancyiq.com): the
  small home cards are total P&L, win rate, profit factor, average win and
  loss, trade expectancy, max drawdown.
- **Attribution with counts** (northtrader.com, arizet.com): the same trades
  cut by instrument, session, weekday and hold duration. Watch the trade count
  behind each line, not just the money: "a session with four trades and a
  spectacular total is four trades".
- **Drawdown depth and duration** (interactivebrokers.com, algoway.trade,
  tsverse.pro): how deep and how long a drawdown lasts matters as much as its
  size.
- **Bot failures and monitoring** (farside.app, sita-capital.com,
  nexusfi.com, tradeboticsai.com): overfitting, weak risk management and no
  oversight are the usual reasons a bot fails; monitoring separates routine
  logs from alerts that need action.

## What the bot was missing

- The Paper test card showed the profit factor, the win rate, the average R
  and the net money, but it did not say whether that win rate is above the
  win rate the test needs to break even at its own average win and average
  loss, nor the payoff ratio or the money made per trade on average.
- It did not show how long winners stay in a trade against how long losers
  stay.
- The Simple home had no plain-English breakdown of what made or lost money
  this year: which coin, and how the trades ended (stop, target, end of the
  session), with the trade count next to each line.
- Some exit reasons had no plain words (the trailing stop, the risk guard,
  end of data, a gap past the stop).
- When 40 trades closed below target, the status line still said "0 trades
  left to turn it around".

## What shipped in 0.2.82

- **Paper goal edge numbers** (`server/paper_goal.py`): the block now carries
  `avg_win`, `avg_loss`, `payoff_ratio` (average win / average loss),
  `breakeven_win_rate` (average loss / (average win + average loss), null
  without wins or losses), `beats_breakeven` (the real win rate is above the
  breakeven win rate), `expectancy` (net money per closed trade),
  `avg_hold_hours`, `avg_win_hold_hours` and `avg_loss_hold_hours` (from
  `opened_ts` and `closed_ts`; broken timestamps are skipped). The same block
  travels in the snapshot, `GET /api/paper-goal` and `GET /api/brain`.
- **Paper test card**: new edge box (`data-paper-goal-edge`) with the average
  win, average loss and payoff line (`data-paper-goal-edge-line`), the
  breakeven line in plain words with a good or bad tone
  (`data-paper-goal-need`, `data-beats-breakeven`), the expectancy line
  (`data-paper-goal-expectancy`) and the hold time line
  (`data-paper-goal-hold`). The backtest line now also says how often the
  2024-2026 test won ("It won 28% of them.").
- **What worked this year card** (`data-what-works`): new
  `frontend/src/whatWorks.ts` (`whatWorks(trades, nowMs)`, `exitWord`) cuts the
  year's closed trades two ways: by coin (`data-what-works-coin`) and by how
  the trade ended (`data-what-works-exit`), each row with the trade count and
  the net money, sorted by count. The hint says counts matter more than the
  money and warns when there are fewer than 10 trades ("Only 4 trades this
  year: too few to tell what works."). Empty state: "No closed trades this year
  yet." New CSS with a two-column grid (one column on phones).
- **Plain words for exits**: `exitWord` now also covers the trailing stop, the
  risk guard, `risk_budget_exceeded`, `end_of_data`, `gap_through_stop` and
  `unlabelled`, and it is used by the recent closes list, the today recap and
  the new card.
- **Fix**: when the test has 40 trades and the profit factor is still under
  target, the status line says "Below target: profit factor 0.90 is under
  1.335. 40 trades closed; the test is not passed." instead of "0 trades left
  to turn it around".

## Limits

- The samples are small. Under 10 trades a single trade moves every number this
  round shows; the card says so.
- The breakeven win rate uses the average win and average loss so far. One big
  win or one big loss moves it a lot. It is not a forecast.
- The expectancy per trade is the average of the closed trades so far, not a
  promise about the next trade.
- The guides say paper results should stay within about 20% of the backtest.
  The bot does not replay a backtest over the forward days yet; this round only
  compares the forward win rate with the 2024-2026 win rate as context.
- Paper fills are not real fills. Paper only: the bot never places a real order
  in this round.
