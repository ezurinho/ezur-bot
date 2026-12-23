# Round 0.2.81: paper forward test, goal alert and what the bot was missing

This round has no new backtest. The strategy, the profile and the 2027 coin list
stay as they were in round 0.2.80. This round is about the honest next step
after a backtest: a forward test on paper money, with a clear goal, a clear
progress card and one alert when the goal is reached.

## What the web research said

We read public guides on forward testing, paper trading, trading journals and
bot dashboards before choosing what to build:

- **Forward testing** (backtrex.com, utradealgos.com, lamatrader.com,
  edgeflo.com): a forward test runs the same rules on new data with paper
  money. The usual minimum is 30 setups; 30 to 50 closed trades are needed
  before the win rate and the profit factor mean something. Track the win
  rate, the average R and the profit factor, not only the money.
- **Profit factor sample size** (forexive.com, scaleedge.space): a profit
  factor between 1.2 and 1.5 is a solid real edge; a profit factor above 2.5
  on a small sample usually shrinks when more trades close. A goal of 1.335
  over 40 trades is a modest bar, not a promise.
- **Trading journal metrics** (scaleedge.space): expectancy, R multiple,
  profit factor and drawdown are the four numbers a journal should show.
- **Bot dashboards** (investor40.com, tierzero.dev, meru-technologies.com):
  a good dashboard shows the current state, the recent results, the risk
  before the profit, and the goal progress in plain words.
- **Goals and streaks** (setupbook.io): progress toward a target and a clear
  pass / fail state keep a test honest.
- **Paper-to-live checklist** (mangotheta.com, alphastrat.io,
  quantinsti.com): the strategy must be fully specified, the forward test
  must use the same rules, the fills must be compared with the signal price,
  and there must be loss limits, alerts and logs. A paper fill is not a real
  fill: slippage and fees on a real venue can be worse.
- **Paper against backtest** (algoevidence.com FillLens): compare the paper
  fills with the backtest replayed over the same days. The bot already keeps
  the closed paper book; the forward test reads that same book.

## What the bot was missing

- There was no single place that said how far the forward test is: how many
  paper trades closed since the 0.2.80 release, the profit factor so far, the
  win rate, the average R and the money.
- There was no alert when the goal was reached.
- The weekly report did not mention the forward test.
- The simple home had a goal card for 24,000 a year, but no card for the
  paper test that has to pass first.
- The week squares on the simple home dropped the trades closed on January 1
  to 3 when the week's Monday was in December (the filter used the calendar
  year of the close instead of the Monday of the week).

## What shipped in 0.2.81

- **Paper forward test** (`server/paper_goal.py`): `paper_goal(trades)` reads
  the closed paper trades since `2026-12-23T00:00:00+00:00` (the 0.2.80
  release day). The goal is 40 closed paper trades with a profit factor above
  1.335. The payload carries `trades`, `wins`, `losses`, `flat`,
  `gross_profit`, `gross_loss`, `profit_factor` (null while there is no
  losing trade), `has_losses`, `has_wins`, `win_rate`, `avg_r`, `net`,
  `max_drawdown`, `days`, `trades_to_go`, `progress_pct`, `on_track`,
  `reached` and `status` (`empty`, `below`, `on_track`, `passed`). Trades
  before the start date, trades of another mode and rows without a finite
  `pnl_net` are skipped. A flat trade counts as a trade but is neither a win
  nor a loss.
- **Snapshot and API**: the snapshot carries `paper_goal` (`server/snapshot.py`,
  `server/schemas.py`), `GET /api/brain` carries `paper_goal`, and the new
  `GET /api/paper-goal` returns the same block. `TradingEngine.paper_goal()`
  caches the block until a trade closes.
- **Goal reached alert**: new `alerts.paper_goal` (default true). When the
  40th trade closes and the profit factor is above 1.335, the engine sends
  one alert in the `goal` category ("Paper goal reached: 40 trades closed,
  profit factor 1.52 (target above 1.335).") and saves the
  `paper_goal_reached` key so it never repeats. It also checks once at start
  in case the last trade closed while the app was off.
- **Weekly report**: the weekly summary now ends with the paper goal line
  ("paper goal 12/40 trades, PF 1.80") and carries the goal block in its
  meta.
- **Simple home Paper test card** (`data-paper-goal`): a new card right after
  the "Your goal" card shows the status chip ("Just started", "On track",
  "Below target", "Passed"), "12 of 40 trades", a progress bar, the profit
  factor, the win rate, the average R, the net money, the status line, the
  rule ("The test passes when 40 trades close and the profit factor is above
  1.335."), the hint ("Started 2026-12-23 · 28 trades to go · Paper money
  only. No real order is placed.") and the honest backtest line ("The
  2024-2026 test made profit factor 2.14 over 447 trades. At that pace 40
  trades take about 3 months."). New `frontend/src/paperGoal.ts` helpers and
  `PaperGoalInfo` type.
- **Fix**: `weekSquares` now filters trades by the Monday of their week
  instead of the calendar year of the close, so the first days of January
  count in the week that starts in December.

## Limits

- The forward test starts on 2026-12-23, the 0.2.80 release day. Trades
  closed before that day do not count.
- At the 2024-2026 pace (447 trades in three years, about 149 a year) 40
  trades take about 3 months. The test can take longer if the market is slow.
- The profit factor is noisy on a small sample. One big win or one big loss
  moves it a lot in the first trades. The card says "no losses yet" instead
  of a fake number while there is no losing trade.
- Paper fills are not real fills. The paper book uses the configured fee and
  one tick of slippage; a real venue can fill worse.
- The 2024-2026 numbers (profit factor 2.14 over 447 trades) are in-sample
  research. They are not a promise. The forward test is the honest check.
- Paper only. The bot never places a real order in this round.
