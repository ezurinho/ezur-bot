## 0.2.97 - 2026-12-23

- **Web research note (`docs/research/round-0.2.97.md`)**: no new backtest; the strategy, the profile and the 2027 coin list stay as in round 0.2.91. The note collects public guides on the weekly review (trd247.com: five questions — did I follow my rules, what did each mistake cost by tag, which setups worked, did I keep my risk the same, and the one change for next week; "a losing trade that followed the plan is a pass"; "no verdict before about 20 to 30 trades"; "make only one change per week"; edgetrail.app: twelve questions — net in money and R, trades, rules and mistakes, best and worst setup, weekday, daily limits, keep/stop/start, lesson; tradersync.com: six steps — totals, by setup, plan against off-plan, mistakes, time and day, decide; tradelyser.com: three minutes a day, fifteen minutes on Friday, replay the worst trade, write one change down), and lists what the bot was missing and what shipped.
- **Week review helpers (`frontend/src/homeWeekReview.ts`)**: new `homeWeekReview(trades, journal, nowMs)` adds up this week's closed trades from Monday 00:00 UTC to next Monday 00:00 UTC (the same `weekStart` the History week review uses): trades, wins, losses, flats, net, average R, gross profit and loss, profit factor (null without a losing trade), fees, funding, costs, best and worst trade, green and red days, and one row per journal tag (a trade with two tags counts in both rows; tagged and untagged totals count it once). `homeWeekReviewBestLine`, `homeWeekReviewTagLine`, `homeWeekReviewDaysLine` and `homeWeekReviewCostsLine` write the plain lines; `homeWeekReviewSummaryText` writes the copy text.
- **"This week in review" card on the Simple home (`SimpleDashboard.tsx`, `styles.css`)**: a new card right after the week squares (`data-week-review`) shows the week range ("Week of Dec 21 to Dec 27", `data-week-review-range`), three tiles (`data-week-review-trades`, `data-week-review-net`, `data-week-review-pf`) with the trades and wins/losses, the net and average R, and the profit factor with the money made and lost, then the best and worst trade (`data-week-review-best`), the tag rows (`data-week-review-tags`, or `data-week-review-tags-empty`), the green and red days (`data-week-review-days`), the fees and funding line (`data-week-review-costs`) and the small-sample note (`data-week-review-note`: "A week is a small sample: a hint, not a verdict. Paper money only."). With no closed trades this week it says "No trades closed this week yet. The review fills in as trades close." (`data-week-review-empty`).
- **Copy week summary (`SimpleDashboard.tsx`)**: a "copy week summary" button (`data-week-copy`) copies the same review as plain text and says "summary copied", "clipboard not available" or "could not copy" (`data-week-copy-note`).
- **Words in plain English (`SimpleDashboard.tsx`)**: a new "Week review" row (`data-glossary-row="week-review"`): this week from Monday to Sunday: trades, net, average R, best and worst trade, and what each tag made; a week is a small sample, not a verdict. The "Tag" row now names both cards. The glossary row count in `simple-home-280.test.tsx` moved from 21 to 22 on purpose.
- **Tests**: new `frontend/src/__tests__/simple-home-297.test.tsx` (8 tests).
- **Docs**: README release line, research status, Simple home and limits; `docs/README.md` new research note.

## 0.2.96 - 2026-12-23

- **Web research note (`docs/research/round-0.2.96.md`)**: no new backtest; the strategy, the profile and the 2027 coin list stay as in round 0.2.91. The note collects public guides on trade replay (tradezella.com, tradersign.com, tradeassay.com, rbtrading.site, help.tradavity.com: replay the candles of one trade from before the entry to the exit, with the entry, stop and target lines drawn, step one candle at a time or play, and the move in R at each candle; "every trade you've logged has a Replay button"; "journal while it's fresh: your journal sits right beside the chart"), post-trade review (deepvue.com, tradewink.com, tradzy.net: review winners as well as losers, score in R, MFE and MAE show whether the stop was too tight or the exit too early, tag the setup and the mistake right after the replay) and no spoilers (tradeassay.com: replay stops the chart at the fill; the order inside one candle is unknown), and lists what the bot was missing and what shipped.
- **Replay button on recent closes (`SimpleDashboard.tsx`)**: each recent close now has a "replay" button (`data-recent-replay`) next to "add note" / "edit note". It opens the trade replay panel (`TradeReplayPanel`) right under the recent closes list; the same trade toggles it closed ("hide replay"), another trade switches it, and the panel's close button (`data-replay-close`) hides it.
- **The replay panel (`TradeReplayPanel.tsx`, already used in History)**: reads `GET /api/trades/{id}/replay`, draws the candles while the trade was open plus up to 3 on each side, the entry, stop and target lines, the exit dot, prev / play / next and a slider, the step readout with the move in R at each candle ("Candle 4 of 5 · in trade · close 59,050.00"), the best and worst move ("Best +4.29R · worst -0.15R") and the note. When the candles do not cover the trade it says why ("No candles yet. Start the engine so it loads the public candles.").
- **Words in plain English (`SimpleDashboard.tsx`)**: a new "Replay" row (`data-glossary-row="replay"`): the candles while one trade was open, one step at a time, with the move in R at each candle. The glossary row count in `simple-home-280.test.tsx` moved from 20 to 21 on purpose.
- **Tests**: new `frontend/src/__tests__/simple-home-296.test.tsx` (2 tests).
- **Docs**: README release line, research status, Simple home and limits; `docs/README.md` new research note.

## 0.2.95 - 2026-12-23

- **Web research note (`docs/research/round-0.2.95.md`)**: no new backtest; the strategy, the profile and the 2027 coin list stay as in round 0.2.91. The note collects public guides on tag analytics (tradesviz.com, tradersync.com, help.tradezella.com, docs.tradereview.app: tags answer "what kind of trade was this?", one row per tag with the trade count and the money, tag both winners and losers so the report reflects process quality), mistake cost (setupbook.io, tradejournal.ai, jurnl-it.com: the cost is the net result of the trades that carry a tag; per tag: count, sum, average, win rate; a trade with two tags counts once in the total and once under each tag; watch the clean row too), rule adherence (swingfolio.com: fully compliant trades divided by scored trades; it does not prove the process has an edge) and quick journaling (journali.io, sutekka.io: a note and a few tags in under 30 seconds, right where the trade is shown), and lists what the bot was missing and what shipped.
- **Tag performance helpers (`frontend/src/journalStats.ts`)**: new `tagPerformance(trades, journal, nowMs)` adds up this year's closed trades by tag: count, wins, losses and net money per tag, the tagged total, the untagged total and how many trades carry more than one tag; a trade with two tags counts in both tag rows and once in the totals. `tagPerformanceLine(perf)` says "Trades with a tag: 3 trades, +115. Trades with no tag: 23 trades, +11,910. A trade with two tags counts in both rows." (null without tags or trades; singular words for one trade).
- **Shared year filter (`frontend/src/whatWorks.ts`)**: new `yearClosedTrades(trades, nowMs)` returns this year's closed trades with a usable net result; `whatWorks` and `tagPerformance` both use it so the rows and the tag block cover the same trades.
- **"By tag" block on the Simple home (`SimpleDashboard.tsx`)**: the What worked card now has a "By tag" block (`data-what-works-tags`) with one row per tag (`data-what-works-tag`), the trade count and the net money, and the tagged/untagged line (`data-what-works-tags-line`). With no tags yet it says "No trade has a tag yet. Add a tag on a recent close to see what each one makes." (`data-what-works-tags-empty`).
- **Write the journal on the Simple home (`SimpleDashboard.tsx`, `styles.css`)**: each recent close now has an "add note" or "edit note" button (`data-recent-edit`). It opens an inline editor (`data-recent-editor`) with a note box (`data-recent-note`), a tags box (`data-recent-tags`, comma separated), save (`data-recent-save`), clear (`data-recent-clear`), cancel (`data-recent-cancel`) and an error line (`data-recent-error`). Save calls `PUT /api/journal/{id}` and clear calls `DELETE /api/journal/{id}`; the journal on the screen updates right away. New `.simple-list-edit`, `.simple-list-editor`, `.simple-list-field` and `.simple-list-editor-actions` CSS.
- **Words in plain English (`SimpleDashboard.tsx`)**: a new "Tag" row (`data-glossary-row="tag"`): a short word you save on a trade, like plan or chop; the What worked card shows what each tag made. The glossary row count in `simple-home-280.test.tsx` moved from 19 to 20 on purpose.
- **Tests**: new `frontend/src/__tests__/simple-home-295.test.tsx` (4 tests).
- **Docs**: README release line, research status, Simple home and limits; `docs/README.md` new research note.

## 0.2.94 - 2026-12-23

- **Web research note (`docs/research/round-0.2.94.md`)**: no new backtest; the strategy, the profile and the 2027 coin list stay as in round 0.2.91. The note collects public guides on MFE and MAE exit efficiency (edgeveris.com, tradesviz.com, tradejournal.ai, costante.app, traderwaves.com: MFE is the best move a trade reached while open and MAE is the worst; the share of the best move a winner kept and the R left on the table show whether the exit gave back a move that was there), exit insights (tradesviz.com: capture rate, hold to session close and the best repeatable alternative; a low capture rate is a hint to look at the exit, not a verdict on a small sample), rule adherence cost (tradersync.com, nextpips.com, vantagegrid.pro, practiceprocess.app, traderizz.com: the journal should hold what you planned and what you did, with tags and a short note, so the plan can be compared with the result), weekly review questions (trd247.com) and journal guides (tradernotion.com, tradeplanner.ai, tickerly.net, sniperjournal.io, journali.io, edrisfinance.com: a journal only helps when the tags and notes sit next to the trade on the screen you look at every day), and lists what the bot was missing and what shipped.
- **Exit quality helpers (`frontend/src/excursions.ts`)**: new `exitQuality(summary)` reads the excursion summary from `GET /api/stats/excursions` and returns the share of the best move winners kept (`capturePct`, rounded), the R left on the table (`leftOnTableR`) and whether the sample is small (under 10 measured trades); it returns null when there are no candles, no covered trades or no winners. `exitQualityLine(summary)` says "Winners kept 62% of their best move. Left on the table: 2.4R." and adds "Only 4 trades measured so far: a guide, not a verdict." under 10 trades.
- **Exit quality line on the Simple home (`SimpleDashboard.tsx`)**: the What worked card now shows the exit quality line (`data-what-works-exit-quality`) after the consistency line. It reads the excursions endpoint again when the paper trade count changes.
- **Journal tags and notes on recent closes (`SimpleDashboard.tsx`, `styles.css`)**: each recent close in the Simple home now shows the journal tags and the note saved for that trade (`data-recent-journal`, `data-recent-tag`), so what you planned and what you wrote sit next to the result. New `.simple-list-journal`, `.simple-list-tags`, `.simple-list-tag` and `.simple-list-note` CSS.
- **Words in plain English (`SimpleDashboard.tsx`)**: a new "Left on the table" row (`data-glossary-row="left-on-table"`): the best move a winning trade reached minus what it actually made, in R. A low share kept means the exit gave back a move that was there. The glossary row count in `simple-home-280.test.tsx` moved from 18 to 19 on purpose.
- **Tests**: new `frontend/src/__tests__/simple-home-294.test.tsx` (5 tests).
- **Docs**: README release line, research status, Simple home and limits; `docs/README.md` new research note.

## 0.2.93 - 2026-12-23

- **Web research note (`docs/research/round-0.2.93.md`)**: no new backtest; the strategy, the profile and the 2027 coin list stay as in round 0.2.91. The note collects public guides on prop firm compliance dashboards (tradesviz.com, passtraq.com, deliriumoftraders.com: the drawdown buffer gauge and the daily loss limit tracker show the room left before a violation), pass probability simulators (propsurvival.com, propfirmbacktester.com: the pass chance is a projection against the rules, and a bigger sample beats a small one), the state of trade journaling 2026 (tradesviz.com: what do you show a trader who does not have enough data yet?) and what to track in a journal (ardentworkshop.com, traderwaves.com: what you planned, what happened, and the rule you broke), and lists what the bot was missing and what shipped.
- **Snapshot sends the drawdown stop, the position limits and the peak equity (`server/snapshot.py`, `server/schemas.py`, `server/engine.py`, `server/portfolio_engine.py`)**: `risk.limits` now carries `max_drawdown_pct`, `max_concurrent_positions`, `soft_brakes` and `halt_multiple`, and the risk block carries `peak_equity` (the best equity the account has seen, the line the drawdown stop is measured from). Before this round the "Is it safe?" card asked for `max_drawdown_pct` and `max_concurrent_positions` but the snapshot never sent them, so the drawdown stop and the open trade limit never showed on the real app.
- **The "Is it safe?" card tells the truth about the daily stop (`SimpleDashboard.tsx`)**: the daily stop now uses the same limit the engine uses (initial capital times the daily percent, 500 on 25,000 at 2%) instead of 2% of the current equity (741 on 37,025). The Today card and the safe card now say the same number.
- **The drawdown room line (`frontend/src/riskRoom.ts`, `SimpleDashboard.tsx`)**: new `drawdownRoom(equity, peakEquity, limitPct)` works out how far the account is under its best and how much room is left before the drawdown stop, and `drawdownRoomLine` says "The account is at its best: 20% room before the drawdown stop." ("The account is 3% under its best: 17% room before the drawdown stop."; "The account is 20% under its best: past the 20% drawdown stop."; "No drawdown stop is set." without a stop). Shown as `data-safe-drawdown` in the safe card.
- **The test-numbers chance line (`frontend/src/paperGoal.ts`, `SimpleDashboard.tsx`)**: new `paperGoalTestChanceLine(goal, test)` projects the chance to pass at the 2020-2026 test numbers (its win rate and its payoff, at the current average loss): "At the 2020-2026 test numbers (won 30%, payoff 4.74), the chance to pass is about 89%." ("the test would pass even if every trade left loses." when safe; "even winning every trade left would not be enough." when impossible; null without test numbers or a path). It sits next to the current-win-rate chance line as the bigger-sample prior. Shown as `data-paper-goal-test-chance`; the copy summary includes it.
- **Words in plain English (`SimpleDashboard.tsx`)**: the "What the test needs" row now says the chance lines are guesses: one from the trades closed so far, one from the 2020-2026 test numbers.
- **Tests**: new `tests/test_round293.py` (3 tests); new `frontend/src/__tests__/simple-home-293.test.tsx` (7 tests); `simple-home-292.test.tsx` follows the copy summary with the test line.
- **Docs**: README release line, research status, Simple home and limits; `docs/README.md` new research note.

## 0.2.92 - 2026-12-23

- **Web research note (`docs/research/round-0.2.92.md`)**: no new backtest; the strategy, the profile and the 2027 coin list stay as in round 0.2.91. The note collects public guides on paper trading simulators and journals (tradewink.com, traderlog.co, swingfolio.com, traderjournal.app, tradinganalysis.ai: a paper test should say what is missing to pass, not just the score so far), journal metrics (supertrader.me: expectancy, profit factor and drawdown, and a small sample is a guess), prop firm challenge calculators (alamtoolkit.com: the pass chance is a projection from the trades closed so far), journal patterns (tradereveal.com: slice by one dimension, small groups lie) and goals trackers (tradepoa.com), and lists what the bot was missing and what shipped.
- **The need line on the Paper test card (`frontend/src/paperGoal.ts`, `SimpleDashboard.tsx`)**: new `paperGoalPath(goal)` works out how many wins the trades left need to reach the 1.335 profit factor at the current average win and average loss, and `paperGoalNeedLine(goal)` says "To pass at 40 trades, the next 28 trades need at least 7 wins at the current average win and loss. That is 25% of the trades left; the test wins 33% now." ("Even if every trade left loses, the test stays above 1.335." when safe; "Even winning all 28 trades left is not enough at this average win and loss: the test needs bigger wins or smaller losses." when impossible; singular wording when one trade is left; null without trades, when the test is done, or without a win or a loss to average). Shown as `data-paper-goal-to-pass` in the edge box.
- **The chance line on the Paper test card (`frontend/src/paperGoal.ts`, `SimpleDashboard.tsx`)**: new `binomialTail(n, k, p)` gives the chance of at least `k` wins in `n` trades at win rate `p`, and `paperGoalPassChanceLine(goal)` says "At the current win rate, the chance to pass at 40 trades is about 87% (a projection from 12 trades)." ("over 99%" and "under 1%" at the edges; null when the test is safe, impossible, done or has no trades). Shown as `data-paper-goal-chance`.
- **Copy summary (`SimpleDashboard.tsx`, `styles.css`)**: a "copy summary" button (`data-paper-goal-copy`) copies a short plain-text summary of the paper test (count, profit factor, win rate, net, average R, the need line, the chance line and "Paper money only. Not a promise.") and shows a small note (`data-paper-goal-copy-note`: "summary copied", "clipboard not available" or "could not copy"). New `.home-paper-goal-actions`, `.home-paper-goal-copy-btn` and `.home-paper-goal-copy-note` CSS.
- **Words in plain English (`SimpleDashboard.tsx`)**: a new "What the test needs" row (`data-glossary-row="test-needs"`): how many of the trades left must win to reach the 1.335 profit factor at the current average win and loss; the chance line is a guess from the trades closed so far. The glossary row count in `simple-home-280.test.tsx` moved from 17 to 18 on purpose.
- **English in the internals (`server/datasets.py`, `server/holdout.py`, `server/selection.py`, `server/trial_ledger.py`, `research_engine/runner/run_strategy.py`, `research_engine/runner/selection_cycle.py`)**: the last Spanish strings in error messages, short-series reasons and the DSR source label are now plain English ("rule not supported", "prev_hash does not match", "chain_hash does not match", "universe or series too short", "OOS series too short", "group ...", "full universe").
- **Tests**: new `tests/test_round292.py` (5 tests); new `frontend/src/__tests__/simple-home-292.test.tsx` (9 tests); `tests/test_datasets.py` and `tests/test_selection.py` follow the English strings.
- **Docs**: README release line, research status, Simple home and limits; `docs/README.md` new research note.

## 0.2.91 - 2026-12-23

- **Web research note (`docs/research/round-0.2.91.md`)**: the honest 7-year backtest (2020-01-01 to 2026-12-01, sealed holdout untouched) and the pre-registered search to raise the annual return for real. The ideas come from trend-following crypto papers: Zarattini, Pagani and Barbon (2025, "Catching Crypto Trends": Donchian ensemble, volatility sizing, top liquid coins), Khan (2026, "The Turtle Strategy, Put on Trial": 200-day moving average boundary, volatility target, breakeven stop, partial profit), Bui and Nguyen (2026, "AdaptiveTrend": rolling Sharpe coin selection, asymmetric long-short), Karassavidis (2025: multi-horizon trend, ATR trailing stops) and the 2025 momentum and volatility-managed momentum papers. Pre-registration in `docs/research/round-0.2.91-preregistration.md`, raw report in `docs/research/round-0.2.91-report.json`.
- **Core coins in the walk-forward list (`server/config.py`, `server/walk_forward.py`, `server/portfolio_engine.py`)**: `portfolio.core_symbols` (default empty) are always in the yearly coin list, even when they do not pass the bar. `walk_forward_list(..., core=...)` returns the passing coins plus the core coins; the engine passes `core_symbols` at each rebalance. The shipped profile uses core coins BTC, ETH, SOL and XRP (the four coins with a real funding file).
- **New construction (`profiles/okx/config.json`, `config/okx-validation.json`)**: the 7-year test picks the core rule `year_pf16_n75_core_funding` with `corr0_vol048_short085` (max correlation 0, vol target 0.48, short weight 0.85, 4 slots, 6% open risk, 1% risk) and brake 20/100/125: 994 trades, PF 2.03, net 443,839.32, 52.01% a year, closed drawdown 16.91%, marked drawdown 17.24%, no losing year. Without the best trade: 342,446.97, 46.81% a year, same drawdowns, no losing year. The 2024-2026 fresh-start window: 61,772.81 against 54,589.38. The profile now trades BTC, ETH, FIL, SOL and XRP (SOL added to the instruments); the 2027 list is BTC, ETH, FIL, SOL, XRP. No exit change ships.
- **Goal card and Paper test card (`server/goal.py`, `frontend/src/goal.ts`, `SimpleDashboard.tsx`, `liveChecklist.ts`, `paperGoal.ts`)**: the goal card and the Paper test card now show the 2020-2026 numbers: profit factor 2.03 over 994 trades, won 30% of them; with 25,000 the average year is 63,406 and 9,463 is enough for 24,000 a year; the test years are 2020 to 2026; the pace line uses the 7-year window; the Against the old test box and the Before real money checklist compare with the 2020-2026 test.
- **Tests**: new `tests/test_round291.py` (7 tests); the profile and goal assertions in `tests/test_round277.py`, `tests/test_round278.py`, `tests/test_round279.py` and `tests/test_round280.py` follow the new profile and goal numbers; frontend tests in `simple-home-280/281/283/285` follow the new numbers.
- **Docs**: README release line, research status, notes line, Honest coin list, Simple home and limits; `docs/README.md` new research note; `docs/API.md` `core_symbols` and the goal card report; the install badge text now matches the current setup exe.

## 0.2.90 - 2026-12-23

- **Web research note (`docs/research/round-0.2.90.md`)**: no new backtest; the strategy, the profile and the 2027 coin list stay as in round 0.2.80. The note collects public guides on the t-test of the average trade (traderinput.com, lesson 9.3: t = average / standard error, around 2 or more is significant at 5% for large samples; 60 trades averaging +0.215R with a 1.45R spread is t = 1.15, and it would take about 181 trades to reach t = 2), expectancy from your own trades (traderinput.com, lesson 7.1: +0.26R a trade, give or take 0.38R, about 172 trades to tell it from luck), measuring edge with an error bar (marketmonarch.co: t = E / (s / sqrt(n)), reporting edge without uncertainty is reporting a guess), the 2.0 threshold (lmdstoic.com), profit factor on small samples (i-maxprofit.com: under 50 trades it is an anecdote) and trade journal metrics (bifu.co), and lists what the bot was missing and what shipped.
- **t-statistic in the paper goal block (`server/paper_goal.py`)**: the block now carries `r_std` (the sample standard deviation of the trade R multiples; null under two trades with an R), `t_stat` (`avg_r` divided by its standard error `r_std / sqrt(n)`; null without a spread) and `t_trades_needed` (the total number of trades needed for `t_stat` to reach 2.0 at this average and spread; null once the line is reached, without a positive average or without a spread). The snapshot, `GET /api/paper-goal` and `GET /api/brain` carry the same block; `docs/API.md` lists the new fields.
- **t-statistic line on the Paper test card (`frontend/src/paperGoal.ts`, `SimpleDashboard.tsx`)**: new `paperGoalEdgeTLine(goal)` says "The average trade is +0.28R. With 12 trades the t-statistic is 0.97: not enough to say the edge is real yet (2.0 is the usual line). At this spread, about 52 trades are needed to reach it." ("above the usual 2.0 line, so the edge is likely real." once `t_stat` reaches 2.0; "the test is not in profit yet." when the average R is zero or negative; "At this spread it would take many more trades to reach it." when the count is 1000 or more; null under two trades or without a t-statistic). Shown as `data-paper-goal-tstat` after the dependence line.
- **Words in plain English (`SimpleDashboard.tsx`)**: a new "t-statistic" row (`data-glossary-row="t-statistic"`): how many standard errors the average trade sits above zero; around 2 or more means luck alone would rarely produce it, under 2 the sample is still small. The glossary row count in `simple-home-280.test.tsx` moved from 16 to 17 on purpose.
- **Tests**: new `tests/test_round290.py` (5 tests); new `frontend/src/__tests__/simple-home-290.test.tsx` (3 tests).
- **Docs**: README release line, research status, Simple home and limits; `docs/README.md` new research note; `docs/API.md` paper_goal new fields; the install badge text now matches the current setup exe.

## 0.2.89 - 2026-12-23

- **Web research note (`docs/research/round-0.2.89.md`)**: no new backtest; the strategy, the profile and the 2027 coin list stay as in round 0.2.80. The note collects public guides on profit dependence on the best trades (nextpips.com: share of profit = sum of the best N trades / total result, result without them = total - that sum, removing the top 5 percent is a common stress test), the five largest winners test (forextradecapital.com, November 2026: 80 trades, profit factor 1.97 to 1.04 and expectancy 103 to 5.60 after the five best trades), removing the largest winner and the top three (sggroup.jp: 120 trades +10R PF 1.45, largest winner removed -4R PF 0.82, top three removed -11R PF 0.61), removing the best 1, 3 and 5 trades (wildflower.money), profit factor on small samples (i-maxprofit.com: drop the three best trades, under 1.00 means a few good days; the cumulative profit factor plotted across the history) and forward testing (traderizz.com), and lists what the bot was missing and what shipped.
- **Profit dependence in the paper goal block (`server/paper_goal.py`)**: the block now carries `pf_without_best` and `pf_without_top3` (the profit factor after removing the best trade and the 3 best trades; null when no losing trade is left or no trade is left), `net_without_best` and `net_without_top3` (the net money of the same remaining trades) and `cumulative_pf` (the profit factor after each closed trade in close order, null before the first loss). The snapshot, `GET /api/paper-goal` and `GET /api/brain` carry the same block; `docs/API.md` lists the new fields.
- **Dependence line on the Paper test card (`frontend/src/paperGoal.ts`, `SimpleDashboard.tsx`)**: new `paperGoalDependenceLine(goal)` says "Without the best trade, profit factor would be 1.17 (now 2.83). Without the 3 best trades, 0.85. A few big trades carry the test." ("One trade carries the test." when the factor without the best trade is under 1.00; the 3-best part needs more than 3 trades; null under two trades, without a winning and a losing trade, or without the fields). Shown as `data-paper-goal-dependence` after the pace line.
- **Profit factor strip on the Paper test card (`frontend/src/paperGoal.ts`, `SimpleDashboard.tsx`, `styles.css`)**: new `paperGoalPfCurve(goal)` maps `cumulative_pf` onto a small SVG box with the 1.00 break-even line and the target line inside the box, and `paperGoalPfCurveNote(goal)` says "Dashed lines: 1.00 break-even and 1.335 target." Shown after the R histogram as `data-paper-goal-pfcurve` (`data-pfcurve-points`, `data-pfcurve-last`, `data-pfcurve-max`) with the note `data-paper-goal-pfcurve-note`. New `.home-pfcurve*` CSS before the RGB block.
- **Words in plain English (`SimpleDashboard.tsx`)**: a new "Profit dependence" row (`data-glossary-row="profit-dependence"`): what the profit factor would be without the best trade, and without the 3 best trades; under 1.00 means a few big trades carry the test. The glossary row count in `simple-home-280.test.tsx` moved from 15 to 16 on purpose.
- **Tests**: new `tests/test_round289.py` (5 tests); new `frontend/src/__tests__/simple-home-289.test.tsx` (5 tests).
- **Docs**: README release line, research status, Simple home and limits; `docs/README.md` new research note; `docs/API.md` paper_goal new fields; the install badge text now matches the current setup exe.

