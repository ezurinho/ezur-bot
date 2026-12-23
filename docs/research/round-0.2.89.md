# Round 0.2.89: does one trade carry the test? — profit dependence and the profit factor curve

This round has no new backtest. The strategy, the profile and the 2027 coin list
stay as they were in round 0.2.80. This round adds the robustness check that
asks whether the paper test still works without its best trades, and a strip
that shows how the profit factor moved trade by trade.

## What the web research said

We read public guides on profit dependence, removing the best trades and
small-sample profit factor:

- **Profit dependence on the best trades** (nextpips.com, tool page read
  December 2026): "Share of profit = sum of the best N trades ÷ total result.
  Result without them = total − that sum, and the average per remaining trade =
  that ÷ (trades − N). If removing a few winners turns the system negative, the
  edge depends on outliers that may not recur, which calls for more caution in
  sizing." The page adds: "Removing the top 5 percent of trades is a common
  stress test; if the system is still profitable, the edge is more broadly
  based."
- **The five largest winners test** (forextradecapital.com, November 4, 2026):
  "strips out the five trades with the highest profit and recalculates every
  performance metric: net P&L, Sharpe ratio, maximum drawdown, win rate,
  profit factor. If the account stays profitable and the ratios hold, the edge
  is distributed across the trade population. If the account flips negative or
  the Sharpe collapses from 1.8 to 0.3, profitability was riding on five
  outcomes." Its worked example: 80 trades, profit factor 1.97 and expectancy
  103 before the five best trades; profit factor 1.04 and expectancy 5.60
  after.
- **One trade can distort a backtest** (sggroup.jp): "Remove the largest
  winner, then the top three and top five winners, and recompute every KPI."
  Its table: 120 trades, +10R and profit factor 1.45; largest winner removed,
  119 trades, −4R and profit factor 0.82; top three removed, 117 trades, −11R
  and profit factor 0.61. "When one trade contributes more than the strategy's
  entire net profit, the backtest has not demonstrated a broad edge."
- **Removing the best trades** (wildflower.money, Trading School lesson
  4.3.4.4): "Remove the best 1, 3 and 5 from a sorted copy... Some results lean
  on a few big trades. Removing the best few and totalling what's left shows
  how much a result rests on them... Leaning on a few trades isn't
  automatically bad; some strategies, such as trend-following, are built that
  way." The lesson also says to check that big winners are real and to try the
  worst trades too.
- **Profit factor lies on small samples** (i-maxprofit.com): "Thirty trades,
  gross profit 210,000, gross loss 100,000 — profit factor 2.1... Now remove
  the single best trade, worth 90,000: 120,000 against 100,000, profit factor
  1.2. The method did not change. One trade out of thirty did." And: "A quick
  robustness check: drop your three best trades and recompute. If profit
  factor falls below one, you do not have a system, you have a few good days."
  The same post notes that the cumulative profit factor plotted across the
  history shows "not the final number but how it moved".
- **Forward testing** (traderizz.com, guide read December 2026): the forward
  test checks whether the frozen rules can be run in real time; a trade log
  alone misses the signals that never became trades. The bot already keeps a
  rejection log for skipped signals, so this round did not add an event log.

## What the bot was missing

- The **Paper test** card showed the profit factor, the streaks, the recovery
  factor and the R histogram, but it could not say what the profit factor
  would be without the best trade or without the 3 best trades: it could not
  say whether a few big trades carry the test.
- Nothing showed how the profit factor moved from trade to trade: a factor
  that jumped on one trade and settled at the end looked the same as one that
  climbed steadily.
- The Words in plain English card had no row for profit dependence.

## What shipped in 0.2.89

- **Profit dependence in the paper goal block** (`server/paper_goal.py`): the
  block now carries `pf_without_best` and `pf_without_top3` (the profit factor
  after removing the best trade and the 3 best trades; null when no losing
  trade is left or no trade is left), `net_without_best` and
  `net_without_top3` (the net money of the same remaining trades) and
  `cumulative_pf` (the profit factor after each closed trade in close order,
  null before the first loss). The snapshot, `GET /api/paper-goal` and
  `GET /api/brain` carry the same block; `docs/API.md` lists the new fields.
- **Dependence line on the Paper test card** (`frontend/src/paperGoal.ts`,
  `SimpleDashboard.tsx`): new `paperGoalDependenceLine(goal)` says "Without
  the best trade, profit factor would be 1.17 (now 2.83). Without the 3 best
  trades, 0.85. A few big trades carry the test." ("One trade carries the
  test." when the factor without the best trade is under 1.00; the 3-best
  part needs more than 3 trades; null under two trades, without a winning and
  a losing trade, or without the fields). Shown as `data-paper-goal-dependence`
  after the pace line.
- **Profit factor strip on the Paper test card** (`frontend/src/paperGoal.ts`,
  `SimpleDashboard.tsx`, `styles.css`): new `paperGoalPfCurve(goal)` maps
  `cumulative_pf` onto a small SVG box with the 1.00 break-even line and the
  target line inside the box, and `paperGoalPfCurveNote(goal)` says "Dashed
  lines: 1.00 break-even and 1.335 target." Shown after the R histogram as
  `data-paper-goal-pfcurve` (`data-pfcurve-points`, `data-pfcurve-last`,
  `data-pfcurve-max`) with the note `data-paper-goal-pfcurve-note`. New
  `.home-pfcurve*` CSS before the RGB block.
- **Words in plain English** (`SimpleDashboard.tsx`): a new "Profit
  dependence" row (`data-glossary-row="profit-dependence"`): what the profit
  factor would be without the best trade, and without the 3 best trades;
  under 1.00 means a few big trades carry the test. The glossary row count in
  `simple-home-280.test.tsx` moved from 15 to 16 on purpose.
- **Docs**: `docs/research/round-0.2.89.md`, `docs/README.md` (124 docs),
  `docs/API.md` (paper_goal `pf_without_best`, `pf_without_top3`,
  `net_without_best`, `net_without_top3`, `cumulative_pf`), CHANGELOG 0.2.89,
  README (badge text, release line, research status, notes line, Simple home,
  limits); version 0.2.89 in `server/__init__.py`, `pyproject.toml`,
  `frontend/package.json` + `package-lock.json`, `installer/ezur.iss`.
- **Tests**: new `tests/test_round289.py` (5 tests: remove the best trades,
  one trade carries the test, null without losses or trades, live and old
  trades skipped, API and snapshot carry the fields). New
  `frontend/src/__tests__/simple-home-289.test.tsx` (5 tests: dependence line,
  hidden cases, curve geometry, curve null cases and note, card and glossary).

## Limits

- The dependence check removes the best trades from the closed paper trades
  since the test start; it is a robustness check, not a verdict. A
  trend-following test can lean on a few big trades and still be sound.
- The profit factor without the best trades is null while there is no losing
  trade left to divide by; the line hides until there is a winning and a
  losing trade.
- The profit factor strip draws only trades with a profit factor (after the
  first loss); the top of the box is the highest factor or the target plus a
  half, so the target line always sits inside the box.
- Paper only: the bot never places a real order in this round.