## 0.2.88 - 2026-12-23

- **Web research note (`docs/research/round-0.2.88.md`)**: no new backtest; the strategy, the profile and the 2027 coin list stay as in round 0.2.80. The note collects public guides on the consistency rule prop firms use (calculatorai.app, help.onefunded.com, h2tfunding.com, tradeify.co: best day's profit divided by the profit base; Topstep 55%, FTMO 50%, FTMO Instant 30%, Apex and Take Profit Trader 50%), the average green and red day and the longest red streak (nextpips.com, tradeanalysis.io, tradersabyss.com, help.tradezella.com), counting trades not weeks before going live (tesseratrades.com) and journal mistakes (tradejournallab.com, cmelitegroup.com, journalplus.co), and lists what the bot was missing and what shipped.
- **Consistency line in What worked (`frontend/src/yearRide.ts`, `SimpleDashboard.tsx`)**: new `yearConsistency(trades, nowMs)` returns the days, the year's net, the best day and the best day's share of the net (`bestSharePct`, null when the year is not in profit). New `yearConsistencyLine(cons)` says "The best day made 42% of the year's net. Under 50% is steady." ("Over 50% means one day carries the year." above half; "The best day made -10.00. The year is not in profit yet, so there is no share to show." when the year is down; null under two days). Shown in the What worked card as `data-what-works-consistency` after the day stats line.
- **Day ride line in What worked (`frontend/src/yearRide.ts`, `SimpleDashboard.tsx`)**: `yearDays` now also returns `avgGreen`, `avgRed` and `longestRedStreak` (the longest run of red days in date order). New `yearDaysRideLine(days)` says "Average green day +1,234.12, average red day -186.51. Longest red streak: 1 day." ("Average green day +60.00. No red day yet." without a red day; "Average red day -15.00. Longest red streak: 2 days." without a green day; null under two days). Shown as `data-what-works-dayride` after the day stats line.
- **Paper test pace (`server/paper_goal.py`, `frontend/src/paperGoal.ts`, `SimpleDashboard.tsx`)**: the paper goal block now carries `trades_per_day` (closed trades divided by the days since the start), `eta_days` (days left at that pace) and `eta_date` (the UTC date the test closes at that pace); all null without trades or elapsed time, and `eta_days` and `eta_date` null once the test is full. New `paperGoalPaceLine(goal, nowMs)` says "12 trades in 17 hours. At this pace, 40 trades close around Dec 25." ("today" when the date is today; "in the first hour" under an hour; "in 3 days" after two days; falls back to the start date and the trade count when an older server sends no pace fields). Shown in the Paper test card as `data-paper-goal-pace` after the recovery factor line.
- **Words in plain English (`SimpleDashboard.tsx`)**: a new "Consistency" row (`data-glossary-row="consistency"`): the share of the year's net that came from the best day; under 50% means no single day carries the year. The glossary row count in `simple-home-280.test.tsx` moved from 14 to 15 on purpose.
- **Tests**: new `tests/test_round288.py` (5 tests); new `frontend/src/__tests__/simple-home-288.test.tsx` (5 tests).
- **Docs**: README release line, research status, Simple home and limits; `docs/README.md` new research note; `docs/API.md` paper_goal `trades_per_day`, `eta_days`, `eta_date`; the install badge text now matches the current setup exe.

## 0.2.87 - 2026-12-23

- **Web research note (`docs/research/round-0.2.87.md`)**: no new backtest; the strategy, the profile and the 2027 coin list stay as in round 0.2.80. The note collects public guides on journal breakdowns by side (tradersync.com, docs.luxalgo.com, help.altrady.com, tradeassay.com), R-multiple distributions (webhelp.tradingdiarypro.com, tradingblox.com, mytradr.app, edgewonk.zendesk.com), daily P&L statistics (tradeanalysis.io, tradersabyss.com, nextpips.com, help.tradezella.com) and daily reports (journalplus.co, daytraders.com), and lists what the bot was missing and what shipped.
- **By side in What worked (`frontend/src/whatWorks.ts`, `SimpleDashboard.tsx`)**: `whatWorks` now returns `bySide` next to `byCoin`, `byExit`, `byDay` and `byHold` (`SIDE_ORDER`, `SIDE_WORDS`: Long, Short, Other; a trade without a long or short side counts as Other). The What worked card has a fifth block "By side" (`data-what-works-sides`, `data-what-works-side` keys `long`, `short`, `other`) with the trade count and the net money on each row.
- **R histogram on the Paper test card (`server/paper_goal.py`, `frontend/src/paperGoal.ts`, `SimpleDashboard.tsx`, `styles.css`)**: the paper goal block now carries `r_histogram`: five buckets (`under_-1` "under -1R", `m1_to_0` "-1R to 0", `0_to_1` "0 to 1R", `1_to_2` "1R to 2R", `over_2` "over 2R") with the number of trades in each; rows without a usable `r_multiple` are left out. New `paperGoalRHistogram(goal)` orders the buckets and hides the block when no trade has a usable R. The Paper test card shows the bars (`data-paper-goal-rhist`, `data-rhist-bucket`, `data-rhist-count`): red for the two losing buckets, green for the rest, the count on top and the bucket label below. New `.home-rhist*` CSS before the RGB block.
- **Best and worst day (`frontend/src/yearRide.ts`, `SimpleDashboard.tsx`)**: new `yearDays(trades, nowMs)` groups this year's closed trades by UTC day and `yearDaysLine(days)` says "Best day: +80.00. Worst day: -30.00. 2 green days, 1 red day." ("Only one day so far: +200.00." with one day; "no red day" when every day is green). Shown in the What worked card as `data-what-works-daystats` after the months line.
- **Daily summary names the paper goal (`server/engine.py`, `_send_daily_summary`)**: the message now says `paper goal 12/40 trades, PF 1.80` before the next step, and the `meta` carries `paper_goal`. The plain line is shared with the weekly report through `_paper_goal_text(goal)`. `docs/API.md` updated.
- **Tests**: new `tests/test_round287.py` (5 tests); new `frontend/src/__tests__/simple-home-287.test.tsx` (5 tests).
- **Docs**: README release line, research status, Simple home, Alerts and limits; `docs/README.md` new research note; `docs/API.md` paper_goal `r_histogram` and daily summary.

## 0.2.86 - 2026-12-23

- **Web research note (`docs/research/round-0.2.86.md`)**: no new backtest; the strategy, the profile and the 2027 coin list stay as in round 0.2.80. The note collects public guides on journal streaks (fxfoundations.com, tradernotion.com, treydly.com, tradingprobability.net, getfundednow.com, algochef.app: the longest losing streak tells you what to prepare for and how much capital to survive), recovery factor (forexmechanics.com, backtrex.com, setupbook.io: net profit over maximum drawdown), profit concentration (thetradingterminal.com: steps, when one or two trades carry the climb), monthly returns (tradetideapp.com, mavtradeapp.com, fazencapital.com) and the underwater drawdown chart (strateda.com, ordertune.com, pnl.plus, thetradingterminal.com), and lists what the bot was missing and what shipped.
- **Paper test streaks and recovery factor (`server/paper_goal.py`)**: the paper goal block now carries `longest_loss_streak` and `longest_loss_streak_pnl` (longest run of losing trades and the money lost in it; the most negative run when two tie), `longest_win_streak` and `longest_win_streak_pnl` (the same for wins; the best run when two tie) and `recovery_factor` (`net / max_drawdown`, null while the money never fell). A flat trade breaks both runs. The snapshot, `GET /api/paper-goal` and `GET /api/brain` carry the same block; `docs/API.md` lists the new fields.
- **Paper test card (`frontend/src/paperGoal.ts`, `SimpleDashboard.tsx`)**: two new lines in the edge box: `data-paper-goal-streaks` ("Longest losing streak: 3 trades in a row (-90.00). Longest winning streak: 2 trades in a row (+230.00)."; "No losing streak yet." / "No winning streak yet." when one side is missing) and `data-paper-goal-recovery` ("Recovery factor 2.50: net money divided by the deepest fall."; "Recovery factor: no fall yet, so there is nothing to divide by." without a fall; an older server without the field gets the same number from `net / max_drawdown`).
- **What worked card: concentration and months (`frontend/src/yearRide.ts`, `SimpleDashboard.tsx`)**: new `yearConcentration(trades, nowMs)` and `yearConcentrationLine` ("The best trade made 67% of the year's net. The best 3 trades made 113%."; only the best trade under 4 trades; "The best trade made -5.00. The year is not in profit yet, so there is no share to show." when the year is down) and `yearMonths(trades, nowMs)` and `yearMonthsLine` ("Best month: January +80.00. Worst month: July -30.00. 2 green months, 1 red month."; "Only one month so far: December +200.00." with one month). Shown as `data-what-works-concentration` and `data-what-works-months` after the costs line.
- **Underwater strip under the account curve (`frontend/src/brain.ts`, `SimpleDashboard.tsx`, `styles.css`)**: new `underwaterGeometry(points)` maps how far the curve sat under its best day at each point (zero at a new high) and `underwaterLine(geo)` says "Deepest fall from the best day: 40.00. Right now 30.00 under the best day." ("Right now it is at its best day." at a high; "The curve never went under its best day." without a fall). The Account curve card shows the red strip (`data-underwater`, `data-underwater-max`) and the line (`data-underwater-line`). New `.home-underwater*` CSS before the RGB block.
- **Words in plain English (`SimpleDashboard.tsx`)**: two new glossary rows: "Recovery factor" and "Losing streak" (`data-glossary-row` keys `recovery-factor` and `losing-streak`).
- **Tests**: new `tests/test_round286.py` (8 tests); new `frontend/src/__tests__/simple-home-286.test.tsx` (11 tests); `frontend/src/__tests__/simple-home-280.test.tsx` glossary row count moved from 12 to 14 on purpose.
- **Docs**: README release line, research status, Simple home, Paper forward test and limits; `docs/README.md` new research note; `docs/API.md` paper_goal new fields.

## 0.2.85 - 2026-12-23

- **Web research note (`docs/research/round-0.2.85.md`)**: no new backtest; the strategy, the profile and the 2027 coin list stay as in round 0.2.80. The note collects public go-to-live checklists (senpi.ai, sharemarket.bot, wiseapple.com, financialmarkets.academy, algomax.ai: a passed forward test, a result that still looks like the backtest, limits and kill switch in place, online with fresh data, a gate not a promise, paper fills are optimistic) and guides on costs eroding the edge (quantpedia.com, alphaarchitect.com, macrosynergy.com), and lists what the bot was missing and what shipped.
- **Before real money card (`frontend/src/liveChecklist.ts`, `SimpleDashboard.tsx`)**: new `liveChecklist(input)` with four checks and a count chip: the paper test passed (40 trades closed, profit factor above 1.335), the paper test looks like the old test (profit factor and win rate inside the 20% band of the 2024-2026 test), the safety limits are on (max order size and daily loss stop read from the live status, kill switch file not there), and the bot is online with fresh data. New card under the Paper test card (`data-ready-card`, `data-ready-done`, `data-ready-total`, `data-ready-state`, `data-ready-count`, `data-ready-item` keys `test`, `match`, `limits`, `live`, `data-ready-check` done or todo, `data-ready-hint`: "These checks are a gate, not a promise. Real fills can be worse than paper. Real money stays off until you turn it on."). The card does not block the real money button.
- **Year costs line (`frontend/src/yearCosts.ts`, `SimpleDashboard.tsx`)**: new `yearCosts(trades, nowMs)` adds up this year's closed trades (fees, funding, net, gross before costs) and `yearCostsLine(costs)` writes it in plain words ("Fees and funding took 4.00 this year. Before them the year would be +74.00.", "Fees and funding added 2.50 this year. Before them the year would be +67.50.", "No fees or funding this year so far."). Shown in the What worked card (`data-what-works-costs`).
- **Fees and funding in the weekly summary (`server/engine.py`, `_send_weekly_summary`)**: the message adds `, fees 2.50` and `, funding -0.50` when they are not zero; the `meta` adds `fees` and `funding` (rounded to 2 decimals). `docs/API.md` updated.
- **Fees and funding in the glossary (`SimpleDashboard.tsx`)**: new row `fees-funding`: "The money the exchange takes on each trade (fees) and the small payment a held trade pays or gets every few hours (funding)."
- **Tests**: new `tests/test_round285.py` (4 tests); new `frontend/src/__tests__/simple-home-285.test.tsx` (11 tests); `frontend/src/__tests__/simple-home-280.test.tsx` glossary row count moved from 11 to 12 on purpose.
- **Docs**: README release line, research status, Simple home, Paper forward test and alerts; `docs/README.md` new research note; `docs/API.md` weekly summary section.

## 0.2.84 - 2026-12-23

- **Web research note (`docs/research/round-0.2.84.md`)**: no new backtest; the strategy, the profile and the 2027 coin list stay as in round 0.2.80. The note collects public guides on journal breakdowns by weekday and hold time (candlelog.com, docs.luxalgo.com, tradezella.com), strategy decay and review rules (anny.trade, midas-club.com, ouinex.com) and silent bot failures (felix.trade, turbinefi.com), and lists what the bot was missing and what shipped.
- **Paper test end alert both ways (`server/engine.py`, `_check_paper_goal_alert`)**: one alert when 40 trades close below target (`warn`, "Paper test finished below target: 40 trades closed, profit factor 0.33 (target above 1.335).", key `paper_goal_failed`) next to the passed alert (`info`, key `paper_goal_reached`); while every trade is flat it says `profit factor no winning trade yet`; both carry the same `meta` plus `reached`. Each fires once, the portfolio parent sends it and members keep `alerts.paper_goal` off, and a failed test that later climbs above target after more trades still sends the passed alert once. `alerts.paper_goal` comment in `server/config.py` updated; `docs/API.md` describes both alerts.
- **By weekday and by how long it was held (`frontend/src/whatWorks.ts`)**: `whatWorks` returns `byDay` (UTC weekday the trade closed, `DAY_KEYS`, `DAY_ORDER`, `DAY_WORDS`) and `byHold` (`holdBucket(hours)`, `HOLD_ORDER`, `HOLD_WORDS`: under 4h, 4h to 1 day, 1 to 3 days, over 3 days) next to `byCoin` and `byExit`; trades without a usable `opened_ts` are left out of the hold rows; rows sort by trade count, net money, then weekday or bucket order. The What worked this year card now has four blocks in its 2x2 grid: By coin, By how the trade ended, By weekday (`data-what-works-days`, `data-what-works-day`) and By how long it was held (`data-what-works-holds`, `data-what-works-hold`, hidden when no trade has an open time).
- **Average R in the glossary (`SimpleDashboard.tsx`)**: new row `average-r`: "How much one trade made or lost against the money risked. +1R means the trade made back what was risked; -1R means it lost the full risk."
- **Tests**: new `tests/test_round284.py` (6 tests); new `frontend/src/__tests__/simple-home-284.test.tsx` (6 tests); `frontend/src/__tests__/simple-home-280.test.tsx` glossary row count moved from 10 to 11 on purpose.
- **Docs**: README release line, research status, Simple home, Paper forward test and alerts; `docs/README.md` new research note; `docs/API.md` goal alert section.

## 0.2.83 - 2026-12-23

- **Web research note (`docs/research/round-0.2.83.md`)**: no new backtest; the strategy, the profile and the 2027 coin list stay as in round 0.2.80. The note collects public guides on paper results against the backtest (stay within about 20% of the backtest; compare profit factor and win rate because money per trade depends on sizing), sample size (30+ trades before the numbers mean something; the error shrinks with the square root of trades), drawdown duration (time under water: how long the money stays under its best day), and trading journal glossaries (win rate, payoff ratio, breakeven win rate, expectancy), and lists what the bot was missing and what shipped.
- **Drawdown wait (`server/paper_goal.py`)**: new fields `max_drawdown_days` (the longest time from the trade that took the curve under the high until the trade that got it back to the high; while the curve is still under, the wait runs until now) and `drawdown_days` (the wait right now; 0 while the money is at its best day), both in days. The snapshot, `GET /api/paper-goal` and `GET /api/brain` carry the same block; `docs/API.md` lists the new fields.
- **Paper test against the old test (`frontend/src/paperGoal.ts`)**: new `paperVsTest(goal, paper)` compares the paper test's profit factor and win rate with the 2024-2026 test on a 20% band (`PAPER_TEST_BAND_PCT`, `PAPER_TEST_ENOUGH_TRADES`). The new box under the backtest line (`data-paper-goal-vs`, `data-paper-goal-vs-tone`) shows "Profit factor 1.80 vs 2.14 in the test: 16% below, inside the 20% band." and "Win rate 33% vs 28% in the test: 18% above, inside the 20% band."; good when both are inside, bad when the profit factor is more than 20% below the test, watch for any other miss; under 30 trades it adds "Only 12 trades so far: the band is a guide, not a verdict."; hidden until the paper test has a profit factor. The numbers compare as they are shown, so the percent matches the reader's own math.
- **Drawdown line on the Paper test card (`frontend/src/paperGoal.ts`)**: new `paperGoalDrawdownLine(goal)`; the edge box ends with `data-paper-goal-dd`: "Deepest fall 80.00. Money stayed under its best day for 9h at the longest." plus "Right now it is 3h under its best day." when the current wait is shorter; "No drawdown yet: the money is at its best day." with no fall; the duration part is left out when an older server sends no duration. CSS `.home-paper-goal-vs*` added before the RGB block.
- **Words in plain English**: four new glossary rows: Win rate, Payoff, Breakeven win rate and Expectancy (`data-glossary-row` keys `win-rate`, `payoff`, `breakeven-win-rate`, `expectancy`).
- **Tests**: new `tests/test_round283.py` (6 tests); new `frontend/src/__tests__/simple-home-283.test.tsx` (9 tests); `frontend/src/__tests__/simple-home-280.test.tsx` glossary row count moved from 6 to 10 on purpose.
- **Docs**: README release line, research status, Simple home, Paper forward test and limits; `docs/README.md` new research note; `docs/API.md` `paper_goal` new fields.

## 0.2.82 - 2026-12-23

- **Web research note (`docs/research/round-0.2.82.md`)**: no new backtest; the strategy, the profile and the 2027 coin list stay as in round 0.2.80. The note collects public guides on forward testing against the backtest (paper results should stay within about 20% of the backtest), expectancy per trade in money and R, the breakeven win rate (`average loss / (average win + average loss)`), the journal cards a home should show, attribution with trade counts behind each line, drawdown depth and duration, bot failures and monitoring, and lists what the bot was missing and what shipped.
- **Paper goal edge numbers (`server/paper_goal.py`)**: the block now carries `avg_win`, `avg_loss`, `payoff_ratio` (`avg_win / avg_loss`), `breakeven_win_rate` (`avg_loss / (avg_win + avg_loss)`), `beats_breakeven` (the real win rate is above the breakeven win rate), `expectancy` (net money per closed trade), `avg_hold_hours`, `avg_win_hold_hours` and `avg_loss_hold_hours` (from `opened_ts` and `closed_ts`; broken timestamps are skipped). `payoff_ratio`, `breakeven_win_rate` and `beats_breakeven` are null while there is no winning or no losing trade; the hold hours are null when no row has a usable pair. The snapshot, `GET /api/paper-goal` and `GET /api/brain` carry the same block.
- **Paper test card**: new edge box (`data-paper-goal-edge`) with the average win, average loss and payoff line (`data-paper-goal-edge-line`: "Average win +112.50 · Average loss -31.25 · Payoff 3.60"), the breakeven line in plain words with a good or bad tone (`data-paper-goal-need`, `data-beats-breakeven`: "Breakeven win rate 22%. The test wins 33%, above breakeven."), the expectancy line (`data-paper-goal-expectancy`: "Each trade made +16.67 on average (+0.07 R).") and the hold time line (`data-paper-goal-hold`: "Winners stay 14h in a trade. Losers stay 5h."). The backtest line now says how often the 2024-2026 test won ("It won 28% of them."). New `paperGoalEdgeLine`, `paperGoalBreakevenLine`, `paperGoalBreakevenTone`, `paperGoalExpectancyLine`, `paperGoalHoldLine` and `formatHoldHours` in `frontend/src/paperGoal.ts`; `PaperGoalInfo` in `frontend/src/types.ts` carries the new fields.
- **What worked this year card (`data-what-works`)**: new `frontend/src/whatWorks.ts` (`whatWorks(trades, nowMs)`, `exitWord`, `EXIT_WORDS`) cuts the year's closed trades two ways: by coin (`data-what-works-coin`) and by how the trade ended (`data-what-works-exit`), each row with the trade count and the net money, sorted by count. The hint says counts matter more than the money and warns when there are fewer than 10 trades ("Only 4 trades this year: too few to tell what works."); empty state: "No closed trades this year yet." New CSS `.home-what-*` with a two-column grid (one column on phones). `exitWord` now also covers the trailing stop, the risk guard, `risk_budget_exceeded`, `end_of_data`, `gap_through_stop` and `unlabelled`, and it is used by the recent closes list, the today recap and the new card.
- **Fix**: when 40 trades closed and the profit factor is still under target, the status line says "Below target: profit factor 0.90 is under 1.335. 40 trades closed; the test is not passed." instead of "0 trades left to turn it around".
- **Tests**: new `tests/test_round282.py` (5 tests: edge metrics with wins, losses and a flat trade, edge without wins or without losses or empty, below breakeven when the win rate is low, hold time skips broken timestamps, `/api/paper-goal`, `/api/brain` and the snapshot carry the edge numbers); new `frontend/src/__tests__/simple-home-282.test.tsx` (11 tests: edge line, breakeven line and tone, expectancy and hold lines, failed 40-trade line, plain exit words, what worked by coin and exit, enough trades, edge numbers in the card, below-breakeven card, what worked card, empty what worked card).
- **Docs**: README release line, research status, features and limits; `docs/API.md` `paper_goal` new fields; `docs/README.md` new research note.

## 0.2.81 - 2026-12-23

- **Web research note (`docs/research/round-0.2.81.md`)**: no new backtest; the strategy, the profile and the 2027 coin list stay as in round 0.2.80. The note collects public guides on forward testing (30+ setups, 30 to 50 trades before the win rate and the profit factor mean something), profit factor sample size (1.2 to 1.5 is a solid edge; above 2.5 on a small sample usually shrinks), trading journal metrics (expectancy, R multiple, profit factor, drawdown), bot dashboards (state, recent results, risk before profit), goals and streaks, the paper-to-live checklist and paper-against-backtest fill comparison, and lists what the bot was missing and what shipped.
- **Paper forward test (`server/paper_goal.py`)**: `paper_goal(trades)` reads the closed paper trades since `2026-12-23T00:00:00+00:00` (the 0.2.80 release day). Goal: 40 closed paper trades with a profit factor above 1.335. The payload carries `start`, `target_trades`, `target_pf`, `trades`, `wins`, `losses`, `flat`, `gross_profit`, `gross_loss`, `profit_factor` (null while there is no losing trade), `has_losses`, `has_wins`, `win_rate`, `avg_r`, `net`, `max_drawdown`, `days`, `trades_to_go`, `progress_pct`, `on_track`, `reached` and `status` (`empty`, `below`, `on_track`, `passed`). Trades before the start date, trades of another mode and rows without a finite `pnl_net` are skipped; a flat trade counts as a trade but is neither a win nor a loss.
- **Snapshot and API**: the snapshot carries `paper_goal` (`server/snapshot.py`, `server/schemas.py`); `TradingEngine.paper_goal()` caches the block until a trade closes and `snapshot()` passes it; `GET /api/brain` carries `paper_goal`; new `GET /api/paper-goal` returns the same block.
- **Goal reached alert**: new `alerts.paper_goal` (default true; `profiles/okx/config.json` sets it). When the 40th trade closes and the profit factor is above 1.335, the engine sends one alert in the `goal` category ("Paper goal reached: 40 trades closed, profit factor 1.52 (target above 1.335).") with the goal numbers in the meta and saves the `paper_goal_reached` key so it never repeats; it also checks once at start in case the last trade closed while the app was off. In the multi-coin portfolio the goal is one book for the whole account: the portfolio engine sends the alert once (members have `paper_goal` off), and `PortfolioEngine.snapshot()` carries `paper_goal` too.
- **Weekly report**: the weekly summary message now ends with the paper goal line ("paper goal 12/40 trades, PF 1.80") and its meta carries `paper_goal`.
- **Simple home Paper test card** (`data-paper-goal`): a new card right after the "Your goal" card shows the status chip (`data-paper-goal-status-word`: "Just started", "On track", "Below target", "Passed"), "12 of 40 trades" (`data-paper-goal-trades`), a progress bar (`data-paper-goal-bar`, `data-paper-goal-pct`), the profit factor (`data-paper-goal-pf`, "no losses yet" when there is no losing trade), the win rate, the average R, the net money, the status line (`data-paper-goal-line`), the rule (`data-paper-goal-rule`: "The test passes when 40 trades close and the profit factor is above 1.335."), the hint (`data-paper-goal-hint`: "Started 2026-12-23 · 28 trades to go · Paper money only. No real order is placed.") and the honest backtest line (`data-paper-goal-backtest`: "The 2024-2026 test made profit factor 2.14 over 447 trades. At that pace 40 trades take about 3 months."). New `frontend/src/paperGoal.ts` (`DEFAULT_PAPER_GOAL`, `paperGoalProgress`, `paperGoalStatus`, `paperGoalPfLabel`, `paperGoalCount`, `paperGoalLine`, `paperGoalRule`, `paperGoalHint`), `PaperGoalInfo` type and `SnapshotData.paper_goal`; new CSS with a fill animation and reduced-motion overrides.
- **Fix**: `weekSquares` now filters trades by the Monday of their week instead of the calendar year of the close, so the first days of January count in the week that starts in December.
- **Tests**: new `tests/test_round281.py` (16 tests: empty goal, wins/losses/flat and drawdown, below target, no losses yet, trades before start and non-paper ignored, pass only with 40 trades and profit factor above 1.335, broken rows skipped, snapshot carries the goal, `/api/paper-goal` and `/api/brain`, profile alert on, portfolio snapshot carries the goal and alerts once, goal alert sent once, goal alert off switch, goal alert waits for the last trade, weekly summary names the paper goal, weekly summary with no trades yet); new `frontend/src/__tests__/simple-home-281.test.tsx` (10 tests: helpers, January week fix, empty card, on-track card, passed card, below-target and no-losses cards, server block); updated the first-week expectation of `frontend/src/__tests__/simple-home-279.test.tsx` (the December days of the week that starts in December now count in that week's square).
- **Docs**: README release line, research status, features, default profile and limits; `docs/API.md` `paper_goal` snapshot field, `/api/paper-goal`, `alerts.paper_goal` and the weekly summary paper goal line; `docs/README.md` new research note.

## 0.2.80 - 2026-12-23

- **Research round 0.2.80 (`docs/research/round-0.2.80.md`, pre-registration `docs/research/round-0.2.80-preregistration.md`, raw report `docs/research/round-0.2.80-report.json`, script `tools/run_280_research.py`)**: the engine's soft brake in the replay, round 3. OKX spot 4h data 2024-01-01..2026-12-01, 28 coins, 5 bps fee, 1 tick slippage, next-open fills, real OKX contract sizes, real Binance funding for BTC, ETH, SOL and XRP, sealed holdout untouched. 32 brake settings, 15 construction variants and 10 combos. The replay now models the engine's soft drawdown brake (`drawdown_limit_pct`, `drawdown_floor`, `drawdown_halt_multiple`): the old engine brake (20, 0.25, 1.5) turns the 0.2.79 chosen replay from 51,567.70 into 49,624.59 (closed drawdown 11.93%, marked 33.48%), which explains the 0.2.79 engine-vs-replay gap. Honest rule `year_pf16_n75` unchanged: 509 trades, PF 1.47, +31,701.84 USDT (+126.8%), max drawdown 18.97% of the peak closed (39.03% marked to market), average year +10,567.28, CAGR 31.39%, losing 2025 (-1,520.44); 2024 +17,857.98, 2026 +15,364.30. Stage 1: the tightest brake that keeps the net is `brake_20_100_125` (limit 20%, floor 1.0, halt multiple 1.25): net 51,567.70, closed drawdown 12.01%, marked 33.46%; every real size cut costs more than 0.1% of the net (floor 0.25: 49,624.59; floor 0.5: 50,259.85; floor 0.75: 50,907.48), so the soft size cut stays off and the halt is armed at 25% closed drawdown. Stage 2: no one-change variant passes alone (slots_4 51,171.59 with 11.42% closed drawdown; vol_044 54,983.36 with 12.55%; vol_045 56,724.67 with 12.82%; risk_105 55,154.28 with 12.58%; short_11 53,160.28 with 12.49%). Stage 3: two combos pass, slots4_vol043 (52,869.52, 11.68%, 28.61%) and slots4_vol044 (54,589.38, 11.94%, 28.40%); the highest net wins. Chosen construction `slots4_vol044` (4 slots, 6% open risk, 1% risk, vol target 44%, max correlation 0.9) with brake `brake_20_100_125`: 447 trades, PF 2.14, win rate 27.96%, +54,589.38 USDT (+218.4%), max drawdown 11.94% of the peak closed (28.40% marked to market), average year +18,196.46, CAGR 47.11%, no losing year (2024 +20,178.87, 2025 +2,212.64, 2026 +32,197.87); capital for 24,000 USDT a year 32,973 USDT. Failing combos: slots4_vol045 56,333.27 (12.19%), slots4_vol044_risk102 56,122.73 (12.16%), slots4_vol044_risk105 58,457.78 (12.50%), slots4_vol044_short105 55,450.47 (12.19%), slots4_vol044_corr088 43,659.93 (13.00%), slots4_vol044_corr092 52,536.80 (13.35%), slots3_vol048 50,424.40 (12.43%), slots3_vol050 52,677.76 (12.92%). Real engine against the replay: old brake check 50,139.13 against the 0.2.79 engine run 50,139.13 (0.00%, accepted); 2024-2026 with the fixed 2026 list (in-sample list): replay 371 / +56,570.64 against the engine 371 / +57,879.90 (net 2.31%, trades 0.00%, within 5%; engine years 2024 +20,656.39, 2025 +4,116.99, 2026 +33,106.40, no losing year); 2026 only with the 2026 list: replay 111 / +16,985.04 against the engine 116 / +16,077.96 (net 5.34%, trades 4.50%; accepted: live signals when the correlation cap skips a coin); walk-forward list, one run per period: replay 447 / +38,231.59 against the engine 460 / +28,578.47 (net 25.25%, trades 2.91%; the replay compounds the years while each engine period starts again at 25,000). Monte Carlo (2,000 draws of one year): chosen construction 149 trades a year, median +47.66% (p5 +0.43%, p95 +153.32%), median max drawdown 7.98% (p95 14.88%), 4.8% chance of a losing year, 0% ruin; 2026 list 111 trades a year, median +66.20% (p5 +7.61%, p95 +210.00%), median max drawdown 7.25% (p95 13.79%), 2.1% chance of a losing year, 0% ruin. Capital for 24,000 USDT a year at the chosen construction's average year: 32,973 USDT.
- **Soft brake in the replay**: `server/portfolio.py` `replay()` accepts `drawdown_limit_pct`, `drawdown_floor` and `drawdown_halt_multiple` (same soft brake as `server/risk.py` `_drawdown_size`: full size until half the limit, linear down to the floor at the limit, no new trades past `limit x halt_multiple` of drawdown from the peak closed equity); `skipped["drawdown"]` counts the halted trades and the result carries the three brake fields.
- **Default profile**: `profiles/okx/config.json` and `config/okx-validation.json` now use 4 open trades at most (was 5) and volatility target 44% (was 42%); the profile brake is `max_drawdown_pct` 20% (same), `soft_brake_floor` 1.0 (was 0.25) and `soft_brake_halt_multiple` 1.25 (was 1.5); the validation config keeps its brakes off with the same floor and halt values. The 2026 list stays BTC, ETH, FIL and XRP and the 2027 list is BTC, ETH, FIL.
- **Weekly report alert**: new `alerts.weekly_summary` (default true). `TradingEngine._send_weekly_summary` sends one report per ISO week (`weekly_summary:<year-Wxx>` key) with the closed trades, wins, losses, P&L, best and worst trade, the year so far and the equity; it fires when a new session opens in a new ISO week and once at boot for the last finished week (`_catch_up_weekly_summary`), and it can be turned off in the profile.
- **Simple home**: new **Your goal** card (`data-goal-card`) with the 24,000 a year goal, this year's money, a progress bar (`data-goal-bar`, `data-goal-pct`), the honest line ("With 25,000 the average year is 18,196. To make 24,000 a year you need about 32,973.") and the test years with "Not a promise."; new **Day / Night** switch (`data-daynight`) in the hero that flips the theme between `wraith` and `daylight`; new **Words in plain English** card (`data-glossary`) with six words (stop, drawdown, profit factor, volatility, walk-forward list, backtest); the week card now says "This week: N trades closed · W won · L lost · +X" (`data-week-line`) and `weekSquares` counts trades, wins and losses per week. New `server/goal.py` (`goal_payload()`) sends the goal numbers in the snapshot (`goal`), with `frontend/src/goal.ts` (`DEFAULT_GOAL`, `goalProgress`, `goalYearsLine`) as the fallback; new `useOptionalTheme()` in `frontend/src/theme.tsx`. New CSS with a fill animation and reduced-motion overrides.
- **Tests**: new `tests/test_round280.py` (8 tests: research report honesty and profile match, profile and validation carry the chosen construction, replay brake cuts size and halts new trades, goal constants match the report and the frontend, snapshot carries the goal payload, weekly summary once per week, weekly summary catch-up after a stopped weekend, weekly summary off switch); updated `tests/test_round277.py`, `tests/test_round278.py` and `tests/test_round279.py` (profile vol target 44%, 4 slots); new `frontend/src/__tests__/simple-home-280.test.tsx` (10 tests: goal helpers, week counts, goal card with honest numbers, goal reached and year down, goal block from the server, day/night switch, plain words card, week line with trades, week line with no trades).
- **Docs**: README research status, default profile, features and limits; `docs/API.md` brake fields, weekly summary alert and goal block; `docs/README.md` new research notes.

## 0.2.79 - 2026-12-23

- **Research round 0.2.79 (`docs/research/round-0.2.79.md`, pre-registration `docs/research/round-0.2.79-preregistration.md`, raw report `docs/research/round-0.2.79-report.json`, script `tools/run_round279_research.py`)**: more profit with the honest method, round 2. OKX spot 4h data 2024-01-01..2026-12-01, 28 coins, 5 bps fee, 1 tick slippage, next-open fills, real OKX contract sizes, real Binance funding for BTC, ETH, SOL and XRP, sealed holdout untouched. 42 rules (36 yearly eligible), 16 construction variants, 8 stage-4 combos and a BTC 200-day SMA regime filter. Honest rule `year_pf16_n75` (coin list chosen every January from closed trades only: prior trades >= 75, PF >= 1.6, net > 0, drawdown <= 25% of 25,000): 509 trades, PF 1.47, +31,701.84 USDT (+126.8%), max drawdown 18.97% of the peak closed (39.03% marked to market), average year +10,567.28, CAGR 31.39%, losing 2025 (-1,520.44); 2024 +17,857.98, 2026 +15,364.30. Lists: 2024-01 AVAX, BTC, ETC, ETH, FIL, NEAR, SOL, XRP; 2025-01 BTC, ETC, ETH, FIL, XRP; 2026-01 BTC, ETH, FIL, XRP; 2027-01 BTC, ETH, FIL (XRP drops: PF 1.52 is below 1.6). Chosen construction `vol_042` (5 slots, 6% open risk, 1% risk, vol target 42%, max correlation 0.9): 487 trades, PF 2.08, +51,567.70 USDT (+206.3%), max drawdown 12.01% of the peak closed (33.46% marked to market), average year +17,189.23, CAGR 45.22%, no losing year (2024 +19,829.60, 2025 +1,685.95, 2026 +30,052.14); capital for 24,000 USDT a year 34,906 USDT. It passes the pre-registered rule (net above the base 40,262.28, closed drawdown at most 12.10%, marked drawdown at most 36.83%); vol_044 (54,983.36, 12.55%) and risk_125 (54,431.22, 12.49%) make more but fail the drawdown limit, and every stage-4 combo fails too (vol_042+risk_110 58,842.35, 13.14%; vol_042+short_14 56,862.07, 13.90%). What did not help: the BTC 200-day SMA regime filter (above: honest 35,089.12 with 18.81% closed drawdown, base 30,623.97; below and short: honest 32,756.36, base 32,542.77), the new yearly rules (PF 1.7 14,540.90; PF 1.8 17,114.98; top 4 17,424.62; top 5 17,186.82; top 6 14,831.62; quarterly PF 1.6 21,659.40; 2-year window 8,883.43; BTC only 31,701.84). Real engine against the replay: 2024-2026 with the fixed 2026 list (in-sample list): replay 371 trades / +52,894.62 against the engine 371 / +50,139.13 (net 5.21%, trades 0.00%; accepted: live signals when a slot or correlation cap skips a coin; engine years 2024 +19,595.98, 2025 +3,584.63, 2026 +26,958.42, no losing year; 22.6% more than the previous round's engine run of +40,879.92); 2026 only with the 2026 list: replay 111 / +16,151.66 against the engine 116 / +12,814.37 (net 20.66%, trades 4.50%; accepted with the same explanation); walk-forward list, one run per period: replay 487 / +36,711.82 against the engine 496 / +25,958.36 (net 29.29%, trades 1.85%; the replay compounds the years while each engine period starts again at 25,000). Monte Carlo (2,000 draws of one year): honest rule 162 trades a year, median +43.71% (p5 +0.46%, p95 +146.68%), median max drawdown 7.78% (p95 15.25%), 4.8% chance of a losing year, 0% ruin; 2026 list 111 trades a year, median +62.58% (p5 +7.30%, p95 +195.75%), median max drawdown 6.93% (p95 13.20%), 2.1% chance of a losing year, 0% ruin. Capital for 24,000 USDT a year at the chosen construction's average year: 34,906 USDT.
- **Walk-forward coin list in the engine**: new `server/walk_forward.py` (`load_walk_forward`, `rebalance_date`, `passing_symbols`, `walk_forward_list`) reads `data/okx/walk_forward.json` (per-coin trades, PF, net and drawdown at 2024-01-01, 2025-01-01, 2026-01-01 and 2027-01-01; rule min trades 75, min PF 1.6, net > 0, drawdown <= 25% of 25,000). When `portfolio.selection` is `walk_forward`, `PortfolioEngine` picks the list for the year at each January rebalance from closed trades only: a coin outside the list keeps managing an open trade but does not open a new one (`TradingEngine._symbol_allowed`, rejection code `not_selected`); `portfolio_info()` now carries `selection`, `active_symbols`, `rebalance_date` and `selected` per member. The installer bundles `data/okx/walk_forward.json`.
- **Default profile**: `profiles/okx/config.json` and `config/okx-validation.json` now use volatility target 42% (was 35%) and `portfolio.selection: "walk_forward"` (was `fixed`); the 2026 list stays BTC, ETH, FIL and XRP and the 2027 list is BTC, ETH, FIL.
- **Simple home**: new **How it works** card (`data-how-it-works`) with three plain steps (look, trade, stop); new **Close now** button (`data-close-now`) in the Open position card with a second press to confirm ("Yes, close now") and a plain error line (`data-close-error`); new **This year, week by week** card (`data-week-card`) with one square per week (`weekSquares` in `SimpleDashboard.tsx`: green made money, red lost it, grey no trades), this week's money (`data-week-this`) and the count of green and red weeks; the trades read now loads up to 1,000 rows so the year is complete. New plain words in `frontend/src/reasons.ts` for `not_selected`. New CSS with fade-in animations and reduced-motion overrides.
- **Tests**: new `tests/test_round279.py` (6 tests: research report honesty and profile match, profile and validation carry the chosen construction, walk-forward file holds the yearly lists, walk-forward helpers read the rule, engine blocks coins outside the yearly list, fixed selection keeps every coin allowed); updated `tests/test_round277.py` and `tests/test_round278.py` (profile vol target 42%); new `frontend/src/__tests__/simple-home-279.test.tsx` (7 tests: week squares helper, no squares before the first week, how it works three steps, week card with this week's money, close now two-step, nothing to close message, no close button without a trade).
- **Docs**: README research status, default profile, features and limits; `docs/API.md` walk-forward selection fields; `docs/README.md` new research notes.


## 0.2.78 - 2026-12-23

- **Research round 0.2.78 (`docs/research/round-0.2.78.md`, pre-registration `docs/research/round-0.2.78-preregistration.md`, raw report `docs/research/round-0.2.78-report.json`, script `tools/run_round278_research.py`)**: more profit with the honest method. OKX spot 4h data 2024-01-01..2026-12-01, 28 coins, 5 bps fee, 1 tick slippage, next-open fills, real OKX contract sizes, real Binance funding for BTC, ETH, SOL and XRP, sealed holdout untouched. 33 rules (28 yearly eligible), 31 construction variants, 2 stage-2 combos. Honest rule `year_pf16_n75` (coin list chosen every January from closed trades only: prior trades >= 75, PF >= 1.6, net > 0, drawdown <= 25% of 25,000): 509 trades, PF 1.47, +31,701.84 USDT (+126.8%), max drawdown 18.97% of the peak closed (39.03% marked to market), average year +10,567.28, CAGR 31.39%, losing 2025 (-1,520.44); 2024 +17,857.98, 2026 +15,364.30. Lists: 2024-01 AVAX, BTC, ETC, ETH, FIL, NEAR, SOL, XRP; 2025-01 BTC, ETC, ETH, FIL, XRP; 2026-01 BTC, ETH, FIL, XRP. Chosen construction `vol_035+corr_09` (5 slots, 6% open risk, 1% risk, vol target 35%, max correlation 0.9): 487 trades, PF 2.09, +40,262.28 USDT (+161.0%), max drawdown 10.10% of the peak closed (34.83% marked to market), average year +13,420.76, CAGR 37.69%, no losing year (2024 +16,262.95, 2025 +1,363.94, 2026 +22,635.40); capital for 24,000 USDT a year 44,707 USDT. Passing variants: vol_035 (38,036.47), short_12 (32,981.69), corr_09 (32,827.59); the combo vol_035+short_12 made more (40,343.96) but its closed drawdown (12.40%) passed the base limit (11.88%), so it fails; vol_035+corr_09 passes. Real engine against the replay: 2026 only with the 2026 list: replay 111 trades / +13,275.31 against the engine 116 / +12,472.35 (net 6.05%, trades 4.50%; accepted: live signals when the correlation cap skips a coin, the correlation values at the blocked trades match the replay exactly); 2024-2026 with the fixed 2026 list (in-sample list): replay 371 / +40,913.44 against the engine 374 / +40,879.92 (net 0.08%, trades 0.81%, within 5%; engine years 2024 +15,647.34, 2025 +2,997.46, 2026 +22,235.14, no losing year); walk-forward list, one run per period: replay 487 / +30,218.98 against the engine 496 / +23,374.06 (net 22.65%, trades 1.85%; 2024 replay 15,867.26 against engine 9,983.85, 2025 1,076.41 against 917.86, 2026 13,275.31 against 12,472.35); the gap is explained by the live signal path when the slot cap or the correlation cap skips a coin. Monte Carlo (2,000 draws of one year): honest rule 162 trades a year, median +35.89% (p5 +0.54%, p95 +114.93%), median max drawdown 6.53% (p95 12.87%), 4.7% chance of a losing year, 0% ruin; 2026 list 111 trades a year, median +50.92% (p5 +6.17%, p95 +150.31%), median max drawdown 5.81% (p95 11.12%), 2.0% chance of a losing year, 0% ruin. Capital for 24,000 USDT a year at the honest rule's average year: 44,707 USDT.
- **Correlation cap in the engine**: new `portfolio.max_correlation` (0.9 in the default profile; 0 turns it off). `PortfolioEngine` compares the last 90 daily returns of the two coins (at least 30 common days, cached per day) and blocks a new trade when an open trade in the same direction moves with this coin: new `PortfolioState.correlation_block`, new `TradingEngine._correlation_block`, new `correlation` rejection in `server/risk.py` (gate `correlation`, message "another open trade in the same direction moves with this coin"). `run_portfolio_backtest` extends the warmup feed to 91 days when the cap is on so the daily returns exist from the first bar. New plain words in `frontend/src/reasons.ts` for `max_concurrent`, `open_risk_limit` and `correlation`.
- **Open risk fix**: `TradingEngine._update_open_risk` now counts only the distance to the stop on the losing side. Before it used the absolute distance from entry to stop, so a stop that trailed past the entry (locked profit) was counted as open risk and blocked good trades. With the fix the fixed 2026 list engine run matches the replay within 0.08% (was 13.28%) and the walk-forward engine run went from +20,708.72 to +23,374.06.
- **Default profile**: `profiles/okx/config.json` and `config/okx-validation.json` now use volatility target 35% (was 30%), max correlation 0.9, min trades 75 and min PF 1.6 (was 50 and 1.3); the 2026 list stays BTC, ETH, FIL and XRP.
- **Simple home**: new row of coin chips (`data-coin-chips`) with one chip per coin of the list: in a trade (with the open money), order ready, waiting or watching, with a soft pulse on the active coin; the ring now shows the time to the next look at the market (the next 4-hour candle) with the line "It looks at the market every 4 hours. Next look in ..." (`nextLookProgress`, `timeframeMinutes`, `timeframeWord` in `SimpleDashboard.tsx`). New CSS with reduced-motion overrides.
- **Tests**: new `tests/test_round278.py` (7 tests: correlation gate plain words and off by default, correlation cap blocks twin coins, correlation between twin coins, open risk does not count locked profit, open risk counts the distance to the stop, research report honesty and profile match); updated `tests/test_round277.py` (profile vol target 35%); new `frontend/src/__tests__/simple-home-278.test.tsx` (5 tests: coin chips plain words, next look hint and ring, no chips when the portfolio is off, timeframe words, next look progress).
- **Docs**: README research status, default profile, features and limits; `docs/API.md` correlation gate and open risk note; `docs/README.md` new research notes.

## 0.2.77 - 2026-12-23

- **Research round 0.2.77 (`docs/research/round-0.2.77.md`, pre-registration `docs/research/round-0.2.77-preregistration.md`, raw report `docs/research/round-0.2.77-report.json`, script `tools/run_round277_research.py`)**: the honest coin list and the real multi-symbol engine. OKX spot 4h data 2024-01-01..2026-12-01, 28 coins, 5 bps fee, 1 tick slippage, next-open fills, real OKX contract sizes, real Binance funding for BTC, ETH, SOL and XRP, sealed holdout untouched. Honest rule `year_pf15_n100` (coin list chosen every January from closed trades only: prior trades >= 100, PF >= 1.5, net > 0, drawdown <= 25% of 25,000): 504 trades, PF 1.40, +26,617.30 USDT (+106.5%), max drawdown 19.51% of the peak, average year +8,872.43, CAGR 27.34%, losing 2025 (-3,538.08); 2024 +16,458.26, 2026 +13,697.12. Lists: 2024-01 AVAX, BTC, ETC, ETH, SOL, XRP; 2025-01 BTC, ETC, ETH, FIL, NEAR, XRP; 2026-01 BTC, ETH, FIL, XRP. Chosen construction `year_pf13_n50_vol30` (5 slots, 6% open risk, 1% risk, vol target 30%): 504 trades, PF 1.91, +29,430.70 USDT (+117.7%), max drawdown 9.88% of the peak closed (36.33% marked to market), average year +9,810.23, CAGR 29.61%, no losing year (2024 +13,130.92, 2025 +196.20, 2026 +16,103.58); capital for 24,000 USDT a year 61,161 USDT. Passing variants: vol30 (Calmar 3.00, chosen), slots3 (1.64), momentum (1.69); vol20, slots8, r05, r15, short07, corr and btc_core do not pass. Real engine against the replay: 2026 only with the 2026 list: replay 125 trades / +10,598.76 against the engine 123 / +10,576.43 (net 0.21%, trades 1.60%, within 5%); 2024-2026 with the fixed 2026 list (in-sample list): replay 385 / +32,134.04 against the engine 373 / +29,517.90 (net 8.14%, trades 3.12%; engine years 2024 +11,077.39, 2025 +2,159.16, 2026 +16,281.25, no losing year); walk-forward list, one run per period: replay 504 / +23,709.25 against the engine 499 / +19,317.03 (net 18.53%, trades 0.99%); the gap is explained by the live signal path when the 5-slot cap skips a coin. Monte Carlo (2,000 draws of one year): honest rule 168 trades a year, median +30.35% (p5 -11.9%, p95 +127.14%), median max drawdown 13.12% (p95 23.97%), 14.6% chance of a losing year, 0% ruin; 2026 list 125 trades a year, median +39.2% (p5 +4.28%, p95 +120.76%), median max drawdown 5.75% (p95 10.44%), 2.5% chance of a losing year, 0% ruin. Capital for 24,000 USDT a year at the honest rule's average year: 67,625 USDT.
- **Real multi-symbol engine**: new `server/portfolio_engine.py` (`PortfolioEngine`, `symbol_settings`, `portfolio_symbols`, `NamespacedStore`). When `portfolio.enabled` is true and the profile has more than one coin, the engine runs one strategy per coin on one shared account: shared equity, day stats, open risk, unrealized and open trade count; the `max_concurrent` gate caps the open trades of the whole portfolio (5 in the default profile) and the `max_open_risk_pct` gate caps the total open risk (6%). New `PortfolioConfig` in `server/config.py` (`enabled`, `symbols`, `max_concurrent`, `max_open_risk_pct`, `risk_pct`, `short_weight`, `vol_target`, `max_correlation`, `selection`, `rebalance`, `min_trades`, `min_pf`, `max_dd_pct`); new `RiskConfig.max_open_risk_pct` and `RiskConfig.funding_filter_bps`; new `ExecutionConfig.funding_files`; new `PortfolioState.open_positions` and `EngineState.open_positions`. `TradingEngine` gains `all_orders()`, `close_positions(reason)`, `cancel_orders()` and a `year` block in `stats()` (this year's net, return, trades, wins and losses); `_process` is split into `_begin_tick`, `_process_symbol` and `_finish_tick`. `GET /api/snapshot` carries `positions` and `portfolio`; `POST /api/position/close` closes every open coin and returns `closed_count` when it closed something; `GET /api/orders` lists every coin's orders.
- **Honest coin list**: `server/portfolio.py` `replay` accepts `max_correlation` and `correlation_at`; the research script builds the yearly walk-forward lists from closed trades only. The shipped profile uses the 2026 list: BTC (primary), ETH, FIL and XRP on the CRYPTO24 session with their real OKX contract sizes, vol target 30%, 1% risk, 5 slots, 6% open risk, trailing stop 4 ATR, one pyramid add at 1R, `auto_start: true`.
- **Real money switch**: new `POST /api/live/arm` (needs `{"confirm": true}`, the OKX keys and no kill switch file; writes `live.broker: "okx"`, `adapter_implemented: true`, `live_enabled: true`, `live_confirmation: "real money on"`, `dry_run: false` and `auto_start: true` into the profile, sets `EZUR_MODE=live` and asks the supervisor to restart) and `POST /api/live/disarm` (writes `live_enabled: false`, `dry_run: true`, sets `EZUR_MODE=paper` and restarts). `server/main.py` re-reads the mode from the environment at start, so the restart lands in the right mode; the engine class is `PortfolioEngine` when the portfolio is on and has more than one coin.
- **Simple home**: new cards **Money made this year** (this year's net, return, trades, wins and losses), **Today**, **Account balance**, **Open position** (with the list of open coins when the portfolio holds more than one), **Is it safe?** (the most it can lose on one trade and in one day, the max drawdown, the open trade limit and whether the money is real) and **Real money** (two-step confirm, missing keys message, live state and "Back to play money"). The hero has only **Start** and **Stop**; the texts are plain words ("Press Start to continue."). New `liveArm` and `liveDisarm` in `frontend/src/api.ts`; new `PortfolioMember` and `PortfolioInfo` types; new CSS for the year card, the safe card, the real money card and the open positions list (soft colors, small animations, reduced-motion overrides).
- **Backtest and feed**: new `MultiCSVFeed` (`server/market/feed.py`) reads one CSV per coin and merges them by time; new `run_portfolio_backtest` (`server/backtest.py`) runs the real `PortfolioEngine` over the bundled 4h files with a warmup feed (ticks before the start only feed the indicators) and the holdout guard.
- **Tests**: new `tests/test_round277.py` (15 tests: portfolio config helpers, `NamespacedStore`, `MultiCSVFeed` merge and window, shared account, single coin matches `run_backtest`, max concurrent, open risk cap, close and cancel, year stats, research report honesty and profile match, live arm/disarm endpoints, position close and orders cancel endpoints); new `frontend/src/__tests__/simple-home-277.test.tsx` (7 tests: year card, safe card, careful when blocked, real money two-step confirm, missing keys message, live state and disarm, portfolio positions list); updated `frontend/src/__tests__/session-ring.test.tsx` (Start instead of Resume) and `tests/test_round261.py` (1% risk in the default profile).
- **Docs**: README research status, default profile section, features and limits; `docs/API.md` new routes and snapshot fields; `docs/README.md` new research notes.

## 0.2.76 - 2026-12-23

- **Research round 0.2.76 (`docs/research/round-0.2.76.md`, pre-registration `docs/research/round-0.2.76-preregistration.md`, raw report `docs/research/round-0.2.76-report.json`, script `tools/run_round276_research.py`, 178 runs, 0 errors)**: the strategy round on more coins, a portfolio, sizing and exits. OKX spot 4h data 2020-01-01..2026-12-01, 28 coins, 5 bps fee, 1 tick slippage, next-open fills, real OKX contract sizes, real Binance funding for BTC, ETH, SOL and XRP, sealed holdout untouched. What survived: volatility target sizing (BTC balanced with vol 30%: 214 trades, PF 2.88, +48,527 USDT, drawdown 10.6%, average year +6,932, CAGR 16.7%, losing 2022 and 2025; vol 20%: +27,781, PF 3.01, drawdown 5.3%, losing 2022 only; fixed 1%: +43,331, PF 2.10, drawdown 13.1%, losing 2025); 8 of 28 coins pass the bar (BTC, ETH, XRP, ETC, SOL, NEAR, AVAX, FIL; new passing coins ETC +13,493 PF 1.39, NEAR +9,410 PF 1.39, FIL +6,042 PF 2.92); ETH +27,867 (PF 1.91, no losing year), SOL +10,433 (PF 1.39), XRP +19,108 (PF 1.52); portfolio replay on one shared 25,000 USDT account: 8 passing coins with 5 open trades at most +412,368 (PF 1.33, average year +58,910, CAGR 50.5%, peak drawdown 32.3%, losing 2025), the same with vol 20% +87,664 (PF 1.77, average year +12,523, CAGR 24.0%, peak drawdown 11.5%, no losing year), BTC alone +44,717 (PF 2.14, peak drawdown 7.3%); walk-forward coin list (prior years only) +22,671 USDT over 2024-2026 (+90.7%, 24.0% a year); costs stress stays positive at 10 bps and 2 ticks (+36,139, PF 1.95) and 15 bps and 3 ticks (+29,978, PF 1.82); Monte Carlo BTC balanced median +12.29% a year, p5 -6.90%, p95 +58.02%, 19% chance of a losing year, 0% chance of a 20% drawdown; 5-slot portfolio median +54.85%, p5 -2.99%, p95 +173.13%, 6.5% chance of a losing year, 10.3% chance of a 20% drawdown; 5-slot portfolio with vol 20% median +21.70%, p5 +0.61%, p95 +68.47%, 4.2% chance of a losing year, 0% chance of a 20% drawdown. What did not help: Kelly sizing (1/8, 1/4 and 1/2 Kelly made +7,089, +9,283 and +15,119 with deeper drawdowns; the drawdown brake stops the engine after 66-68 trades), the short risk factor (70% and 85% pass the Calmar rule by a small margin but the net is 4-8% lower), the exit changes (channel 20 +51,209 with a 15.2% drawdown, stop 2.5 ATR +60,749 with 21.4%, partial exits, time stops, re-entry, break-even changes and the rr target all lower the net), the channel/stop/trail grid (walk-forward +21,793, 5 of 5 years positive, but the balanced parameters made +35,254 over the same 2022-2026 years), the 1-day timeframe (BTC +7,275 against +43,331 on 4h) and the 3 bps funding filter on SOL and XRP (it cut their net by 19% and 29%; BTC and ETH keep it). Capital for 24,000 USDT a year: conservative 480,092; trailing 362,295; balanced 96,929; aggressive 51,804; BTC vol target 30% 86,550; ETH 150,715; SOL 402,579; XRP 219,808; ETC 311,281; NEAR 382,568; FIL 595,841; DCA 1,544,203. Correction: the alt numbers of the earlier round charged BTC funding by mistake; the new round gives each coin its own funding file.
- **Volatility target sizing**: `risk.sizing` accepts `fixed_fractional` (default), `vol_target` and `kelly`. `vol_target` scales the risk budget by `clamp(target_vol_annual / realized 30-day volatility, 0.25, 2.0)` (`vol_lookback_days`); `kelly` uses the closed R multiples (`kelly_fraction`, `kelly_min_trades`, falls back to fixed before enough trades and rejects `kelly_no_edge` when the edge is zero or negative). `short_risk_factor` scales the risk on shorts and `max_gross_leverage` caps the total notional. New `server/risk.py` helpers `kelly_pct` and `_risk_budget`; the engine passes the realized annual volatility and the closed R list to `risk.evaluate`.
- **Portfolio replay**: new `server/portfolio.py` replays closed trades from several coins on one shared account (shared equity, 1% risk per trade, 5 open trades at most, closes before opens at the same time, optional volatility target and extra cost stress) with the closed-trade curve, the marked curve and the peak drawdown. New `server/portfolio_report.py` holds the measured variants and the walk-forward coin list; new `GET /api/portfolio`.
- **Portfolio card in the Lab**: new `PortfolioCard` shows the measured portfolio variants, the passing coins and the walk-forward coin list, with a note that the passing list is chosen in-sample and the engine trades one symbol at a time.
- **Presets**: twelve presets (conservative, trailing, balanced, aggressive, BTC vol target 30%, ETH, SOL, XRP, ETC, NEAR, FIL, DCA). ETH, SOL and XRP use their own funding file; SOL and XRP drop the 3 bps filter. New presets `vol_target`, `etc`, `near` and `fil`.
- **More coins and funding**: 17 new OKX spot 4h files (TRX, XLM, ETC, ATOM, NEAR, FIL, AAVE, UNI, ALGO, HBAR, ICP, SHIB, APT, OP, LDO, ARB, SUI) with manifests, `data/okx/contract_specs.json` extended to 28 symbols, and real Binance funding files for ETH, SOL and XRP (`data/funding/{ETH,SOL,XRP}USDT_funding_binance.csv`). The installer bundles the new CSVs and funding files.
- **Config sizing form**: the Config risk tab has a Position sizing card (mode, target volatility, Kelly fraction, minimum trades, short risk factor, gross leverage cap). The Live tab shows the current funding rate, the next funding time and the filter limit, and the last ten live orders.
- **Annual backtest card**: labels the bundled swap file it uses.
- **Tests**: new `tests/test_risk_sizing_modes.py` (10 tests), `tests/test_portfolio.py` (10 tests), `tests/test_round276.py` (8 tests: portfolio report against the JSON, `/api/portfolio`, sizing config round trip, vol target preset, SOL preset funding, ETC/NEAR/FIL presets, engine runs with vol target and Kelly, live status funding and recent orders); updated `tests/test_round275.py` (preset ids and numbers) and `tests/test_research_status.py` (README quotes the 0.2.76 report and presets). Frontend tests: new `portfolio-card.test.tsx`, updated `config-form.test.ts` and `live-tab.test.tsx`.

## 0.2.75 - 2026-12-23

- **Research round 0.2.75 (`docs/research/round-0.2.75.md`, pre-registration `docs/research/round-0.2.75-preregistration.md`, raw report `docs/research/round-0.2.75-report.json`, script `tools/run_round275_research.py`, 85 runs, 0 errors)**: all eleven ideas tested on OKX spot 4h data 2020-01-01..2026-12-01 with 5 bps fee, 1 tick slippage, next-open fills, real OKX contract sizes, real Binance BTC funding and the sealed holdout untouched. Default profile: 115 trades, PF 2.06, +8,748 USDT (+35.0%), max drawdown 4.4%, average year +1,250 USDT, CAGR 4.4%, 2022 the only losing year. What raised the annual profit: 4 ATR trailing stop at the same 0.5% risk (+11,593 USDT, +32.5%, drawdown 3.5%, no losing year); 1% risk + trailing 4 ATR + one pyramid add at 1R (+43,331 USDT, +173.3%, average year +6,190, CAGR 15.4%, drawdown 13.1%, 2025 the only losing year); 1.5% risk (+81,075, drawdown 28.9%); 2% risk (+98,063, drawdown 44.0%); compounding adds +16,031 USDT over a fixed $250 risk at 1% risk; the 3 bps funding filter recovers 3,541 of the 4,629 USDT funding cost; ETH (+30,998, PF 1.97, no losing year), SOL (+13,178, PF 1.49) and XRP (+17,114, PF 1.54) pass the coin bar with the balanced rules; walk-forward 4 of 5 years positive, +15,863 USDT; Monte Carlo median +12.29% a year, p5 -6.90%, p95 +58.02%, 19% chance of a losing year, 0% chance of a 20% drawdown or ruin. What did not help: the 200-day filter (92 trades, PF 1.93, +6,240), grid (all negative, -784 to -4,141) and DCA (positive but small, +2,720 at 1% risk, average year +389). Capital for 24,000 USDT a year: conservative 480,092; trailing 362,295; balanced 96,929; aggressive 51,804; ETH 135,494; SOL 318,718; XRP 245,408; DCA 1,544,203.
- **Presets in the Lab**: new `server/presets.py` with eight presets (conservative, trailing, balanced, aggressive, eth, sol, xrp, dca), each with its measured numbers, losing years and capital for 24,000 USDT a year. New `GET /api/presets` and `POST /api/presets/apply` (same validated config path as the form). New `PresetsCard` in the Lab with an Apply button; `tests/test_round275.py` checks every preset number against the report JSON.
- **Trailing stop and 200-day filter**: `channel_trend` accepts `target_mode: "trailing"` with `trail_atr_k` (no fixed target) and `filter_days` (0 off; converts days to bars from the median bar step and overrides `filter`). The warmup and the aggregator bar limit follow the longer filter (`_bar_limit`), so a 200-day filter on 4h bars is not cut at 500 bars.
- **Funding in the backtest**: new `FundingSchedule` reads `data/funding/BTCUSDT_funding_binance.csv` (`ts,instrument,funding_rate` or `fundingTime,fundingRate` epoch ms), `execution.funding: "csv"` charges the real funding on each bar the position is open, and `risk.max_funding_bps_8h` skips entries when the 8h funding is above the limit (3 bps in the default profile). The default profile now uses the real BTC-USDT-SWAP contract (0.01 BTC, tick 0.1, tick value 0.001, venue BTC-USDT-SWAP) and the funding CSV.
- **More coins**: the installer bundles the 4h CSVs and manifests for ETH, SOL, BNB, XRP, DOGE, AVAX, LINK, LTC, ADA and DOT plus `data/okx/contract_specs.json` and the funding CSV; `prepare_frozen_home` copies `data/funding` too. The ETH, SOL and XRP presets switch the profile to that coin with its real contract size.
- **Grid and DCA strategies**: new `grid` (anchor bars, step %, take profit %, stop %, optional RSI and slope filters, long-only or both sides) and `dca` (buy every N days, optional buy-below-days filter, take profit and stop in percent), registered in the strategy registry.
- **Real OKX mode with safety limits**: new `server/broker.py` with `OkxPrivateClient` (HMAC-SHA256 signing, OK-ACCESS-KEY/SIGN/TIMESTAMP/PASSPHRASE headers, simulated-trading header, balance, positions, set leverage, place order with TP/SL, cancel, pending orders), `SafetyLimits` and `LiveBroker` (kill switch file, allowed symbols, max order notional 100 USD, max position notional 250 USD, max daily loss 50 USD, max 10 orders a day, leverage 1-10, isolated margin, TP/SL attach, dry run on by default with a JSONL audit log). `TradingEngine(mode="live")` builds the broker and routes entry and exit orders through it; `run.py --live` starts the app in live mode (needs `live.broker = "okx"`, `live_enabled`, `live_confirmation`, `adapter_implemented` and the OKX keys in `OKX_API_KEY` / `OKX_SECRET_KEY` / `OKX_PASSPHRASE`). New `GET /api/live/status`, `POST /api/live/kill` and `DELETE /api/live/kill`; new Live tab in the dashboard with the status and the kill switch.
- **Telegram and Discord alerts**: `alerts.telegram_bot_token`, `alerts.telegram_chat_id` and `alerts.discord_webhook_url` (or `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` / `DISCORD_WEBHOOK_URL`, `EZUR_` prefix also works) add two channels to the notifier for position open and close alerts, with per-channel counters and a test message. The Config form has the three fields.
- **Monte Carlo in the annual report**: `monte_carlo_annual` bootstraps 2,000 one-year runs from the closed trades' return on equity (pnl_net over the equity before the trade), so the pyramid add, fees and funding are in the sample. The annual API payload and the Annual backtest card show the return range, max drawdown range, chance of a losing year, chance of a 20% drawdown and chance of ruin. The annual backtest follows the profile primary coin (`data/okx/{coin}_4h.csv` when it exists, else BTC).
- **Tests**: new `tests/test_round275.py` (45 tests: filter_days, trailing, grid, dca, funding schedule and filter, aggregator bar limit, broker signing and safety limits, execution broker entry/exit, live engine keys, live flag, Telegram/Discord senders, notifier channels, presets API and report match, live status and kill switch, Monte Carlo); updated `tests/test_validation_config.py` (real BTC contract size 0.01 and explicit null contract size), `tests/test_research_status.py` (README quotes the 0.2.75 report and presets). Frontend tests updated for the new Config fields, Live tab, Presets card and Monte Carlo block.

## 0.2.74 - 2026-12-23

- **Startup backfill no longer trades**: ticks with `live=False` (the 240 old candles the public feed replays at start) only feed the indicators. They never call `execution.on_bar` or `_evaluate`, so a restart cannot add historical trades to the paper book. A restored pending order also cannot fill on a candle that closed before the order existed (`bar.t < order.created_ts` is skipped).
- **One-candle delay fixed**: `BarAggregator.close_closed(now)` publishes the open bucket when the tick reaches its close. With the tick stamped at the candle close (CSV, simulated and OKX feeds), a signal on candle B0 is evaluated on B0 and fills at B1 open, which is what the research notes call next-open fills. The pending-order TTL follows the public feed timeframe, so a 4h order is not canceled before the next candle arrives.
- **Auto is opt-in**: `DEFAULT_MODE = "manual"`. A fresh profile starts in Manual, `auto_risk_live` is off, and neither the history memory nor the live preset moves the strategy or the risk until the user turns Full auto on. `tests/test_round212.py` updated.
- **Auto uses the profile base**: `choose_auto_preset`, `explain_preset` and `live_preset` take `base_risk`, `base_trades` and `base_daily_loss`. The base preset, the small-sample branch and the normal band keep the profile's own numbers (0.5% risk, 6 trades a day, 2% daily loss for the default profile), the rules scale from that base, and the Brain panel shows the real base. The engine stores the base from the configured profile and updates it on `PUT /api/config` and `POST /api/config/reset`.
- **Brain reads the real snapshot**: `panic_state` and `decide` read `risk.limits.*`, `risk.equity`, `day_stats.consecutive_losses`, `stats.closed.*` and `data.staleness_ms`; the drawdown comes from the equity curve. `decide` unwraps `stats.closed` through `closed_summary`. New test builds a real snapshot with `SnapshotBuilder.build()`.
- **Public feed asks OKX first**: `SOURCES = ("okx", "binance", "kraken", "coinbase")`; the README and the module docstring say so. Checked on 2026-12-23: OKX returned closed BTC 4h bars from the same machine.
- **Partial exits keep both legs**: the partial leg uses `signal_key = "<key>:partial"` so the unique signal index no longer drops the final close. Both legs are in the book, the equity and the curve.
- **Closed trade and equity point in one transaction**: new `Store.insert_trade_with_equity(trade, equity)`; `_on_trade_closed` uses it, so a crash between the two writes cannot leave a trade without its curve row.
- **English copy**: position open/close alerts, the daily summary, `_side_label`, the paper gate criterion, the review labels, the selection scope values and the resample errors are English. `tests/test_english_copy.py`, `tests/test_frontend_english.py` and `tests/test_cli_english.py` have the new markers.
- **Dead code removed**: `Review2025Card.tsx`, its test, the `review2025` API method and the `Review2025` types. `BacktestCard` labels the history-lab preset as `history lab preset (Auto)`.
- **README**: the false "first start copies the repo paper book" line is reworded; the feed order and the Auto opt-in are described.
- Tests: new `tests/test_review_round3.py` (16 tests), updated `tests/test_brain.py`, `tests/test_round212.py`, `tests/test_feed.py`, `tests/test_okx_feed.py`, `tests/test_alerts.py`, `tests/test_selection.py`, `tests/test_selection_backtest.py`. Paper only.

## 0.2.73 - 2026-12-23

- **Annual backtest**: new `server.annual.annual_report` splits the closed book by UTC year and reports, for each year, trades, win rate, profit factor, net $, return % on the equity the year started with, max drawdown $ and % and fees, plus the total, the average year and the CAGR. The sealed holdout from 2026-12-01 stays untouched: the run stops at that date.
- **Command**: `python -m server.annual` prints the yearly table for the saved profile and the bundled swap 4h history; `python -m server.backtest --annual` prints the same table inside a normal backtest run and `--json` carries it under `annual`.
- **API and card**: new `GET /api/backtest/annual` (last saved report) and `POST /api/backtest/annual` (run the saved profile over the bundled swap 4h history, save the report next to the profile config). The new `AnnualBacktestCard` shows the average year, CAGR, total, trades, win rate, profit factor, max drawdown, losing years and the year table; it lives in Essential → More details → Strategy and at the top of the Lab, with a `Run annual backtest` button.
- **Data in the repo**: `data/okx/BTC-USDT-SWAP_4h.csv` (15,289 rows, 2020-01-01 → 2026-12-23), `BTC-USDT-SWAP_1h.csv` (61,153 rows) and `BTC-USDT-SWAP_1d.csv` (2,548 rows) from the public OKX history-candles API, each with a manifest (SHA-256, rows, range). Funding: `data/funding/BTC-USDT-SWAP_funding.csv` (OKX public funding history, last three months) and `data/funding/BTCUSDT_funding_binance.csv` (7,578 rows, 2020-01 → 2026-11, Binance Vision monthly fundingRate archives). New tools `tools/fetch_okx_funding.py` and `tools/fetch_binance_funding.py`; `tools/fetch_okx_history.py` now accepts `1H`.
- **Default preset over 7 years (2020-01-01 → 2026-12-01, BTC-USDT-SWAP 4h, 5 bps fee, 1 tick slippage, 0.5% risk, break-even 1R)**: 134 trades, win rate 16.4%, profit factor 1.75, net +7,851 USDT (+31.4%), max drawdown 1,393 USDT (5.57%). Average year +1,122 USDT (+4.02%), CAGR +3.98%; 2022 was the only losing year (-234 USDT, PF 0.79). Best year 2024 (+2,563 USDT, +8.91%). The 1h candles aggregated to 4h give 147 trades, PF 1.80, +8,291 USDT (+33.2%), max drawdown 1,760 USDT (7.04%), average +1,184 USDT (+4.27%) a year.
- **Exe**: the swap 4h CSV and its manifest are bundled and copied to `%LOCALAPPDATA%\ezur\data\okx` on first start, so the card works in the installed app.
- Tests: new `tests/test_annual.py`, `tests/test_swap_data.py`, `frontend/src/__tests__/annual-backtest.test.tsx`. Paper only.

## 0.2.72 - 2026-12-22

- **The app fixes a mismatched paper account by itself**: when the saved curve or state does not match the trade book, the app rebuilds the account from the closed trades at boot instead of stopping with `equity_mismatch`. A copy of the database is kept in `backups/` first, and a clean account is left untouched. `POST /api/bot/start` also rebuilds and starts again when the mismatch blocks the start.
- **Rebuild account button**: the Essential hero and the blocked banner show a `Rebuild account` button when the account does not match the book. It calls the new `POST /api/equity/rebuild` route, rebuilds the account from the trade book, starts the bot again if it was blocked, and shows the error in plain words if the book cannot be read.
- **Plain-English error**: the 409 error now reads `equity does not fit the book (...). Rebuild the account and start again.` instead of the Spanish terminal command. The `equity` CLI output is English too.
- **New helper**: `server.equity.repair(db_path, initial, backup_dir, mode)` audits, rebuilds when needed, keeps a copy and reports `{repaired, ok, before, after, backup, error}`.
- Tests: new `tests/test_equity_rebuild_api.py`, new checks in `tests/test_equity_rebuild.py`, updated `tests/test_auto_start.py`, new `frontend/src/__tests__/equity-rebuild.test.tsx`. Paper only.

## 0.2.71 - 2026-12-22

- **Dashboard polish pass**: the dark terminal gets calm depth and a clearer hierarchy without changing any logic. Cards, KPI tiles and the Essential home cards use a soft top light, a hairline border and a short hover lift; the top bar is a blurred glass strip with a thin accent line; the sidebar active item has an accent rail with a soft glow; page titles carry an accent bar; buttons get a hover lift, a press state and a focus ring; the mode switch, segmented tabs and Auto Trading switches use one solid accent pill for the active choice.
- **Charts and meters**: the Essential account curve and the History equity chart draw a gradient area under the line with a soft glow on the line and the last dot; the Auto Trading progress bars use a gradient fill and a glow; the Simple Settings sliders show a filled track up to the thumb and a larger glowing thumb.
- **Auto Trading**: the feed line and the blocked line are full-width status strips with a tone-colored left edge and dot; the risk cells have a soft surface and a hover lift; the preset bars and the Simple/Advanced switch match the rest of the dashboard.
- **Statistics and History**: the Statistics tabs are one segmented bar; the validation gate rows have code chips, a tone-colored left edge and a hover nudge; the History toolbar is one segmented bar, the outcome chips are round, the search field has a proper label and focus ring, and the daily bars brighten on hover.
- **Simple and Advanced**: the header toggle (Essential / Advanced) and its saved preference are unchanged. Essential keeps its three views (Start, Record, Settings) and the Record tools; Advanced keeps the full terminal (Auto Trading, Chart, Operations, Statistics, Laboratory, Configuration, Console, Setup Check).
- **Plain-English copy**: `equity_mismatch` now has a plain reason and an unlock hint instead of `Technical reason: equity_mismatch`; the Essential hero says `no candle yet` instead of `last candle without candle`.
- **Motion and responsive**: page children rise in with a short stagger, the last chart dot pulses, and all new motion stops under `prefers-reduced-motion`. On narrow screens the Statistics tabs and the History toolbar scroll sideways instead of wrapping into many rows.
- Tests: the existing frontend suite (117 files, 734 tests) and backend suite pass; headless renders at 1440x900 and 390x844 show no horizontal overflow. Paper only.

## 0.2.70 - 2026-12-22

- **Risk sizing card (Statistics · Performance)**: new `GET /api/stats/risk-sizing` reads the closed R multiples and returns the win rate, payoff ratio, expectancy, full/half/quarter Kelly fraction and a risk-of-ruin table at 0.25%, 0.5%, 1%, 2% and 5% risk per trade. Each level resamples the closed book with replacement (same seed, same answer) and compounds trade by trade: ruin chance at -20% of capital, loss chance, median and worst-5% final multiple, median and 95th drawdown, expected growth per trade. The current risk row is marked; with no losing trade Kelly stays null and with no edge it is zero. A close with no usable R multiple is counted as unmeasured, never guessed. Read-only; `runs` 1..5000, `horizon` 1..1000, `ruin_pct` (0, 100], `seed` 0..2^31-1, `422` otherwise.
- **Trade replay card (History)**: new `GET /api/trades/{trade_id}/replay?padding=3` returns the candles while one closed trade was open plus up to 20 candles on each side, with the close move in R and the best and worst move inside each candle. The card in the journal editor draws the candles with entry, stop and target lines and steps through them with prev, play, next or a slider. Trades outside the candles, on a finer timeframe or on another symbol answer `available: false` with a reason; an unknown trade is `404`. The order inside one candle is never claimed.
- **English copy fixes**: the last Spanish UI strings are gone (command palette empty line, 2025 review note, saved-runs error in the Lab), and the remaining Spanish comments and edge-guard detail strings in `server/` and `frontend/src/` are plain English. `docs/API.md` is fully English and documents the two new routes.
- **Copy fix**: the impossible-durations warning in Statistics no longer prints a space before its colon.
- Tests: new `tests/test_risk_sizing.py` (12 checks), `tests/test_replay.py` (12 checks), `frontend/src/__tests__/risk-sizing-panel.test.tsx`, `risk-sizing-tab.test.tsx`, `trade-replay-panel.test.tsx` and `history-replay.test.tsx`. Paper only.

## 0.2.69 - 2026-12-22

- **Forward paper quarter (`docs/research/round-0.2.69.md`)**: pre-registered (SHA-256 `b2cf8e7a...`) comparison of the shipped break-even 1R profile against the same profile with `breakeven_at_r = 0.0` on the newest closed quarter 2026-09-01..2026-12-01 UTC, before the sealed holdout. BTC break-even: PF 2.35 over 7 trades, +1,175 USDT, max drawdown 870, -870 without the top 5 (baseline PF 0.00 over 1 trade, -170). BTC at double fees: PF 1.06 over 7 trades, +35 (baseline PF 1.80, +300). ETH break-even: PF 1.15 over 6 trades, +18 (baseline PF 1.52, +48). 11-symbol pool break-even: PF 2.24 over 58 trades, +1,238 (baseline PF 0.57, -122); double fees PF 1.24, +165. Corrected 7-symbol pool: PF 1.71 over 30 trades, +924, -1,303 without the top 5 (baseline PF 0.28, -603); double fees 0.88, -119. This is a newer historical quarter used as a forward paper check; there are 0 live forward trades on the new rule yet. The sealed holdout from 2026-12-01 was not opened.
- **Real OKX contract sizes for the six new alts (`data/okx/contract_specs.json`)**: fetched from the OKX public instruments API on 2026-12-22 and cross-checked with public contract tables. DOGE 1,000 DOGE (tick 0.00001, lot 0.01), ADA 100 ADA (0.0001, 0.1), AVAX/LINK 1 (0.001, 0.1), LTC 1 (0.01, 0.1), DOT 1 (0.0001, 1.0). Applied to the engine as `tick_size`, `tick_value`, `contract_size` and `lot_size = 1` instead of the copied BTC settings.
- **Alt pool after the size fix**: with the pre-registered rule (full out-of-sample 2024-01-01..2026-12-01, break-even n >= 20, PF > 1.10, net > 0, fee x2 PF > 1.00 and net > 0), **ADA** (PF 1.62, +2,280; fee x2 1.63, +2,064) and **DOT** (PF 1.33, +323; fee x2 1.25, +245) stay. **DOGE** (1.05), **AVAX** (1.09), **LINK** (0.99, -24) and **LTC** (0.61, -1,424) have no edge after the fix and are dropped from the corrected pool. No parameter was tuned to rescue a symbol.
- **Research sources**: recent break-even tests (CoinNudge 313 entries, BotLab 1,509 trades, TeachTrades 30 combinations, RezSync 23,000 trades, ChartsPod) and alt trend studies (Janorium unseen perpetuals, Zarattini et al. Catching Crypto Trends, Tickfloor, Hyperfolio) are cited in the note.
- **Release decision**: all four pre-registered release conditions pass, so 0.2.69 ships. The pass is thin: the quarter sample is tiny, BTC fee-x2 PF is 1.06, the corrected pool loses at double fees, and ADA lost in the quarter. Default preset unchanged: break-even 1R, BTC 4h, paper only.
- **README**: English research status has the forward-quarter numbers, the real contract sizes and the kept/dropped alts; `tests/test_round269.py` and `tests/test_research_status.py` check the README against the report JSON.

## 0.2.68 - 2026-12-22

- **Break-even 1R is now in the default 4h BTC preset**: `profiles/okx/config.json`, `config/okx-4h-trend.json` and `config/okx-validation.json` set `risk.breakeven_at_r: 1.0` (the stop moves to entry plus one tick at +1R). Strategy parameters (channel 30, SMA 200 filter, ADX(14) >= 25, 3 ATR stop, 6R target), 0.5% risk, 5 bps fee and the paper-only flags are unchanged. `profiles/okx-breakeven/` stays as a side-by-side paper profile with the same rule.
- **Pre-registered validation (`docs/research/round-0.2.68.md`)**: new OKX 4h files fetched fresh through 2026-12-21 for DOGE, AVAX, LINK, LTC, ADA and DOT (manifests verified), 11 symbols in total, fit 2020-2023 and validation 2024-01-01..2026-12-01 with the sealed holdout untouched. Break-even 1R beat the old preset out of sample on BTC (PF 2.30 over 60 trades, +6,395 USDT, +600 without the top 5, DD 1,414; at 10 bps PF 2.00, +3,937) and pooled (PF 2.00 over 694 trades, +6,978, against 1.49 over 475, +3,906 for the old preset), won all four validation folds and repeated on independent Binance 4h BTC data (PF 2.22 over 62 trades, +6,117, +421 without the top 5; 1.93 / +3,776 at 10 bps).
- **Rejected and left off**: SMA slope filters (`filter_slope_bars`), ATR volatility caps (`atr_pct_max`), time stops, opposite-signal exit, trailing stops, partial exits, pyramiding and the earlier 4R / no-Monday / structural-stop plan. The new `filter_slope_bars` and `atr_pct_max` fields ship off by default with unit tests.
- **Honest limits**: the six new alt files trade tiny units because the profile uses the BTC contract settings, so the edge is on BTC and ETH (SOL and XRP are near zero or worse); no funding cost; no live forward trades on the new rule yet. Paper only.
- **README**: English research status updated with the real OKX and Binance numbers; `tests/test_research_status.py` and new `tests/test_round268.py` check them against the report JSON.

## 0.2.67 - 2026-12-22

- **Installer and release tests**: new `tests/test_installer.py` checks the Inno Setup script, the PyInstaller spec and the Windows release workflow together: per-user install folder, stable app id, English-only wizard, Start Menu and desktop shortcuts, no `[UninstallDelete]` so the paper history stays, every bundled file exists, the registry key matches the app id, every checksummed asset is uploaded, and the release is signed. The Windows CI job now compiles the installer with a stub exe on every pull request, so a broken installer script fails before the tag.
- **English cleanup**: the remaining Spanish comments, docstrings and messages in `server/`, `tests/`, `scripts/` and the main docs are plain English now. Promotion check names are English (`oos_profit_factor`, `oos_trades`, `cost_per_trade`, `pf_doubled_cost`, `cycle_pbo`, `cycle_dsr`, `cycle_dataset`, `cycle_declare_candidate`, `holdout_attestation`, `holdout_identity`, `holdout_window`, `holdout_single`, `holdout_no_incidents`), the paper gate status values are `pass`, `fail`, `pending` and `insufficient_sample`, and the promotion and selection CLI tables print English headers. The English gate now also scans `server/` subfolders, docstrings and comments, and the docs index descriptions.
- **Research status in the README**: a new section says plainly that this is a research lab, not a proven bot, with the real out-of-sample numbers from round 0.2.65 (default 4h BTC profile PF 1.67 over 44 trades, -1,827 USDT without the top 5; break-even 1R profile PF 2.30 over 60 trades, +600 without the top 5, -394 at double fees). `tests/test_research_status.py` checks the README numbers against the report JSON.
- **Docs**: `docs/OPERACION.md`, `docs/UI.md`, `docs/ESTRATEGIA_REFERENCIA.md`, `docs/BACKTEST_REAL.md`, `docs/DECISIONES.md`, `docs/API.md` and the docs index are in simple English; the doc headings and index lines match.
- Tests: new `tests/test_installer.py` (11 checks), `tests/test_research_status.py` (3 checks) and new English gate checks. Paper only.

## 0.2.66 - 2026-12-22

- **Review tab in Statistics**: a new tab with three cards for the closed paper book.
- **Trade excursions (MFE and MAE)**: for each closed trade the app reads the candles while it was open and shows the best move in favor (MFE) and the worst move against (MAE) in R, the share of the best move kept by winners, how much winners gave back, how many winners were losing at some point, and the average best move of trades closed by the stop. The risk distance comes from the trade's own R multiple, so a trailing stop does not shrink it. Trades outside the loaded candles, or on a finer timeframe than the candles, are counted as uncovered or misaligned and never guessed. The card reads the engine candles first, then the shared public candle cache, and says which source it used.
- **Cost stress**: rescales the fees saved on each close to 1x, 1.5x, 2x and 3x, shows the net result and profit factor at each level, the break-even fee multiple, the share of the result taken by fees, and the cost of extra slippage of 1, 5 and 10 bp per side on the entry and exit notional.
- **Versus buy and hold**: compares the closed book with buying the primary symbol at the open of the first trade candle and selling at the close of the last candle that closed inside the window, with no fees and no funding. Shows both returns, the profit on the same capital, both max drawdowns and who is ahead.
- **API**: new read-only routes `GET /api/stats/excursions`, `GET /api/stats/cost-stress` and `GET /api/stats/benchmark`; documented in `docs/API.md`.
- Tests: new `tests/test_excursions.py`, `tests/test_cost_stress.py`, `tests/test_benchmark.py`, `frontend/src/__tests__/review-panels.test.tsx` and `frontend/src/__tests__/review-tab.test.tsx`. Paper only.

## 0.2.65 - 2026-12-22

- **Automatic updates**: the app now checks GitHub for a new release by itself, downloads `ezur.exe`, checks it and restarts with no clicks. The check runs 45 seconds after start and every 6 hours after that. `EZUR_AUTO_UPDATE=0` turns the automatic install off (the version chip still works by hand), `EZUR_UPDATE_CHECK=0` turns every check off, and `EZUR_UPDATE_INTERVAL_S` / `EZUR_UPDATE_FIRST_DELAY_S` change the timing.
- **Signed releases and fail-closed checks**: every release now carries `SHA256SUMS.txt.sig`, an Ed25519 signature over `SHA256SUMS.txt`. The public key is pinned in `server/update.py`; the private key lives only in the `EZUR_UPDATE_SIGNING_KEY` GitHub Actions secret. The app installs nothing unless the signature, the sha256 digest and the file size all match. A release without a valid signature is shown as blocked, never installed.
- **Rollback and bad-build guard**: the old exe stays as `ezur.exe.old` until the new build answers `/api/health` with its version. A watchdog (`--update-watch`) puts the old exe back if the new build does not start, remembers that version as bad and starts the old build again. The updater also refuses any release older than the highest version ever installed (rollback protection). State lives in `%LOCALAPPDATA%\ezur\update_state.json`.
- **Release pipeline**: pushing a `v*` tag now builds and publishes the release by itself (release + tag + assets), and the workflow signs the checksum file and fails if the signing key is missing.
- **Dashboard look and feel**: the default Wraith theme now uses the same ink-green and emerald palette as the logo, with muted text at 5.2:1 contrast or better on every surface. The Essential home swaps the decorative orb for a session ring that shows how much time is left in the trading session, and the empty closes box now says what will appear and offers Resume when the engine is stopped. "More details" is grouped into Risk today, Performance, Strategy and Alerts. The brand in the top bar goes back to Start, the feed chips sit in one group, and the shell has a skip link, a page heading and visible focus rings on the fields that used to hide them.
- **English copy fixes**: the Statistics funnel printed the raw Spanish verdict key (`RECHASADA`), the Operations page had an `Emergencia` button and `Address` for the side, the Laboratory checkbox said `Medir G8 y G2`, the Configuration help text had broken words (`yesmbolo`, `reheats`), and the reasoning panel said `Parado`, `Rechazada` and `Vigilando`. All of them are plain English now. The Essential Record page no longer shows the advanced Brain panel.
- Tests: new `frontend/src/__tests__/session-ring.test.tsx`, `frontend/src/__tests__/funnel-verdict.test.tsx` and `tests/test_ui_shell_css.py` (skip link, session ring, focus rings, contrast of the default theme); `test_frontend_english.py` bans the Spanish words that leaked. Paper only.

## 0.2.64 - 2026-12-22

- **Fresh public candles for the exe and the web run**: new `feed.provider: "public"` fetches closed bars at the strategy timeframe from Binance Vision, then Kraken, Coinbase and OKX, and keeps one shared cache in `%LOCALAPPDATA%\ezur\market` (`EZUR_MARKET_DIR` overrides it). Old 4h/1d profiles on the OKX 1m feed are moved once with a `.before-public-feed.bak` backup. The Auto Trading feed chip shows the last candle clock time and age; the engine scales freshness to the timeframe (4h: ok up to 3 min after next close, stale after 15 min) and blocks new entries on stale data. `start.bat` / `run.py --shared` use the same account folder as the exe.
- **Separate break-even 1R paper profile**: `profiles/okx-breakeven/config.json` (BTC 4h, paper only, `risk.breakeven_at_r: 1.0`). Default profile keeps its strategy and risk values.
- **Engine mechanics**: partial exit (`partial_exit_at_r`, `partial_exit_fraction`), pyramiding (`pyramid_at_r`, `pyramid_add_fraction`, `max_pyramid_adds`), re-entry after a stop on reclaim (`reentry_after_stop`, `reentry_window_bars`) and fixed-dollar risk (`fixed_risk_amount`); all covered by engine tests.
- **Research (`docs/research/round-0.2.65.md`)**: 0.2.65 research note on break-even, the plan (4R target, no-Monday, ATR stop, fixed $2,500 risk, 40-unit cap, 856-session window), Binance Vision 1h/4h/1d data, partial/pyramid/re-entry, fee x2, drop-top-5 and walk-forward. No candidate is adopted without out-of-sample improvement; default profile unchanged.
- **UI**: Auto Trading opens in Simple mode with a Simple/Advanced toggle; dark theme, 120-220 ms transitions, reduced-motion support and narrow-screen wrapping. Update notice shows SHA-256 of the release asset and only appears for a newer version.
- Tests: new `tests/test_fresh_data.py` and engine tests for public feed freshness, stale entry block, partial exit, pyramid and re-entry. Version 0.2.64. Paper only.

## 0.2.63 - 2026-12-22

- **Backfill trust and resume safety (`tools/fetch_okx_history.py`)**: new verify mode checks a CSV against its manifest (SHA-256, bytes, header, rows, first/last timestamp, strictly increasing timestamps) and exits 1 on any mismatch; a checkpoint whose parts file is missing, shorter than the saved row count, or whose cursor is outside the window restarts from the newest candle instead of silently writing an incomplete CSV (rows already in the parts file are reused by timestamp, never downloaded twice); `15m` is now a valid `--bar`. `data/okx/BTC_15m.csv` added: 35,040 real candles for 2025, zero gaps, manifest-verified. All 11 committed datasets pass the verify check.
- **Unseen-year report (`tools/run_okx_research.py`, report schema v2, `docs/research/round-0.2.62.md`)**: chronological split unchanged (2020-2023 in-sample, 2024-2026-11 out-of-sample, sealed holdout untouched), now with fees per calendar year and an explicit `out_of_sample_years` block per run. BTC 4h stays the one consistent rule: 44 out-of-sample trades, PF 1.67, +3,708 USDT after fees, positive in 2024 (+1,565), 2025 (+556) and 2026 (+1,587); its 80% expectancy CI lower bound in 2025 is -1.03 R and the top five trades are 60% of out-of-sample PnL. 1d BTC lost in 2025 (-326, PF 0.50) and is only +71 across the three unseen years. Fees at 5 bps per side are the OKX perpetual taker tier; OKX spot taker is 10 bps, which would roughly double the fee bill and still leave BTC 4h positive (about +8,931 net).
- **Local 15m check on 2025 BTC**: same risk brakes, 5 bps fee and one tick slippage, `reference` 15m preset: 211 trades, PF 1.04, gross +1,879, fees 1,312 (70% of gross), net +567, max drawdown 2,887, PnL without the five best trades -870; a single 2025 4h trade set made the same +556 with 13 trades and 65 in fees, and the earlier 180-day 15m study in `docs/BACKTEST_REAL.md` was PF 0.42 (-854.5). This keeps 15m out of the paper default.
- **`config/okx-daily.json` is a real 1d paper preset now**: it was a stale 15m-era file (commission 25.2279 per unit, no `timeframe`, 1,000,000 USDT capital, 1% risk). Rebuilt from the shipped profile: `donchian` on `timeframe: "1d"` (40-bar channel, 1.5 ATR stop, 2R, one trade/day), 0.5% risk, 20% drawdown cap, 1000-bar max hold, 5 bps taker fee, commission 0, promotion gate off, paper only. Added `config/okx-daily-validation.json`. README explains how to start a new 1d paper profile; existing profiles and the running app are never overwritten. The default stays 4h `channel_trend`.
- **Cross-platform dataset hashes**: the 0.2.61/0.2.62 CSVs were committed with LF in git but their manifests were hashed over the CRLF Windows working copy, so `--verify` failed on Linux CI (BNB 93,791 bytes LF vs 95,254 bytes CRLF). `data/okx/*.csv` and `*.manifest.json` now check out with LF on every OS (`.gitattributes`, `write_csv` writes `
`), all 11 manifests were recomputed over the canonical LF bytes, and the report/backtests were regenerated with the new hashes. Data rows, dates and every PnL/PF number are unchanged.
- Tests: new `tests/test_round262.py` (6 checks: all real datasets match their manifests, verify mode passes real data and rejects a tampered copy, crash mid-page resumes without refetching completed pages, lost/truncated parts file restarts from the newest candle, default profile is not 15m and the daily preset is a valid 1d paper profile, research report keeps the chronological split, unseen years, per-year fees and the 15m check).
- Version 0.2.63. Paper only.

## 0.2.61 - 2026-12-21

- **Default paper strategy is now the 4h channel trend** for new installs: `profiles/okx/config.json` runs `channel_trend` on 4h (30-bar channel, SMA 200 filter, ADX(14) >= 25, 3 ATR stop, 6R target, `max_hold_bars` 1000, 0.5% risk, 6 trades/day, 20% drawdown cap), with the real OKX taker fee (`fee_taker_bps = 5`, explicit commission at 0) and the 15m promotion gate off (`promotion.required = false`) so the size is not cut to 25% by a 15m study. Primary instrument stays BTC; paper only (`live_enabled = false`, no adapter). Existing profiles and the running app are never overwritten: only fresh installs read this seed. `config/okx-validation.json` tracks the new strategy and execution while keeping its brakes off (`max_drawdown_pct` 100, `soft_brakes` false).
- **Resumable OKX public-candle backfill (`tools/fetch_okx_history.py`)**: pages `/api/v5/market/history-candles` backwards with the `after` cursor (100 candles per page, polite pause, retries with backoff), checkpoints state and an append-only parts file after every page so a run can stop and resume without re-downloading, validates rows (OKX error codes raise, junk candles are dropped, never zeroes) and writes the exact backtest CSV `ts,symbol,o,h,l,c,v` oldest first plus a SHA-256 manifest. Ten real datasets fetched and committed under `data/okx/`: BTC/ETH/SOL/BNB/XRP 4H and 1D, 2020-01-01 to 2026-12-20, 1,462 to 15,276 rows each, zero gaps.
- **Multi-year validation (`tools/run_okx_research.py`, `docs/research/round-0.2.61.md`)**: 10 engine runs, 5 bps per side + 1 tick slippage, split 2020-2023 in-sample / 2024-2026-11 out-of-sample, sealed holdout (2026-12-01+) untouched. BTC 4h: 94 trades, win 28%, PF 1.92, net +9,255 USDT, DD 1,372, positive in all seven calendar years, in-sample PF 2.21 (50 trades), out-of-sample PF 1.67 (44 trades, +3,708). SOL 4h PF 1.56 in and out of sample; ETH 1.04 and BNB 1.04 flat; XRP sizing is capped by the copied BTC contract so its absolute PnL is not comparable. 1D Donchian 40: BTC PF 1.26 (OOS 1.02), ETH 1.35 (OOS 1.09), SOL 0.76, BNB 1.46, XRP 1.04: kept as `config/okx-daily.json`, not the default. Limits stated in the doc: no funding cost, no live 4h forward book yet, low win rate with fat tails (top 5 trades = 60% of OOS PnL), non-BTC absolute nets scale with the copied contract. Research sources and free/paid tool comparison are in the same doc.
- **Essential home says Operating or Waiting and why**: new status pill (`data-engine-state`: operating, waiting, paused, stopped, error, offline), headline `ezur is operating` / `ezur is waiting` / `ezur is waiting for the market`, and a Why line for both operating (candle close, no signal) and waiting (plain risk-block reason, stale feed) plus `data-why` on the explanation.
- **RGB accent switch in Essential settings**: turns the existing RGB theme on or off (`data-rgb-toggle`), the registered `--ez-hue` cycles the accent, lines and brand for real (10 s linear) and freezes under `prefers-reduced-motion`; persisted in localStorage. Settings CSS uses the same switch as Full auto.
- Tests: new `tests/test_round261.py` (5 checks: payload junk/error parsing, backwards pagination and CSV format, resume after a network drop from the saved cursor, fresh default profile pins, validation config brakes); new `frontend/src/__tests__/home-status.test.tsx` (4 checks); `simple-settings-effective.test.tsx` gains the RGB toggle check; `tests/test_validation_config.py` and `test_selection_backtest.py` updated to the 4h default; renders regenerated.
- Version 0.2.61. Paper only.

## 0.2.60 - 2026-12-21

- **Essential mode, rebuilt around one glance**: the Start page is now a hero with one state line and the price, the **Full auto** switch (`GET` / `POST /api/auto-mode`, saves through the POST, keeps the previous state and shows the error inline if the call fails, disabled until the mode is known), three tiles (Today, Account balance with the since-start figure, Open position), the **account curve** (`forward_equity` of the paper book, drawn in 220 ms) and the last three closes with today's recap, the two report buttons and the Advanced link. Everything else (risk budget, session clock, Brain panel, auto preset strip, backtest, forward trades, strategy comparison, alerts, drawdown, position sizer, closure chart, daily results, pair performance, open-risk guard) lives under one folded `<details>` block, **More details**, so the first screen has few things and nothing was lost. Junk or missing `/api/brain` / `/api/auto-mode` data hides the curve or leaves the switch disabled; no figure is invented. The folded block mounts only when it opens, so the first screen no longer fires the requests of fourteen cards.
- **Essential sidebar has three views**: Start, Record and Settings. Auto Trading, Chart and Check setup stay in Advanced; the Full auto switch on Start replaces the Auto Trading tab for a beginner.
- **Essential look**: flat surfaces only (no gradient), 18-22 px radii, display type for the headline and the three numbers, an orb that reflects the state (accent / amber / muted), a switch with a 160 ms thumb, hover states at 140-160 ms, every transition and animation off under `prefers-reduced-motion`. Responsive at 1920, 1440, 390 and 360 px with no sideways scroll.
- **Settings polish**: rounded fields, value pill, 18 px slider thumb with a focus ring, readable focus states.
- **Auto preset fix (`server/brain.py`)**: `live_preset()` now requires `trades >= MIN_SAMPLE` (10) for the steady-edge step up to 1.5%. Three lucky closed trades (PF 25.84, 2 of 3 won) kept 1.0% instead of tripling the risk while the base rule said "sample too small: base preset stays". The close-hour trim and the volatility brake are unchanged.
- Tests: new `tests/test_round227.py` (4 checks: three hot trades keep 1.0%, small sample at the open hour, close hour trim kept, full sample still steps up to 1.5%); new `frontend/src/__tests__/home-essential.test.tsx` (Full auto switch on, off and error, curve drawn or hidden, details body mounted only when opened); `mode.test.tsx` expects the three Essential views; `tests/test_ui_browser.py` opens **More details** before reading the folded cards and checks Start / Record / Settings; renders `dashboard-*`, `dashboard-more-1440x900.png`, `settings-essential-1440x900.png` and `auto-trading-*` regenerated.
- Version 0.2.60. Paper only.

## 0.2.26 - 2026-12-21

- **Feed freshness chip (Auto Trading page)**: a small pill at the top of the page says how old the last candle the engine received is: `feed ok · last candle 42s ago` (up to 3 minutes), `feed delayed · last candle 4 min ago` (up to 15 minutes), `feed stale · last candle 21 min ago` or `feed unknown · waiting for the first candle`. A delayed feed shows amber and a stale feed shows red, the same verdict the engine already uses to block new entries. Fed by `feed_status()` in `server/brain.py` through `feed` in `GET /api/brain` (`ts`, `age_s`, `state`, `text`); the engine's own `quality` wins when it is sharper (`degraded` / `stale`). Junk never invents an age.
- Pure helpers `feedText()` and `feedTone()` in `frontend/src/brain.ts`; the pill animates in at 160 ms and is off under `prefers-reduced-motion`. Paper only; the page still has no "use this preset" button.
- Tests: new `tests/test_round222.py` (5 checks: thresholds, delayed/stale wording and engine verdict, unknown/junk, `/api/brain` payload, API wiring) and `frontend/src/__tests__/feed-status.test.tsx` (5 checks: helpers, chip shown with tone, stale red, hidden without block); renders `auto-trading-*` regenerated.
- Version 0.2.26. Paper only.

## 0.2.25 - 2026-12-21

- **Paper book equity (Auto Trading page)**: new card `paper book equity` draws the running net pnl of the last 20 closed paper trades as a small SVG line (oldest first, zero line, last point marked, net result and trade count in the chip and the line under it). Fed by `forward_equity()` in `server/brain.py` through `forward_equity` in `GET /api/brain` (`points`, `trades`, `change`, `best`, `worst`); hidden when fewer than two closed trades exist, junk rows are skipped, never turned into fake zeroes. Pure helpers `sparkGeometry()`, `signedValue()` and `equityChangeText()` in `frontend/src/brain.ts`. The line draws in 220 ms, the area and dot fade in 180-200 ms, all off under `prefers-reduced-motion`. Paper only; the page still has no "use this preset" button.
- Tests: new `tests/test_round221.py` (4 checks: running sum oldest first, last 20 with junk and clamp, `/api/brain` series, empty book) and `frontend/src/__tests__/equity-spark.test.tsx` (5 checks: `sparkGeometry`, flat series and junk, labels, card drawn, card hidden without data); renders `auto-trading-*` regenerated (1920, 1440, 390, Advanced 1440; `overflowX:false`).
- Version 0.2.25. Paper only.

## 0.2.24 - 2026-12-21

- **Last forward trades (Auto Trading page)**: new card `last forward trades` lists the last 5 closed paper trades, newest first, with the close time, side + symbol, R multiple net of costs (`+1.9R`, green / red), net pnl and the exit reason (`target`, `stop`, `trail`). Fed by `recent_forward_trades()` in `server/brain.py` through `forward_trades` in `GET /api/brain`; hidden when the book has no closed trades, and the exit column hides under 430 px so nothing is clipped at 390. Nothing is projected.
- **Why the bot is not trading now**: a status line at the top of Auto Trading shows the Brain's `decision.sentence` and its chips only when the bot is not trading (action off / wait / brake, panic, or a pending confirmation filter such as `confirm: ADX 18 below 25`), and stays silent while it scans a normal trade action. Pure helper `blockedReason(decision)` in `frontend/src/brain.ts`; the status line animates in at 180 ms and is off under `prefers-reduced-motion`. The page still has no "use this preset" button: Auto applies the preset itself.
- Tests: new `tests/test_round220.py` (4 checks: order, R / outcome, junk and empty input, `/api/brain` rows plus empty book) and `frontend/src/__tests__/forward-trades.test.tsx` (7 checks: `blockedReason`, `rText`, banner shown and hidden, table rows and hidden without trades); renders `auto-trading-*` regenerated (1920, 1440, 390, Advanced 1440; `overflowX:false`, 5 rows, banner visible).
- Version 0.2.24. Paper only.

## 0.2.23 - 2026-12-21

- **Today on the paper book (Auto Trading page)**: new card under the preset that reads the Brain's real `today` summary (`daily_summary` of closed paper trades): plain sentence (`2 trades today: 1 won, 1 lost, down 13.`), day chip, and cells for trades, won / lost, net pnl (green / red) and best / worst trade. Nothing is projected: with no closed trades today it says so; when the payload has no `today` block the card is hidden.
- Tests: `auto-preset.test.tsx` gains 2 checks (today card content and hidden without payload); renders `auto-trading-*` regenerated.
- Version 0.2.23.

## 0.2.22 - 2026-12-21

- **Auto Trading: progress to the next gate.** The page now shows how far the real closed book is from the two gates the Auto preset uses: a headline (`next evaluation after 7 more closed trades (3/10); base preset stays until then`, then `sample ready · forward bar needs N more closed trades (x/40)`, `forward bar cleared (44/40 closed, PF above 1.335)`, or `forward bar reached 40/40 but PF is not above 1.335; base preset stays`) and two bars under `forward vs base`: `preset sample` (closed trades vs 10) and `forward bar` (closed trades vs 40, green once it clears). Both use `role="progressbar"` with `aria-valuenow/max`. Pure helper `presetProgress(preset)` in `frontend/src/brain.ts`; numbers come from the Brain payload only, nothing is projected. Bar width animates 190 ms and is off under `prefers-reduced-motion`; at 480 px and below the label stacks above the bar.
- Tests: `frontend/src/__tests__/auto-preset.test.tsx` gains 4 checks (headline and bar values at 3/10 and 3/40, cleared state at 44/40, PF miss at 40/40, `presetProgress` pure cases).

## 0.2.21 - 2026-12-21

- **Auto Trading is its own page** (Simple and Advanced sidebar, right under Start) and the old AUTO PRESET block is gone from Settings, with its "use this preset" button. In Auto the engine recomputes the risk preset from the real closed book and applies it by itself; the page shows the live preset, what changed and why (effect line, reasons, the numbers it read, forward vs base) and records every move. Under 10 closed trades it keeps the base preset and keeps running. There is no apply button anywhere.
- **Why it was not trading, fixed at the root**: the OKX feed replays the startup backfill (`live=False`) as ticks. Every backfill tick was checked against the wall clock, so every start logged `outdated feed: last candle 375 min ago; entries blocked` (36 times in the owner's `terminal.db`) and rejected the signals seen while the history was being fed. Freshness now applies only to live ticks (`live=True`); the backfill still counts for the candles and the gap-based quality. A dead feed is still flagged by the watchdog as before.
- **Coherent state in the header**: the top bar called the engine "offline" next to an "online" socket whenever no snapshot arrived for 15 s. Live OKX ticks are 1m candles and the engine publishes when a candle arrives, so a normal gap is up to ~60 s. The silence chip now starts at 150 s (same limit as the market freshness), and no longer contradicts the connection badge.
- **Idle reason on Start** (Simple): when the engine runs and nothing blocks it, a line says why there is no trade yet: `feed down`, `market closed`, `waiting for candle close: the 4h candle closes in N min (HH:MM UTC)` or `no signal`.
- **ADX(14) >= 25 re-validated with a new pre-registration** (SHA-256 `90023d22...`, hashed before the run; five OKX 4h CSVs, 2024-12-18 to 2026-12-01, real 5 bps + 1 tick and double 10 bps + 2 ticks, 2,000-draw bootstrap, four half-year walk-forward folds): base 112 trades PF 1.819 / 1.771, net +2,957 / +2,783, +0.724R, p 0.0035 / 0.0050. ADX: 112 trades PF 1.990 / 1.937, net +3,257 / +3,083, +0.653R, p 0.0095 / 0.0130; folds F1 3.05 vs 3.07, F2 0.57 vs 0.62 (both lose in mid-2025), F3 1.30 vs 1.16, F4 2.29 vs 2.31. It passes the bar (beats base on PF real and double, above 1.335, p < 0.05, 3 of 4 folds at or above the base) so it stays in the shipped preset; the honest caveat is in `docs/BACKTEST_REAL.md`.
- Tests: new `test_startup_backfill_does_not_mark_the_live_feed_outdated`, `test_watchdog_still_flags_a_dead_feed_after_the_first_live_tick_fails`; `frontend/src/__tests__/auto-preset.test.tsx` rewritten for the Auto Trading page and the idle reason; top bar and sidebar tests updated.

## 0.2.20 - 2026-12-20

- **Strategy: ADX(14) >= 25 is now part of the shipped `okx-4h-trend` preset.** Pre-registered validation (SHA-256 `12966ba6...`, hashed before any run; five OKX public 4h CSVs BTC/ETH/SOL/BNB/XRP, 2024-12-18 to 2026-12-01, the repo's own engine, real costs 5 bps + 1 tick and double costs 10 bps + 2 ticks, yearly windows W1/W2, 2,000-draw bootstrap seed 11): base 112 trades, PF 1.819 real / 1.771 double, net +2,957 / +2,783, +0.724R, p 0.0035, W1 1.50 / W2 1.61. `ADX(14) >= 25` (`adx_period: 14, adx_min: 25.0`): 112 trades, PF 1.990 / 1.937, net +3,257 / +3,083, +0.653R, p 0.0095, W1 1.65 (67) / W2 1.72 (59) — beats the base on PF, net and both yearly windows and clears the 1.335 floor on real and double costs, so it is on in the preset. Volume >= 1.0x SMA(20) (`vol_period: 20, vol_mult: 1.0`): 110 trades, PF 1.896 / 1.849, net +3,114 / +2,940, p 0.0035, W1 1.59 / W2 1.61 — also beats the base, stays available as an option. Volume + ADX together: 119 trades, PF 1.973 / 1.920 (below ADX alone). Channel 55: PF 1.365 / 1.329, fails the double-cost bar. Trend filter 300: PF 1.378 / 1.334, fails. Breakeven and trailing stay off (`breakeven_at_r` 0, `trail_after_r` 0). Numbers in `docs/BACKTEST_REAL.md`.
- **Forward book counted everywhere.** New `closed_summary()` in `server/brain.py` unwraps `engine.stats()["closed"]` inside `forward_vs_base`, `live_preset`, `GET`/`POST /api/risk/auto` and the dashboard `risk_drawdown` panel. Those three callers handed the whole aggregate `{"closed": {...}, ...}` to the preset code, which read `trades = 0` and said "no closed trades on this book yet" even when the paper book had closed trades (`GET /api/brain` was already right). With the fix the preview, the applied preset and the risk panel use the real closed book; on a paper book with 3 closed trades the forward note reads `forward: 3 closed · PF ... · base preset stays (3/40 closed trades; the bar: 40 closed trades with PF above 1.335 on real and double costs)`.
- **Renders show the forward line**: the `tools/render_dashboard.mjs` fixture now carries `preset.forward` matching the fixture book (6 closed, PF 2.10, base stays) instead of the empty render-profile text.
- Tests: `tests/test_round219.py` (new: unwrap helper, aggregate into forward/preset, `/api/brain` with a seeded book, `/api/risk/auto` preview and apply, risk panel, shipped preset ADX), `tests/test_round218.py` updated for the ADX preset.

## 0.2.18 - 2026-12-20

- **Strategy options measured, base kept.** `channel_trend` gains five optional parameters, all off by default: `rr` 4.0 (take profit at 4R) against the 6.0 in `config/okx-4h-trend.json`; `excluded_weekdays` (e.g. `[0]` skips Monday entries); `stop_mode: "structural"` (stop at the opposite channel edge instead of `stop_atr`); `atr_pct_min` (skip low-volatility bars); `min_breakout_atr` (minimum close beyond the channel edge in ATR). Every skip shows its reason in the `Confirmation` phase (`Monday excluded`, `breakout 0.38 ATR below 0.5 ATR`, `ATR 0.73% below 1%`).
- **Pre-registered validation on real OKX 4h candles** (5 coins, 2024-12-18 to 2026-12-01, the repo's own engine, 5 bps taker and double costs, two yearly windows, 2,000-draw bootstrap, SHA-256 pre-registration `4b9b63c3...`): base pooled 112 trades, PF 1.819 real / 1.771 double, net +2,957 / +2,783, p 0.0035. Take profit 4R: 190 trades, PF 1.358 / 1.324 (fails the 1.335 double-cost bar), +2,121. No Monday: PF 1.592 / 1.564, +1,797. Structural stop: PF 0.705 / 0.687, -558. `atr_pct_min` 1.0: PF 1.574 / 1.538, +1,749. `min_breakout_atr` 0.25: PF 1.509 / 1.472, +1,818. **No variant beats the base, so every default stays as it was**; breakeven and trailing stay off (`breakeven_at_r` 0, `trail_after_r` 0). Numbers in `docs/BACKTEST_REAL.md`.
- **Brain: forward vs base.** `preset.forward` in `GET /api/brain` and a new line in the Brain panel (Simple and Advanced): the real closed book (`forward: 7 closed · PF 1.10 · 42.9% win · +0.12R · base preset stays ...`) against the pre-registered bar: 40 closed trades with PF above 1.335 on real and double costs. No projection: with no closed trades it says `no closed trades on this book yet · base preset stays`.
- Tests: `tests/test_round218.py`, new cases in `tests/test_channel_trend.py` and `frontend/src/__tests__/brain-panel.test.tsx`.

## 0.2.17 - 2026-12-20

- **Brain: what the Auto preset changed and why** (Simple and Advanced). New block in the Brain panel under the summary: `from base: risk 1% → 0.5% · 3 → 2 trades/day · daily cap 3% → 2% · brake after 2 losses · 60 min cooldown` when the preset moved, or `at base preset: no change` when it did not. Under it, one evidence row per input the rules read, with the real numbers: win rate, expectancy in R and profit factor over the closed trades; drawdown percent of capital, worst losing streak and R dispersion against their limits (20%, 3 losses, 1.5R); the session hour; and the rule line that fired. With no closed trades or fewer than 10, it says the sample is too small and the base preset stays.
- **`GET /api/brain` carries the evidence**: `preset.base` (base preset values), `preset.basis` (real numbers used: trades, win_rate_pct, expectancy_r, profit_factor, drawdown_pct, loss_streak, volatility, bucket) and `preset.explained` (label, tone, text), computed by `explain_preset` in `server/auto_preset.py` from the closed book.
- **Risk mode switch in the Brain header**: `manual | auto` buttons in both layouts (it was only on Start), saved through `POST /api/auto-mode`; the panel reloads after the switch.
- **Release notes per version**: `windows-release.yml` now writes `What changed in <version>:` into `RELEASE_NOTES.txt` from the `## <version>` section of `CHANGELOG.md` (the build fails if the section is missing) instead of a fixed text.
- Renders regenerated and reviewed: `docs/renders/dashboard-book-{simple-1920x1080,simple-1440x900,simple-390x844,advanced-1440x900}.png` and the live `dashboard-*.png` captures, no sideways scroll at 390.
- Tests: `tests/test_round215.py`, new cases in `frontend/src/__tests__/brain-panel.test.tsx` (evidence block, mode switch, base/no-base helpers).
- Fix: the regex line added to `windows-release.yml` had real CR/LF characters instead of `
` escapes, which made the workflow file invalid, and `What changed in $version:` parsed `$version:` as a drive-qualified variable in PowerShell (`${version}:` fixes it). Tags v0.2.15 and v0.2.16 kept their broken copies and their empty releases were removed, so the first release with assets is 0.2.17.

## 0.2.14 - 2026-12-20

- One engine only for the CLI too: a second `run.py` start asks the running engine (lock file, address record, `/api/health` probe) and hands over to its dashboard instead of starting a second engine on the same book. With `--open` it opens the live dashboard URL; without it prints `engine already running at <url> (pid N) - attaching, not starting a second one` and exits. The desktop window already did this; now both paths obey the same single-writer lock.
- Tests: `tests/test_round214.py` (attach with and without `--open`, normal start when nothing runs, lock path follows the active profile/Db path).

## 0.2.13 - 2026-12-20

- **Brain charts** (Simple and Advanced): the Brain panel draws three live charts from real engine data, `equity` (closed equity curve plus the newest live mark), `drawdown` (percent under the running peak) and `risk per trade` (the risk after every Auto change, ending at the risk in force now). A fresh book shows a plain empty state instead of a fake line. New pure builder `server/brain_series.brain_series`, served as `curves` by `GET /api/brain`.
- **Every Auto change now says its effect**: `effect` in `change_entry` (`each trade risks 0.5% instead of 1.0% · up to 2 trades a day instead of 3`) and the Brain panel shows it under the reason and the numbers.
- Feed reconnect and stale-candle block stay as in 0.2.12 (WS + REST backoff, pending entries cancelled on stale data, no trade on stale candles); one engine per profile through the instance lock.
- Tests: `tests/test_round213.py`, new cases in `frontend/src/__tests__/brain-panel.test.tsx`; renders `dashboard-book-*.png` at 1920/1440/390.

## 0.2.12 - 2026-12-20

- **Full auto**: the engine starts by itself and stays running. The intended run state is saved (`intended_status` + `auto_mode.should_auto_start`): a bot that was running, or paused by hand, comes back alone after a restart or an update; only an explicit stop keeps it off. A stale or dead candle feed reconnects alone (WS plus REST fallback, backoff, short timeouts) and unlocks as soon as fresh candles arrive.
- **Auto preset always on**: `Manual | Auto` selector on Start (`GET/POST /api/auto-mode`), saved in the server store and remembered at open. In Auto the bot stays in Auto and re-tunes risk per trade, daily loss limit, trades per day, brake after losses and cooldown from the live closed history (win rate, expectancy, drawdown, losing streak, volatility). No "use this preset" button.
- **Brain panel live** (Simple and Advanced): the risk mode chip, every Auto change with the numbers that caused it and when (`auto changes`), and the live decision feed; real data or a clear empty state.
- **Backtest card on the dashboard** (Simple and Advanced): out-of-sample equity curve, net result, max drawdown, win rate, profit factor, Sharpe, bootstrap p-value, year-by-year table against buy and hold, the live preset from `config/history-memory.json` and its pre-registration hash.
- **History lab extended**: 5 pairs (BTC, ETH, SOL, BNB, XRP), 1h, 2021-2025 (43,810 candles each), same walk-forward; new bootstrap significance test and SHA-256 pre-registration of the decisions. Real pooled out-of-sample: 2,438 trades, win rate 30.2%, PF 1.09, +174.85% after 5 bps fee + 2 bps slippage, max drawdown 33.7%, Sharpe 1.60, bootstrap p = 0.0195. Numbers in `docs/HISTORY_LAB.md`.
- **The winning preset is wired into the live engine**: in Auto it applies the history-memory params once (`apply_history_memory`) and logs the change to the Brain feed.
- README simple English with one Download button to the latest release.

# Changelog

## 0.2.14 - 2026-12-20

- One engine only for the CLI too: a second `run.py` (or `python -m ezur`) start now asks the running engine (lock + address file + `/api/health` probe) and hands over to its dashboard instead of starting a second engine on the same book. With `--open` it opens the live dashboard URL; without it prints `engine already running at <url> (pid N) - attaching, not starting a second one` and exits. The desktop window already did this; now both paths obey the same single-writer lock.
- Tests: `tests/test_round214.py` (attach with and without `--open`, normal start when nothing runs, lock path follows the active profile/Db path).

## 0.2.11 - 2026-12-19

- History lab: new offline walk-forward engine on years of old Binance candles (`server/history_lab.py`, `python -m server.history_lab`). Downloads monthly klines from data.binance.vision, searches a bounded grid on old years, tests the winner out-of-sample on later years, and saves `config/history-memory.json`. Real run 2019-2025 BTC/ETH 1h: 1,035 out-of-sample trades, PF 1.11, net +88.89% after 5 bps fee + 2 bps slippage, max DD 28.4%, Sharpe 1.01. Numbers in `docs/HISTORY_LAB.md`.
- New read-only API `GET /api/history-lab` (memory, rounds, curve, preset). Preset is only enabled when pooled out-of-sample is positive after fees.
- Docs: simple English README with Install/Download buttons; `docs/HISTORY_LAB.md`.

## 0.2.10 - 2026-12-19

- **Second confirmation filter in `channel_trend`** (all optional, off by default): RSI (`rsi_period`, `rsi_min`, `rsi_max`), ADX trend strength (`adx_period`, `adx_min`) and volume against its moving average (`vol_period`, `vol_mult`). The breakout is skipped when the filter fails and the strategy publishes a `Confirmation` phase (`passed` or the reason, e.g. `ADX 18 below 25`). New indicators `rsi()` and `adx()` in `server/strategy/indicators.py`; tests in `tests/test_channel_trend.py` and `tests/test_indicators.py`.
- **Brain shows the confirmation verdict**: `confirmation_phase()` in `server/brain.py` reads that phase; the sentence says `waiting for confirmation (...)` and the chips show `confirm: ...` or `confirm: passed`. Test in `tests/test_brain.py`.
- **Record: result by month and average hold time**: `buildRecordCurve` adds `monthly` buckets and `avgHoldMinutes` from `opened_ts`/`closed_ts`; the card shows `avg hold` and `by month` chips (last six months). Tests in `record-curve.test.ts` and `record-performance.test.tsx`.
- **New optional preset** `config/okx-4h-trend-vol.json` (same as `okx-4h-trend.json` plus volume at least 1.0x its 20-bar average). Real 4h backtest on OKX data, 5 coins, 2 years, 5 bps per side: mixed result (BTC PF 1.72 to 1.80, ETH 2.30 to 2.40, SOL 2.51 to 2.19, BNB 1.34 to 1.36, XRP flat 1.12); not the default. Details in `docs/BACKTEST_REAL.md`.
- **English**: the Strategy block says `Starting` instead of `Iniciando` (`server/snapshot.py`, `tests/test_snapshot_contract.py`).
- Record render fixture now sets `opened_ts` 6 h before `closed_ts` so the hold time renders from real timestamps.

## 0.2.09 - 2026-12-19

- **Record is no longer an empty table**: the Record page (Simple) and History (Advanced) now open with a chart card built from the closed paper trades: equity curve after fees from zero, daily P/L bars for the last 14 days, net result, win rate with W / L / flat counts, best and worst trade, and max drawdown in money and percent. With no closed trades it says so in plain words instead of a blank panel (`frontend/src/recordCurve.ts`, `frontend/src/components/RecordPerformance.tsx`).
- **Brain panel on Record**: the live Brain panel (`what the bot is doing and why`, panic button, today's summary) is now rendered on the Record page in both Simple and Advanced, not only on Start.
- **Auto settings**: the suggested risk preset is applied by itself when the app opens (`auto-apply on open`, on by default, remembered in `localStorage`); the Start strip and Settings still show the values and keep the manual button and toggle.
- **Update check runs by itself**: the version chip re-checks on open, every 10 minutes, and when the window regains focus or the tab becomes visible (throttled to one check per minute); the update button only appears when the released tag is newer.
- **English only**: remaining Spanish comments in `scripts/watchdog.py` are now English.

## 0.2.08 - 2026-12-19

- **The packaged `ezur.exe` now starts again**: the 0.2.03-0.2.07 release exe from the Windows build died at launch with `No module named 'pydantic_core._pydantic_core'`, because PyInstaller's automatic hook missed pydantic v2's native core on the CI toolchain. That is why an update swapped in the new exe and the app never came back. `installer/ezur.spec` now collects `pydantic_core` and `pydantic` explicitly (`collect_all`).
- **The release workflow fails loudly on a dead build**: the self-test step now also checks the JSON report says `health_status: 200` and `version` matches the tag, instead of trusting a one-file bootloader exit code.
- **English only**: the watchdog and dead-man log lines (`watchdog started`, `server recovered`, `server relaunched`, `dead-man active`, `dead-man: ping recovered`, `replay restarted`, `replay finished`) and their tests are in English.
- **Verified live on the PC**: the released 0.2.07 `ezur.exe` reproduces the crash; the rebuilt exe runs `--self-test` with `health_status: 200` on a fresh `%LOCALAPPDATA%`; a real 0.2.03 installed exe was swapped to the rebuilt build through `POST /api/update/install` against the GitHub release.

## 0.2.07 - 2026-12-19

- **The in-app update now applies when the browser engine holds the lock**: the exe on Ezur's PC showed an update that never installed because the UI came from the source engine in Brave, which only restarted its own Python code. In a source run `install()` now swaps the installed `%LOCALAPPDATA%\Programs\ezur\ezur.exe`, keeps a copy as `ezur.exe.staged`, starts the verified exe with `--updated --port <n>` and the API lets this process exit so the new exe waits for the account lock and becomes the one engine on the same URL. A packaged exe also passes `--port <n>` to its successor.
- **Brain read an envelope, so it always said the bot was off**: `engine.snapshot()` returns `{"type": "snapshot", "v": 1, "ts": ..., "data": {...}}` (the WebSocket frame the dashboard unwraps). `/api/brain` and `/api/panic` passed that envelope straight to `decide()`/`panic_state()`, where `status` was missing (`engine stopped`) and `risk`/`data` were empty, so the Brain panel said "The bot is off / engine stopped" while the header showed `running`, and the stale-feed panic never fired. `_snapshot_payload()` now unwraps `data`; the live engine answers `Scanning paper: ...` with `panic.status = running` (test `test_brain_reads_the_snapshot_inside_the_websocket_envelope`).
- **No "running" or "Live" on frozen data**: the top bar shows `offline` (and the stale chip) when the link is closed or the open socket has been silent for 15 s, even if the last snapshot said `running`; the Simple dashboard says "ezur is offline" and the Chart live chip turns `offline` when the link is closed. Before, a closed link kept showing `running / PAPER / EQUITY` and `Live` from the cached snapshot.
- **Keeps 0.2.06**: amber "Reconnecting with ezur" while the snapshot stream retries instead of a false red "No connection to ezur" banner.
- **Tests**: `tests/test_update_e2e.py` new cases for the source run swapping the installed exe on the same port and the frozen exe passing `--port`; `tests/test_update_install.py` updated to the new launch signature; `tests/test_brain_api.py` envelope regression; `frontend/src/__tests__/topbar-feed.test.tsx` new cases for a closed link and a silent socket.

## 0.2.06 - 2026-12-19

- **The in-app update now applies when the browser engine holds the lock**: the exe on Ezur's PC showed `v0.2.02 -> v0.2.05` and never changed because the UI came from the source engine in Brave, which only restarted its own Python code. In a source run `install()` now swaps the installed `%LOCALAPPDATA%\Programs\ezur\ezur.exe`, keeps a copy as `ezur.exe.staged`, starts the verified exe with `--updated --port <n>` and the API lets this process exit so the new exe waits for the account lock and becomes the one engine on the same URL. A packaged exe also passes `--port <n>` to its successor.
- **Brain read an envelope, so it always said the bot was off**: `engine.snapshot()` returns `{"type": "snapshot", "v": 1, "ts": ..., "data": {...}}` (the WebSocket frame the dashboard unwraps). `/api/brain` and `/api/panic` passed that envelope straight to `decide()`/`panic_state()`, where `status` was missing (`engine stopped`) and `risk`/`data` were empty, so the Brain panel said "The bot is off / engine stopped" while the header showed `running`, and stale-feed panic never fired. `_snapshot_payload()` now unwraps `data`; live engine 0.2.06 answers `Scanning paper: ...` with `panic.status = running` (test `test_brain_reads_the_snapshot_inside_the_websocket_envelope`).
- **No "running" or "Live" on frozen data**: the top bar shows `offline` (and the stale chip) when the link is closed or the open socket has been silent for 15 s, even if the last snapshot said `running`; the Simple dashboard says "ezur is offline" and the Chart live chip turns `offline` when the link is closed. Before, a closed link kept showing `running / PAPER / EQUITY` and `Live` from the cached snapshot.
- **Tests**: `tests/test_update_e2e.py` new cases for the source run swapping the installed exe on the same port and the frozen exe passing `--port`; `tests/test_update_install.py` updated to the new launch signature; `frontend/src/__tests__/topbar-feed.test.tsx` new cases for a closed link and a silent socket.

## 0.2.05 - 2026-12-19

- **One book for the exe and the browser (shared account folder)**: the packaged exe read `%LOCALAPPDATA%\ezur\data\terminal.db` while `start_paper.vbs`, `run.py` and the watchdog read `<repo>\profiles\okx\terminal.db`; Ezur saw different equity, day P&L and trade count in each (exe: 6 trades, 0W/6L, -139.95; browser: 3 trades, 2W/1L, +346.68). Both now resolve `%LOCALAPPDATA%\ezur\profiles\okx` (`server.paths.shared_profile_dir`, `EZUR_HOME` overrides it). On first start the shared folder adopts an existing book once: a consistent SQLite snapshot (WAL rows included) from `profiles/okx`, else from the old exe `data` folder; sources stay as a backup and the shared book is never overwritten afterwards. `start_paper.py` and `scripts/watchdog.py` point at the shared folder; `start_paper.bat` messages are English.
- **Real handoff on the same data**: the browser engine now writes its address beside the shared lock (`EZUR_RUNTIME_PORT`), and the exe reads the shared profile by itself. If an engine owns the book, the exe does not start a second one: it opens its window on that live dashboard (falls back to the browser), the same way for `start_paper.vbs` and the watchdog. Simple dashboard footer shows `book: ezur/profiles/okx/terminal.db` (`GET /api/health` → `storage.db`), so a mismatch is visible.
- **Fixed the 0.2.04 update path**: `desktop.py --updated` called `InstanceLock.try_acquire()`, which did not exist, and the probe it tried to use would have kept the lock open in-process. The wait now uses `lock_held()` (acquire and release), so an in-app update gets the lock instead of crashing or handing over to a dying build.
- **Window smoke workflow**: it edited `ezur/data/config.json` (no longer the active config) and killed only the PyInstaller wrapper, leaving the child engine on port 18766 holding the account lock, so the windowed launch handed over and exited 0 without a window. It now edits `ezur/profiles/okx/config.json`, kills the child process first and waits until the probe port stops answering before the window run.
- **Tests**: `tests/test_shared_profile.py` (WAL snapshot adoption, no overwrite, fallback to the old exe folder, `start_paper.profile_dir`, and a real two-process handoff with no profile env that confirms `/api/health` reports the shared database).

## 0.2.04 - 2026-12-18

- **Window smoke: wait for a dying lock holder, and never auto-start on the runner.** `desktop.py` checks `lock_held()` and `wait_for_instance_to_exit()` (10 s) before handing over, because a probe the job just stopped can still hold `terminal.lock` for a moment while Windows tears the process down; the engine no longer exits with `already_running` before its window shows. `windows-smoke.yml` sets `EZUR_AUTOSTART=0` for the probe and the captured engine. Tests in `tests/test_desktop_port.py`.

## 0.2.03 - 2026-12-18

- **English installer and UI document language**: `installer/ezur.iss` now lists only `Name: "english"; MessagesFile: "compiler:Default.isl"` (the Spanish language file that made the wizard show "Instalar - ezur" is gone) and the Start Menu uninstall shortcut reads `Uninstall ezur`; `frontend/index.html` declares `lang="en"`. Test `tests/test_english_copy.py::test_installer_ships_english_only`.

## 0.2.02 - 2026-12-18

- **`--self-test` never steals the account lock**: the diagnostic probe (`--self-test`) now takes its own `terminal-smoke.lock`, separate from the account's `terminal.lock`. It still reports `already_running` when a real engine owns the account, and `--no-window` stays a real engine run that keeps the account lock (so the two-process handoff still works). This fixes the Windows smoke job failing with `already_running` right after its own `--no-window` probe on the same account. Tests `tests/test_desktop_port.py::test_self_test_and_nowindow_use_their_own_smoke_lock` and `tests/test_runtime_handoff.py::test_self_test_reports_the_live_account_engine_instead_of_a_second_one`.

## 0.2.01 - 2026-12-18

- **Windows installer (Inno Setup 6)**: `ezur-setup-0.2.01.exe` installs per user in `%LOCALAPPDATA%\Programs\ezur`, appears in Start Menu, Windows search and Apps & Features (DisplayName, Publisher, DisplayVersion, UninstallString, InstallLocation, DisplayIcon), adds Desktop and Start Menu shortcuts, and uninstalls from Apps & Features. Uninstalling removes the program, not the history in `%LOCALAPPDATA%\ezur`. The release workflow builds it, silently installs it, checks the Apps & Features entry, the shortcut, `--self-test` from the installed exe, the clean uninstall and that the paper database survives; then publishes `ezur-setup-0.2.01.exe` next to `ezur.exe` and in `SHA256SUMS.txt`.
- **One engine per account, shared by the exe and the browser**: the desktop launcher checks the account lock before starting anything. If an engine already owns the book (the installed exe, `start_paper.vbs`, or `run.py` opened in Brave), it does not launch a second engine: it opens the live dashboard of the first one in the browser and exits. The running server writes its URL beside the lock (`terminal.lock.instance.json`) and clears it on exit; the reader asks `/api/health` before trusting it. Tests `tests/test_runtime_handoff.py`, including a real two-process handoff.
- **Packaged in-app update fixed**: `POST /api/update/install` swapped `/app/ezur.exe` (a Linux container path) instead of the installed exe, so the install button always failed in the packaged app. It now targets `sys.executable`, the download retries and resumes with `Range` from the partial file, rejects short bodies, verifies sha256, and after a frozen update the old process exits so the new exe can take the lock (`--updated` waits for the lock). Tests `tests/test_update_download.py`, `tests/test_update_install.py`.
- **Tests**: `frontend/src/__tests__/daily-results.test.tsx` freezes the system clock to the fixture day (2026-12-12); the component read the real date, so the 7-day window no longer contained the trades and the test failed in CI after 2026-12-19.
- **Brain panel in Advanced too**: the live decision panel is now on the Advanced Start page as well as Simple (`data-brain` sentence, today, preset, panic); test in `frontend/src/__tests__/equity-realized.test.tsx`.

## 0.1.99 - 2026-12-18

- **Preset `config/okx-4h-trend.json`**: `channel_trend` with a 30-bar channel, SMA 200 filter, 3 ATR stop, 6R target, no time stop (`max_hold_bars = 1000`), `max_drawdown_pct = 20` and the OKX taker fee (5 bps, explicit commission at 0). On two years of real OKX 4h candles before the holdout it is net positive on five coins: BTC PF 1.72 (+1,861, DD 1,037), ETH PF 2.30 (+945, DD 173), SOL PF 2.51 (+71, DD 20), BNB PF 1.34 (+81, DD 89), XRP PF 1.12. Walk-forward is not positive in every split (BTC last split PF 0.63, BNB first 0.79, XRP 0.23/1.00/0.57): the edge is real on the full window but thin on some periods. Not made the default; `docs/BACKTEST_REAL.md` has the tables and sources.
- **`long_only` switch in `channel_trend`**: true drops short breakouts (test in `tests/test_channel_trend.py`).
- **Simple dashboard recap**: adds the largest drawdown of the day's cumulative net result (`maxDrawdown`, shown as `Max drawdown:` next to net, PF and worst streak); tests in `recap-unmeasured.test.ts`.

## 0.1.98 - 2026-12-18

- **`channel_trend` strategy**: channel breakout (100 bars) with a trend filter (SMA 200), 3 ATR stop and 3R target. Registered as a plugin; `tests/test_channel_trend.py` covers warmup, long, short, the filter blocking a counter-trend breakout, filter off, unknown params and the bar under test staying out of the channel.
- **Preset `config/okx-4h-channel-trend.json`**: ETH-USDT on 4h with `channel_trend`, 5 bps taker fee and 24-bar max hold. Not the default profile.
- **Real-data backtest** in `docs/BACKTEST_REAL.md`: two years of OKX 4h candles and 180 days of 15m/1h for BTC and ETH. 15m and 1h rules (reference, donchian, trend) lose after fees; ETH 4h `channel_trend` reaches PF 1.33 (+238 over 100 trades) but 2 of 3 periods are flat and BTC loses — no rule wins consistently, so nothing became the default.
- **Simple dashboard recap**: net result, profit factor and worst losing streak of the day next to wins/losses/worst; tests in `recap-unmeasured.test.ts`.

## 0.1.97 - 2026-12-18

- **Daily loss guard in R** (`RiskConfig.max_daily_loss_r`, 0 = off, up to 100): the engine tracks the sum of today's closed R multiples (`DayStats.r_sum`, rebuilt from the book on restart) and `RiskManager.evaluate` rejects new entries with code `daily_loss_r` (gate `daily loss R`) once the sum is at or below the limit. It works next to the percent limit, so a wide stop cannot hide the day's loss in a small percentage. On the 20-day synthetic simulation of the demo profile, a 2 R guard cut the loss from -531 to -465 and the drawdown from 532 to 466.
- **Auto preset arms it**: `choose_auto_preset` sets `max_daily_loss_r = 2.0` when the win rate is below 40% or the losing streak is three or more, leaves it at 0 otherwise, and `preset_patch` applies it.
- **Snapshot**: the risk limits carry `max_daily_loss_r`.
- **CI fix (browser job)**: the browser walk now turns the live demo engine off for its own profile copy and seeds a deterministic closed history, so the engine no longer races the seeded trade ids. The simple dashboard reads a fresh journal before building the session report, and the history insights and Monte Carlo cards retry a failed request instead of staying empty or on the error line.
- Tests: `tests/test_risk.py` (guard off, below, at the limit, green day), `tests/test_auto_preset.py` (2 R on weak win rate and streak, 0 on the normal band, patch key), and the browser walk runs green.

## 0.1.96 - 2026-12-18

- **Exit on opposite signal** (`RiskConfig.exit_on_opposite`, default off): while a paper position is open, a fresh strategy signal for the other side closes it at market with exit reason `opposite`; the same signal then goes through the normal risk gate, so the trade can open on the other side on the same bar if every limit allows it. `TradingEngine._maybe_exit_on_opposite` runs right after the strategy evaluate and respects `valid_until`.
- **Visible in the dashboard**: the snapshot risk limits carry `exit_on_opposite` (`1` when on, `0` when off), the simple dashboard open-position card shows `Opposite signal exit on: a signal against this trade closes it.`, and the exit reason reads `closed on the opposite signal` in the exit panel.
- Tests: `tests/test_engine.py` adds the close case (`exit_reason == "opposite"`, positive PnL, limit flag `1.0`) and the off case (position stays open, flag `0.0`); `frontend/src/__tests__/simple-dashboard-opposite-exit.test.tsx` pins the line on and off.

## 0.1.95 - 2026-12-18

- **R trailing stop** (`RiskConfig.trail_after_r`, 0 = off, up to 10; `RiskConfig.trail_gap_r`, default 0.5 R, 0 = the trigger itself): once the open profit of a paper position reaches `trail_after_r` R (multiples of the initial risk), the stop trails the best price of the bar by `trail_gap_r` R. It only moves in the favourable direction and never past the last close.
- **Visible in the dashboard**: the snapshot position carries `trailing` (true when the trailing stop is armed and the stop sits past the entry) and the simple dashboard shows `Trailing stop armed: the stop follows the best price by R.`
- Tests: `tests/test_engine.py` adds the trigger, the below-trigger and the off case; `frontend/src/__tests__/simple-dashboard-trailing.test.tsx` pins the chip on and off.

## 0.1.94 - 2026-12-18

- **Break-even stop** (`RiskConfig.breakeven_at_r`, 0 = off, up to 10): once the open profit of a paper position reaches that many R (multiples of the initial risk, measured against the initial stop), `TradingEngine._maybe_arm_breakeven` moves the stop to the entry plus one tick in the favourable direction, never past the last close. A pullback then closes at break-even (exit reason `stop`, only fees lost) instead of at the original stop. The stop only moves one way and the trailing stop keeps working on top.
- **Visible in the dashboard**: the snapshot position carries `breakeven` (true when the stop is at or past the entry) and the simple dashboard open-position card shows a `Break-even armed: the stop sits at the entry, this trade can no longer close at a loss.` line.
- Tests: `tests/test_engine.py` adds the trigger, the no-trigger below one R, the break-even close and the off case; `frontend/src/__tests__/simple-dashboard-breakeven.test.tsx` pins the chip on and off. Renders `docs/renders/dashboard-{1920x1080,1440x900,390x844}.png` refreshed.

## 0.1.93 - 2026-12-18

- **Engine operates again**: the OKX profile's reference strategy used `stop_atr: 10.0` with `rr: 1.0` on 15m bars, so the stop sat about 7% away and the position opened on 15 December was still open three days later; with one position at a time every new signal was rejected as `position_open` (8 rejections, 1 closed trade). The profile now uses the reference defaults (`stop_atr: 1.5`, `rr: 1.5`), `max_trades_per_day: 3` and a new **time stop** (`max_hold_bars: 16`, 4 h on 15m): `RiskConfig.max_hold_bars` (0 = off) closes a position at market with reason `time_stop` once the hold is reached, so a wide stop can no longer block the engine for days.
- **Auto preset no longer reacts to a tiny sample**: `choose_auto_preset` keeps the base preset (1% risk, 3 trades/day) until `MIN_SAMPLE = 10` closed trades; one loss is a 0% win rate, not a bad system. After that the live auto preset follows the real closed history as before.
- `tests/test_engine.py` adds the time stop on and off cases; `tests/test_auto_preset.py` adds the tiny-sample case; `ExitPanel.tsx` and `SimpleDashboard.tsx` label `time_stop`. Renders `docs/renders/dashboard-{1920x1080,1440x900,390x844}.png` refreshed (Simple home, brain panel, Essential/Advanced toggle).

## 0.1.92 - 2026-12-17

- **Exit reasons card** (Statistics, Performance tab): `GET /api/stats/exits` groups the closed paper history by the stored exit reason (`stop`, `target`, `manual`, `session_close`, `cancel`, anything else, and `unlabelled` for an empty one). Each bucket carries `trades`, `wins`, `losses`, `win_rate`, `gross_profit`, `gross_loss`, `net_pnl`, `profit_factor`, `avg_pnl`, `avg_r` and `unmeasured`; the payload also names the `best` and `worst` reason by net and repeats the same shape for the whole history in `all`. Closes with no finite `pnl_net` are counted, never guessed. `ready` needs 10 measured closes.
- `tests/test_exit_report.py` pins the empty, hand-computed, unlabelled/unmeasured, junk-row, order, ready cases and the route; `frontend/src/__tests__/exit-panel.test.tsx` pins the words, the rows, the best/worst tags, the badge and the small-sample note.
- No engine, send, risk or storage change: a read-only derived view over the rows the store already returns.

## 0.1.91 - 2026-12-17

- **Profit capture card** (Statistics, Performance tab): `GET /api/stats/capture` returns `top` for the 1, 3 and 5 best winning closes (`sum`, `count`, `share_pct` of the gross profit and `without_pnl`, the net result once those closes are removed), the ranked winners in `rows` (rank, pnl, date, exit reason, share and cumulative share, trimmed by `limit`) over the closed paper history, plus `gross_profit`, `gross_loss`, `net_pnl`, `measured`, `unmeasured` and `ready` (true from ten measured closes). `server/capture.py` is pure over the rows; the card prints a dash for a missing share, a small-sample note, and a 180 ms rise with reduced-motion support.
- `tests/test_capture.py` pins the empty, hand-computed, limit, junk-row, no-winner, order and ready cases and the route; `frontend/src/__tests__/capture-panel.test.tsx` pins the cells, the badge, the ranked rows and the small-sample note.


## 0.1.90 - 2026-12-17

- **Risk-adjusted ratios card** (Statistics, Performance tab): `GET /api/stats/ratios` returns `sharpe`, `sortino`, `calmar`, `profit_factor`, `max_drawdown_pct` and `expectancy` over the closed paper history read oldest first, plus `mean_return_pct`, `std_return_pct`, `downside_pct` and `ready` (true from ten measured closes). `server/ratios.py` is pure over the rows; the card prints a dash for a missing ratio and a `small sample` note below the floor.
- `tests/test_ratios.py` pins the empty, hand-computed, ready-flag, junk-row and zero-capital cases and the route; `frontend/src/__tests__/ratio-panel.test.tsx` pins the cells, the badge and the small-sample note.
- Tests: `tests/test_cli_url.py` and `tests/test_security_regressions.py` now patch `server.main.serve` (the restart supervisor loop) and set `EZUR_RESTART_SUPERVISOR=0` where `uvicorn.run` is asserted, so backend shards 4 and 6 finish; the default start is tested to hand the host and port to the supervisor. CI runs eight backend shards with `pytest-xdist` (`-n auto --dist loadfile`).

## 0.1.89 - 2026-12-17

- Fix "install and restart": the update endpoint works for the packaged exe and for a source run, `server/update.py` reads the checksum from the release's `SHA256SUMS.txt` when the GitHub asset has no `digest`, the new process is launched hidden and the page waits for the new version and reloads. `tests/test_update_e2e.py` covers detect -> digest -> download -> verify -> install -> restart.
- Always on: `server/autostart.py` registers the Windows logon entry (`/api/autostart`), a `RestartSupervisor` restarts the server in place on the same port after an update and brings it back with a backoff after a crash (`run.py`, `desktop.py`).
- Brain panel: visible card on the home page with the bot decision in one sentence, panic mode button (`/api/panic`), today's summary in words and the live auto preset (winrate, streak, drawdown, volatility, hour of day) that the engine follows on every publish; `/api/brain`.
- Tests: `tests/test_brain.py`, `tests/test_brain_api.py`, `tests/test_auto_risk_live.py`; frontend `src/__tests__/brain-panel.test.tsx`; renders `docs/renders/dashboard-{1920x1080,1440x900,390x844}.png`.
- Cleanup: `frontend/package-lock.json` and `installer/ezur.iss` follow 0.1.89 (release version test), the README stops naming 0.1.88 so the README truth check passes, and the brain panel uses solid accent bars instead of gradients so the RGB theme contract test stays green.

## 0.1.88 - 2026-12-17

- Grid lab: the walk-forward lab report now carries `grid` (axis keys, value counts and trial count) and `deflated` (the leader's mean after a multiple-testing deflation penalty), so a parameter set that only wins by luck is named as such.
- Frontend: Walk-forward panel shows the deflated line, unknown grid keys are called out instead of silently ignored, and the grid defaults are suggested from the report axes.
- Tests: new `tests/test_grid_lab.py` and extended `tests/test_walkforward_api.py`.

## 0.1.87 - 2026-12-16

- **Walk-forward lab** — `GET /api/stats/walk-forward` exposes the deterministic walk-forward table over consecutive synthetic development windows with `windows` 2..6, `days` 1..20, `bars` 30..390, `strategy` and an optional `grid` (`fast=5,9;slow=21`); it returns `schema: ezur-bot.walk-forward.v1`, `request` metadata, the window dates, every parameter set with its per-window runs, the server ranking and the sealed-holdout note, records no experiments and answers `422` for a malformed grid, unknown strategy, more than 12 combinations or out-of-range values. The Statistics · Performance tab adds a **walk-forward lab** card with `windows` / `days` selectors, a `grid` field, `run`, five summary cells (window span, best consistency, mean expectancy, worst window, closed trades), a ranked table with a consistency meter, a window-by-window breakdown for the leading set, English verdict labels and `export json` (`ezur-bot-walk-forward-YYYY-MM-DD.json`); the table hides the redundant worst column at 390 px and the note says the dashboard does not choose a winner. The shared note now reads `is not evidence`.

## 0.1.86 - 2026-12-16

- **Daily net result ranges and CSV** — the `Daily net result` card on Start now switches between `7d`, `14d` and `30d` (saved in `ezur-bot-daily-range`), shows a flat summary line (`net +X · N measured days · best +Y (date) · worst -Z (date)`) and exports one row per local day as `date,pnl_net,trades` through `export csv`; a day with no measured close keeps an empty `pnl_net` cell instead of a zero.
- **Strategy comparison sort** — the `strategy comparison` card adds a `sort` select (`server order`, `expectancy`, `win rate`, `max drawdown`, `pnl`, `trades`, `name`). Numeric sorts run high to low, missing metrics always sit last and ties keep server order; the footer names the active sort. Exports keep the server order and columns unchanged.
- **Risk JSON export** — the `risk & drawdown` card adds `export json`, downloading the canonical `ezur-bot.risk-drawdown.v1` payload for the selected `24h/7d/all` window from `GET /api/dashboard/risk/export?format=json&window=...`; a failed request shows an inline `export failed` line instead of a dead button.
- Frontend tests for the daily ranges, summary and CSV, the strategy sort helper and select, and the risk JSON download; the Playwright walk covers the sort select, the JSON download and 1440/360 px layout. Research notes in `docs/ROUND69.md`.

## 0.1.85 - 2026-12-16

- Add **recovery and worst drawdown periods** to `GET /api/dashboard/risk`: `recovery_pct` (the gain needed from the latest equity to regain the peak), `underwater` and `worst_periods` (up to three peak-to-trough episodes with depth, peak/trough equity and dates, duration, whether recovered and recovery time). Episodes are recomputed inside the selected `24h / 7d / all` window; a curve that only rises has none, and a curve with fewer timestamps keeps the episode with null times instead of inventing dates. The risk & drawdown card shows `needs +X% to recover peak` (or `at the peak`) and a flat `worst periods` list with depth, equity path, dates and open/recovered badge.
- Add **threshold what-if preview** to the system alerts form: while typing `alert %` and `critical %`, a line reads `at X.XX% drawdown: below alert / alert / critical (not saved)` against the current closed max drawdown, or names the invalid pair before saving. It never writes; saving still uses the existing validated route.
- Tests: backend recovery/worst-period math (recovered episode, open episode, rising curve), vitest for the new cells and `thresholdPreview`, browser walk for both cards at 1440 and 360 px; research notes in `docs/ROUND68.md`.

## 0.1.84 - 2026-12-16

- Add **integer-lot replay** to the Monte Carlo: every trade is floored to whole lots and its PnL scaled by the same fraction, a trade under one lot is skipped and pays nothing, and the answer carries the rounded expectation next to the unrounded one.
- Add a **stationary block bootstrap** to the Monte Carlo: `block` (mean length in trades, 1..100) above one replays runs of consecutive closes in chronological order so streaks stay together; `block=1` keeps the i.i.d. draw unchanged and `method` becomes `stationary-block-bootstrap` above one.
- `GET /api/stats/monte-carlo` takes `lot_size` (1..1000000, default the primary instrument's lot) and `block` (1..100, default 1) and returns `block`, `method` and a `lot_rounding` block: `lot_size`, `active`, `rounded_trades`, `skipped_trades`, `unscalable_trades`, `skipped_draw_pct`, `mean_final_unrounded`, `mean_final_rounded`, `mean_final_delta`, the rounded `final_net_rounded` / `drawdown_pct_rounded` percentiles, `loss_probability_rounded`, `ruin_probability_rounded` and a note. Both paths use the same draws so the comparison is matched.
- The **Monte Carlo** card adds a `block` select (shuffle / 3 / 5 / 10 trades) and a `lot size` input, a note naming the block replay, and a sixth cell (`lot rounding`) with the unrounded to rounded mean final result and how many sizes were floored or skipped; the sixth cell appears only when the lot changes a trade.
- Fix the top bar at 1024 px in advanced mode: with the wide `current -> next` update chip and the equity loaded, the provider badge overflowed by 17 px and clipped the theme picker; the provider badge now hides from 1100 px down (measured 0 px internal and page overflow from 390 to 1920 px).
- Backend tests for the lot replay (floor, skip, flat path, rows without units, bounds), the block bootstrap (method, deeper tail drawdown when losses cluster, chronological order, determinism), the API options and query limits; vitest tests for the new formatting helpers, the sixth cell and the model controls; the browser walk drives both controls at 1440 and 390 px with a geometry check. Renders at 1024, 1280, 1366, 1920 and 390 px in `docs/renders/stats-montecarlo-lot-*.png`.

## 0.1.83 - 2026-12-16

### Added

- **Risk window selector** — the risk & drawdown card switches between `24h`, `7d` and `all`. The server filters the closed-equity curve by timestamp and recomputes the peak, current and max drawdown inside the chosen window (`GET /api/dashboard/risk?window=24h|7d|all`), with `window`, `windows` and `range_start` in the response.
- **Risk curve export** — `export csv` on the risk card downloads `ezur-bot-risk-<window>-<date>.csv` with `ts,equity,peak,drawdown_pct`; the server also serves `GET /api/dashboard/risk/export?format=csv|json&window=...` (canonical JSON `ezur-bot.risk-drawdown.v1`).
- **Editable drawdown thresholds** — the system alerts card lets the operator set and reset the drawdown alert/critical percentages (`POST /api/dashboard/alerts/thresholds`, persisted in the store key `dashboard_alert_thresholds_v1`, defaults 5% / 10%). Both the alert engine and the risk card use the saved values.

### Tests

- Backend: window filtering with recomputed peak and drawdown, invalid window rejected, threshold persistence and validation, alerts honoring saved thresholds, thresholds/risk export endpoints and CSV/JSON headers.
- Browser walk: switches to the 24h window, downloads the risk CSV, saves custom thresholds (7.5% / 14%) and checks the confirmation message; still fits at 1440 and 360 px.

## 0.1.82 - 2026-12-16

- Add **risk and drawdown** on Start (basic and advanced): `GET /api/dashboard/risk` computes the underwater curve from closed paper equity against the initial capital, current and maximum drawdown in percent and USD, peak/equity, open risk, daily loss used against the configured wall, trades used, the auto risk preset with its reasons and the configured drawdown cap. The card shows six flat cells, a flat SVG drawdown chart, a status badge (ok/attention/critical at the same 5%/10% thresholds as the alerts) and `refresh`; it is read-only and never places or changes anything.
- Add **strategy comparison export**: `GET /api/strategies/comparison/export?format=csv|json` downloads the comparison as CSV (same columns as the card) or canonical JSON (`format: ezur-bot.strategy-comparison.v1`, sorted keys, fixed separators); the card adds `export json` next to `export csv`. Invalid formats return `422`.
- Add backend tests for the risk curve/limits and both export formats, a Vitest suite for the risk card and JSON export, and extend the headless browser walk to cover the risk card, refresh and JSON download at 1440 and 360 px. Document the routes in `docs/API.md`, the card in `docs/UI.md` and the round in `docs/ROUND65.md`.

## 0.1.81 - 2026-12-16

- Add **Monte Carlo** on Statistics · Performance: `GET /api/stats/monte-carlo` bootstraps the closed history with replacement (`runs` 1..5000, `horizon` 1..1000, `seed`, `ruin_pct`) and returns `final_net` percentiles (p05..p95), `drawdown_pct` (p50, p95, worst), `loss_probability`, `ruin_probability` (`null` without capital), `small_sample` and the seed. Same seed and history give the same numbers. The card shows five flat cells, a `resample` button and a note that it is a stress map, not a forecast.
- Add **position size** on Start (basic and advanced): risk budget / stop distance from the snapshot equity and `risk_per_trade_pct`, with entry (blank uses the live price), stop and optional target; shows units, money at risk, notional, stop distance percent and reward/R:R, refuses impossible input with the reason and saves nothing.
- Fix the top bar at 1440 px when an update is available: the stale-candle chip now hides from 1500 px down, so the `current → next` chip fits with zero overflow.
- Add `server/monte_carlo.py`, `tests/test_monte_carlo.py`, vitest tests for both cards, a browser walk for both, `docs/ROUND64.md` and renders at 1024, 1280, 1366, 1920 and 390 px.

## 0.1.80 - 2026-12-16

- Add **alert history and acknowledgement** to the system alerts card: `GET /api/dashboard/alerts` now records one history entry per alert spell (first_seen, last_seen, count 1, resolved_at, acked_at), keeps the newest 50 in the kv store and returns the newest 10 as `history`; an alert that stays active keeps one entry and its ack, when it resolves the entry gets `resolved_at`, and if it returns later it opens a new entry. Active alerts carry `acked` so the card shows the ack state.
- Add `POST /api/dashboard/alerts/ack` with optional `{"id": "..."}` (empty body or no id acknowledges every open alert). Acknowledgement never hides or clears a fault: the alert stays visible with an `acked` badge and the response reports how many open entries changed.
- The **system alerts** card now shows `ack` buttons and a **recent alerts** list with resolved/acked/active badges and `export csv` (`ezur-bot-alerts-YYYY-MM-DD.csv` with id, severity, title, state, count, first/last seen, resolved_at, acked_at, detail). Documented in `docs/API.md`, `docs/UI.md` and `docs/ROUND63.md`; covered by backend, frontend and headless browser tests.

## 0.1.79 - 2026-12-16

- Add **strategy comparison** on the Start view (basic and advanced): `GET /api/strategies/comparison` runs every installed strategy through the same backtest engine on the bundled `data/BTC_1m.csv` with the active risk, fees and fills, cached by dataset and config fingerprint. The card shows strategy, active badge, trades, win rate, expectancy in R, max drawdown, net P&L, equity sparkline, gate verdict and failed gates; `refresh` reloads it and `export csv` downloads the table. Nothing is saved to the ledger and the note says it is a seed comparison, not a live result or a recommendation.
- Add **system alerts** on Start: `GET /api/dashboard/alerts` reports engine errors, startup blocks, missing/stale heartbeat or feed while running, a stale/error/degraded feed record, repeated feed errors, error events from the last 15 minutes, equity drawdown above 5%/10% and failed/dropped alert deliveries. The card refreshes every 20 seconds, has `check now`, shows `all systems normal` when quiet and never raises an alert for a deliberately paused/stopped engine.
- Add `docs/ROUND62.md`, document both endpoints in `docs/API.md` and `docs/UI.md`, and add `tests/test_dashboard_panels.py` plus a headless browser walk at 1440 and 360 px covering alerts, refresh, CSV export and no overflow.

## 0.1.78 - 2026-12-16

- Add unit, API and component tests for both features; document the two routes in `docs/API.md` and both features in the README feature list.
- Add **streak and behaviour analytics**: `GET /api/stats/streaks` reads the closed history oldest first and returns the current run, the longest winning and losing runs with their dates, and the win rate of the decisive close after a loss, after two losses and after a win (`null` when the sample is empty). A flat close breaks a run and stays out of the rate-after sample; a close with no finite `pnl_net` is skipped and counted as `unmeasured`. The Statistics Performance tab shows a **Streaks and behaviour** card backed by the route, with a `small sample` note below five closes.
- Add **analytics summary export**: `GET /api/stats/summary.csv` (optional `start` / `end`) writes one CSV with the columns `section,key,trades,measured,wins,losses,flats,win_rate,profit_factor,net_pnl,gross_win,gross_loss,avg_r,expectancy` for the overall record and every breakdown (side, weekday, UTC hour, month, holding-time band and journal tag); a missing ratio is an empty cell, never a zero. Groups are cut by the UTC prefix of `closed_ts`, the same rule as the month review and the calendar. The Statistics page carries an **export summary csv** link.

## 0.1.77 - 2026-12-16

- Add **reproducible backtest export**: `python -m server.backtest ... --reproducible-out run.json` writes canonical JSON (sorted keys, fixed whitespace, no machine-specific dataset path) with a top-level `export_sha256`; the same dataset bytes and flags give byte-identical files and the same hash even when the CSV is renamed or moved, and a changed dataset changes the hash. Two tests cover byte identity, path independence, hash verification and dataset sensitivity.
- Add an origin regression test: `Origin: null` (a `file://` page or sandboxed frame) is rejected with `403 origin not allowed`, while the live dashboard keeps accepting `http://127.0.0.1:8765` and `http://localhost:8765` for HTTP and WebSocket. Verified the running dashboard on port 8765 in headless Chromium: HTML, API and WebSocket load with no console errors.
- Add `docs/ROUND61.md` with the live verification notes and the reproducible export command.

## 0.1.76 - 2026-12-15

- Add **journal tag rename and merge**: `POST /api/journal/tags/rename` with `{"from": "...", "to": "..."}` rewrites every saved journal entry in one transaction and returns `{from, to, updated}`; both names are trimmed, lowercased and capped at 24 characters, renaming into a tag an entry already carries merges the two into one, entries without the old tag keep their timestamp, and an empty, too-long or unchanged name is a `422`. Each tag row in the journal insights card has a lowercase `rename` action that saves inline, refreshes the insights table, and moves an active tag filter to the new name.
- Add a **change block** to the month review: `GET /api/stats/month-review` now also returns `change` with `trades`, `measured`, `net_pnl`, `win_rate`, `avg_r` and `expectancy` deltas against the previous month (`null` when either month has nothing measured, trade counts always compare), and `/api/stats/month-review.md` prints a `Change vs previous:` line above the previous-month section.
- Add unit, API and component tests for the tag rename rules, the rename endpoint and the month review change block. Document the endpoint and the new payload block in `docs/API.md` and both features in the README feature list.

## 0.1.75 - 2026-12-15

- Add a **minimum reward-to-risk gate** to the risk manager: `risk.min_reward_risk` (0 = off, the default) rejects a signal whose target pays less than that many R with code `reward_too_small`, gate `reward to risk`, the limit and the measured value. Signals without a target pass the gate; the snapshot `risk.limits` carries the configured value and `reasons.ts` spells the new code out for the dashboard.
- Add a **month in review**: `GET /api/stats/month-review?month=YYYY-MM` returns trades, measured, wins, losses, flats, win rate, profit factor, net result, average R and expectancy, plus best / worst day, top exit reason, best / worst journal tag and the previous month for comparison. `GET /api/stats/month-review.md` returns the same figures as markdown.
- Add unit and API tests for the reward gate and the month review. Document both endpoints in `docs/API.md` and both features in the README feature list.
- Fix the browser walk: the monthly calendar step takes today's date from the clock instead of a hardcoded 2026-12-15, so the check no longer fails after the UTC day rolls over.

## 0.1.74 - 2026-12-15

- Add **journal insights** on Record: `GET /api/journal/insights` groups journaled trades by tag (plus an untagged group) with trades, wins, losses, win rate, net result, average R and expectancy. The table sits under the filters in basic and advanced views; clicking a tag filters the trade list.
- Add a **monthly P&L calendar** on Record: `GET /api/stats/calendar?month=YYYY-MM` returns the daily net result and trade count; the Monday-first grid marks days with closes, shows the day result, lets you click a day to filter the table, and moves between months with previous / this month / next.
- Add a **week in review** card on Record: this week against last week with net result, trades, win rate, profit factor, best and worst trade, top exit reason and best / worst journal tag; `copy week review` copies the text and `download .md` saves it as `ezur-week-review-YYYY-MM-DD.md`.
- Add **journal export**: `GET /api/journal/export.md` (and the `export journal` link) writes a markdown log with the tag summary and each journaled trade note and tags.
- Fix the remaining Spanish strings on Record (`winners`, `losers`, `session`, `flat`, period label) and document `/journal`, `/journal/insights`, `/journal/export.md`, `/stats/calendar` and `/risk/auto` in `docs/API.md`. Refresh `docs/UI.md` theme and journal notes.
- Add unit tests for the insights, calendar and export helpers, vitest tests for the week review and calendar grid, and browser checks for the new cards.

## 0.1.73 - 2026-12-14

- Add a **trade journal**: a lowercase `journal` column on Record lets you write a note and up to 5 tags for any closed trade (server-backed `GET/PUT/DELETE /api/journal[/{trade_id}]`, schema migration v7, survives reloads and clears with the history). Notes and tags show in the table, filter with `journal tags` chips, can be searched with the new Record search box, travel in `export csv` as `note` and `tags` columns, and appear in the full session report.
- Add a **search box** to Record: filters trades in place by symbol, side, close reason, result, journal note or tag (every word typed must match), with `showing N of M trades` and a clear button.
- Add **download full report** on Start: a plain-text session report with the engine state, equity, daily result, risk limits, open position and the recent closes with their reasons, capped at 20 lines. It downloads as `ezur-session-YYYY-MM-DD.txt` even before the first close.
- Add an outcome filter to **Record** (all / wins / losses) with a `showing N of M trades` note, and show `export csv` in the basic view too with a lowercase label.
- Show the auto preset strip on Start and list up to three short changelog lines in the update popover.
- Add an **auto preset strip** on the Start page: it previews `GET /api/risk/auto` and **use this preset** applies it with one click; the update popover now lists up to three short changelog lines.
- Add an **auto preset** card to Essential settings: it previews `GET /api/risk/auto` (risk per trade, daily loss limit, trades per day, loss brake, cooldown and the reasons) without saving anything, and **use this preset** applies it through `POST /api/risk/auto` and moves the sliders to the saved values.
- Add an **RGB** theme: a registered `--ez-hue` animates the accent, the top rule and the title; it freezes at teal under reduce-motion. The theme picker stays reachable below 1500 px.
- Regenerate the 1920x1080 and 1366x768 dark renders and add RGB and auto-preset captures.
- Add the auto risk preset: `GET /api/risk/auto` proposes risk per trade, daily loss limit, trades per day and loss-streak guards from win rate, expectancy, drawdown and R dispersion; `POST /api/risk/auto` applies it as a normal validated risk patch.
 - The dashboard Origin check accepts localhost and 127.0.0.1 as the same loopback host on the same port; another port or another site stays rejected.
 - Stop tracking `node_modules/` and ignore it at the root.
- Show the shipped changelog note on the update chip when the release body is empty, and close the notes dialog with Escape or a click outside.
- Add a flat **loss ladder** under the loss runway. Three steps show the room left after one, two and three full-risk losses; a step at the limit says `blocked`.
- End the **Check my setup** risk line with the room after one full-risk loss. A missing percent or a blocked budget hides the ladder.
- Make the runway number larger and keep the ladder inside the card at 360 px.
- Add unit, render and doctor tests for the steps. Update README, VERIFY and ROUND58.

## 0.1.72 - 2026-12-14

- Add a flat **loss runway** to the risk budget card. It counts the full-risk losses that fit in the room left today, from equity and `risk_per_trade_pct`.
- Show the money one loss risks and its percent on the same strip. A room under one risk unit says so; a blocked budget hides the strip.
- End the **Check my setup** risk line with the same runway sentence. The page still has 13 checks.
- Add tests for one loss, zero losses, a missing percent and the doctor text. The 360 px grid keeps no sideways scroll.

## 0.1.71 - 2026-12-14

- Add an **Open risk** guard to the open position card on Start. It shows the money at risk, its share of equity, its share of today's loss budget and a flat 4 px meter. The words say `Below`, `Aligned` or `Above the profile risk`; colour is never the only signal.
- A flat account says what the next trade can risk, from `risk_per_trade_pct` and equity. A missing `open_risk` stays unknown; the card does not print a zero.
- Add the thirteenth **Check my setup** line, `Open risk`, from the same function, so the card and the doctor cannot disagree.
- Flatten the Start cards: 8 px radius, one-pixel rules, no hover lift, no sweep overlay, no gradient and no shadow. The `Today` number is larger and the card index is quieter.
- Add `frontend/src/riskGuard.ts`, its component, 11 unit and render tests, and doctor assertions. The 360 px browser walk checks the guard, its card bounds and the page width, and saves the new capture.
- Full frontend suite: 405 tests in 65 files. The backend suite and the browser walk run before the release.

## 0.1.70 - 2026-12-14

- Add a flat **Session clock** beside the risk budget. It shows the next engine-day reset at 00:00 UTC, the same time in local time, and a solid day bar.
- Show the open position age and its holding-time band, or say `No open position` without a fake age.
- Show the age of the last state on Start. After 15 seconds without a state the card says `State old` and names the limit.
- Replace the endless loading skeleton with a clear error, the server message and a **Retry** button when the local link is down.
- Add **Session clock** to Check my setup. The doctor now has 12 lines; the new line reads the same reset and position values.
- Fix the visible `just now` age label: it no longer prints literal backticks.
- Add seven tests for the clock, three for the card, one for the error state and three doctor-page updates. The browser walk checks the clock at 1440 and 360 px.

## 0.1.69 - 2026-12-14

- Add a **Risk budget** card to Start. It shows the daily loss budget and the trade count with used, limit, left and a flat bar. A blocked limit says so in words. It reads the snapshot, so it adds no request.
- Add the eleventh **Check my setup** line from the same risk function, so the Start card and the doctor cannot disagree.
- Add a paper session kicker and a larger state headline. Today now leads the three cards. Remove the card hover lift and overlay. The Start page fits 360 px.
- Add six tests for the risk calculation, three for the card and one 360 px browser test. The daily report browser test also checks the card.

## 0.1.67 - 2026-12-13

- Add **Record halves** on Statistics > Summary: the latest 500 measured closes split by close time, with trades, win rate and net result for each half, a plain sign-flip warning and a screen-reader table.
- Add four read-only file checks to **Check my setup**: app files, profile file, paper database and data folder. A missing file, a broken profile or less than 50 MB free is a clear amber line.
- Compress JSON responses over 1 KB, so the 500-row trade read moves less data.
- Show a native error box when the dashboard files are missing, instead of a silent windowed exit.
- Remove the last decorative shadows: gauge glow, pulse dot glow and the inset clock-cell ring. The ring is an outline now.

## 0.1.66 - 2026-12-13

- Add **Clock**, a flat 7 by 24 heatmap of closed paper trades by weekday and session hour, with a screen-reader table.
- Name the best and worst slot only with five trades and the matching sign; an empty slot stays empty.
- Add a **Result tape** on Start with one plus or minus per measured close and the current streak.
- Read `GET /api/stats` from the engine cache and stop running the bootstrap for every breakdown row.
- Add a page test for Check my setup: six passing lines, the copied report and the release recheck.

## 0.1.65 - 2026-12-13

- Add **Time in trade**, a flat chart with six fixed duration bands, their count, win rate and net result.
- Add a screen-reader table for the bands and name a strongest band only with five trades and a positive result.
- Count the passing setup checks, copy a plain setup report and recheck the release from the page.
- Cache the derived statistics rows between tab changes.

## 0.1.64 - 2026-12-13

- Add a flat drawdown recovery panel with the recovery factor, deepest drawdown and time underwater.
- Show each drawdown episode as one bar, with an open state when the old peak is not reached.
- Add three source-backed Round 50 ideas to the docs.
- Make the Statistics section buttons report their pressed state.

## 0.1.63 - 2026-12-13

- Mark a setup state older than 15 seconds as stale.
- Keep release-check errors out of the missing-data line.
- Name the best hour only when it has at least three closed trades.
- Show hour coverage and total closed trades in the hourly chart.

## 0.1.62 - 2026-12-13

- Fix the setup check state age.
- Add the verification page to the docs index.

## 0.1.61 - 2026-12-13

- Add a Check my setup page with saved state only.
- Add a flat win rate by hour chart on Stats.

## 0.1.60 - 2026-12-12

- Show the better side by profit factor in the Direction view.

## 0.1.59 - 2026-12-12

- Add a flat net result by local hour chart. It also names the best hour in the date range.
- Remove the old agent memory files. Keep one set of project rules in English.

## 0.1.58 - 2026-12-12

- feat: chart the net result by weekday from measured closes

## 0.1.57 - 2026-12-12

- fix: show one pair once, not as best and worst
- feat: warn about the longest losing streak in the current range

## 0.1.56 - 2026-12-12

- feat: name the best pair, the worst pair and the best recovery from drawdown

## 0.1.55 - 2026-12-12

- fix: read each close once and reuse the pair rows until the trade list changes
- feat: show the net result of the last 14 local days as bars

## 0.1.54 - 2026-12-12

- feat: show the maximum drawdown for each pair under its result bar

## 0.1.53 - 2026-12-12

- fix: the equity title shows a real middle dot and the whole pair row is clickable

## 0.1.52 - 2026-12-12

- feat: pick a pair in the result chart and see its realised equity curve under the bars

## 0.1.51 - 2026-12-12

- feat: sort the trade and operations tables from their headers; missing values stay last

## 0.1.50 - 2026-12-11

- fix: commit the date input before the pair filter reads it

## 0.1.49 - 2026-12-11

- feat: filter the pair chart by an inclusive date range

## 0.1.48 - 2026-12-11

- The daily report download test runs in the CI browser job.

## 0.1.47 - 2026-12-11

- The simple dashboard shows a flat result-by-pair chart with trade counts.
- The daily report button has a real Chromium test that checks the downloaded file.

## 0.1.46 - 2026-12-11

- fix: name the daily report with the local day, not the UTC day

## 0.1.45 - 2026-12-11

- The daily report button downloads a plain-text file with the real filename.
- The report text and download code have one small module and a click test.

## 0.1.44 - 2026-12-11

- A date-only `end` filter on `/api/trades` includes the whole day.
- A bad date or an inverted trade range returns 422, not an empty list.

## 0.1.42 - 2026-12-11

- `/api/runs` returns 400 when `metrics` or `costs` is not a JSON object, not 500.

## 0.1.41 - 2026-12-11

- The registry returns 400 for a JSON array or a text number, not 500.

## 0.1.40 - 2026-12-11

- The research UI uses flat surfaces. It has no gradient, shadow or mask.

## 0.1.39 - 2026-12-11

- Every dashboard sheet is flat: no gradient, box shadow or text shadow.
- Focus uses a solid outline; state uses a solid border or color.
- The README shows the real desktop and narrow screenshots.

## 0.1.38 - 2026-12-11

- Remove the decorative shadows from the dashboard panels.

## 0.1.37 - 2026-12-11

- The version chip downloads the new exe, checks the GitHub sha256 and restarts.
- The old exe becomes `ezur.exe.old` and the next start removes it.
- The footer says `made by ezur`.

## 0.1.36 - 2026-12-11

- The status and the event feed now say why the server refused an order.
- The engine sends the same order only once per candle.

## 0.1.35 - 2026-12-10

- The essential header shows the feed chip when no candle arrived. The ONLINE badge alone hid an empty feed.
- A live start on the okx profile shows real bars and a quote on the dashboard.

## 0.1.34 - 2026-12-09

- `--host` requires a bare bind address. A value that includes a port or a
  scheme now exits 2 and names `--port`, instead of suggesting
  `--allow-remote` and then failing in uvicorn.
- The research seed file is found from any working directory. A caller that
  changed directory no longer fails with a missing config file.

## 0.1.33 - 2026-12-09

- The desktop `--port` flag rejects values outside 0 to 65535 instead of
  wrapping to another port and printing a URL nobody can open.
- A small non-zero day says `under 1% up` or `under 1% down` instead of
  showing `0%` next to a real profit or loss.

## 0.1.32 - 2026-12-09

- The Stats and Review cards no longer mix Spanish into their English
  copy: failed gates, the validation verdict and the impossible-duration
  note now read in English.

## 0.1.31 - 2026-12-09

- The History summary for trades without profit and loss now ends in
  English.

## 0.1.30 - 2026-12-09

- The Advanced header no longer clips at 1440 px; the market-stall toast that
  covered the risk card is gone, because the hero already carries it.
- English status words: no Spanish `Bloqueado` or `Operativa habilitada`.
- Whole money in the risk gauge; `1%` and `3%` without a gap; `1 win` not
  `1 wins`; `12 orders`, not `12 order(s)`.
- Remove the glow, the blur and the diagonal beam from the shell.
- A real browser test walks every tab and clicks Save settings in CI.

## 0.1.24 - 2026-12-09

- The two holdout seal errors are English and no longer run words together.

## 0.1.23 - 2026-12-09

- Say the diagnostics result and the CLI help in English: no more Spanish labels in `--strict` output or `--help`.
- Add a test that runs every CLI help and the strict diagnostics report, so mixed copy cannot return.

## 0.1.22 - 2026-12-08

- Make `--allow-remote` work with `0.0.0.0` and `::`: a wildcard bind accepts IP-literal Hosts and still rejects domain names.
- Reject a malformed Host header with 403 instead of failing inside the parser.

## 0.1.21 - 2026-12-08

- Make `--allow-remote` reachable: the origin guard now accepts the exact host the operator bound, and still rejects every other host.
- Say how to remove the app and its `%LOCALAPPDATA%` data folder.
- Report a research timeout in English.

## 0.1.20 - 2026-12-08

- Read the chart window when a history response arrives, so a drag made while a slow fetch is pending is not snapped back.
- The hook test now supplies the current window for drag and wheel, matching how the chart reports it.

## 0.1.19 - 2026-12-08

- Do not start a second history request while the first is still pending; a fetch slower than five seconds can no longer cancel itself forever.
- Add delayed-fetch and failed-fetch tests for the refresh loop.

## 0.1.18 - 2026-12-08

- Add a hook-level test that a click fits the chart and a drag or wheel keeps the window, not only that the policy object says so.
- Keep the hover callback in a ref so an inline callback cannot rebuild the chart.

## 0.1.17 - 2026-12-08

- Refresh chart history every five seconds instead of on every snapshot; the old loop cancelled its own request and left the chart loading.
- Move follow/range and explicit sizing into one chart hook, with a permanent click-versus-drag test.
- Remove the duplicated SMA period selector.

## 0.1.16 - 2026-12-08

- A click still follows the feed; only a drag or a wheel zoom holds the window.

## 0.1.15 - 2026-12-08

- Keep a manually zoomed chart window when new candles arrive.

## 0.1.14 - 2026-12-08

- Keep the chart on the newest candle while the feed grows.
- Keep the left time label inside the plot.

## 0.1.13 - 2026-12-08

- Paint the price chart once the first candles arrive, with whole-number axes.
- Remove the decorative page and card glows.

## 0.1.12 - 2026-12-08

- Keep the essential dashboard on one job and drop the duplicate network card.
- Show money in whole dollars and keep the phone header inside the screen.
- Name stale candles in days and explain an empty chart.

## 0.1.6 - 2026-12-07

- The zip now ships `data/config.default.json` and the two profile defaults,
  not the active config files. First start copies a default only when the
  active file is missing, so extracting over an install keeps user settings.
- The release assertion rejects active config files in the archive.

## 0.1.5 - 2026-12-07

- The packaged self-test leaves a database, WAL files and a lock in `data/`;
  those runtime files are now removed before the zip is built and the release
  fails if any of them come back.
- The installer metadata reports 0.1.5.

## 0.1.4 - 2026-12-07

- The installer metadata reports 0.1.4 instead of the stale 0.1.0, so Add/Remove
  Programs, the release asset name and the app version agree.

## 0.1.3 - 2026-12-07

- The packaged app reads its UI, gates and holdout files beside the executable,
  not under PyInstaller's internal folder.
- The Windows release waits for the packaged self-test and fails on its exit
  code, so a package that cannot serve its own UI is not published.

## 0.1.2 - 2026-12-07

- The Windows build installs the hashed requirements with a Windows marker for
  uvloop, fails the step when pip fails, and no longer copies a CSV that is not
  in the repository.
- The packaged desktop app runs its self-test before the release is published.

## 0.1.1 - 2026-12-07

- The desktop app publishes a tested Windows onedir build as a zip with its
  dependencies, release notes and SHA256SUMS. The build runs `--self-test`
  before upload.
- The API and readiness errors are in English.

## 0.1.0 - 2026-12-05

- The daily cap can be switched off: the snapshot drops the stale reason and
  the paper day line says `sin tope`.
- Research settings are built before the profile, and the duplicated cost
  defaults are gone from the profile seam.
- The cap-off and profile seams have tests; the backend keeps its 85% coverage
  floor.

