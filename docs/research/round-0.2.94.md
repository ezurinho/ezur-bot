# Round 0.2.94: exit quality and the journal on the home

Paper research only. No account, no key, no order. No new backtest: the
strategy, the profile and the 2027 coin list stay as in round 0.2.91.

## What the web says about exits and journals

- MFE and MAE exit efficiency (edgeveris.com/blog/exit-efficiency-mfe-mae,
  tradesviz.com/blog/mfe-mae-charts, tradejournal.ai/blog/mae-mfe-stop-loss-placement,
  costante.app/blog/trading-mfe-mae-analysis, traderwaves.com/help/reports/trade-path):
  MFE is the best move a trade reached while it was open and MAE is the worst.
  The share of the best move a winner kept (capture rate) and the R left on
  the table show whether the exit gave back a move that was there.
- Exit insights (tradesviz.com/blog/exit-insights): capture rate, hold to
  session close and the best repeatable alternative. A low capture rate is a
  hint to look at the exit, not a verdict on a small sample.
- Rule adherence cost (tradersync.com/support/how-much-is-breaking-my-plan-costing-me,
  nextpips.com/tools/rule-adherence-expectancy-comparison-calculator,
  vantagegrid.pro/how-rule-cost-works,
  practiceprocess.app/blog/rule-adherence-cost-of-breaking-rules,
  traderizz.com/guides/rule-adherence-trading-journal): the journal should
  hold what you planned and what you did, with tags and a short note, so the
  plan can be compared with the result.
- Weekly review questions (trd247.com/articles/weekly-trading-review-five-questions)
  and journal guides (tradernotion.com/blog/best-trading-journal-options-2026,
  tradeplanner.ai/blog/best-trading-journals-2026,
  tickerly.net/trading-journal-guide-build-your-edge-in-2026,
  sniperjournal.io/blog/what-is-a-trading-journal,
  journali.io/blog/day-trading-journal, edrisfinance.com/blog/best-trading-journal-2026):
  a journal only helps when the tags and notes sit next to the trade on the
  screen you look at every day.
- Risk of ruin and drawdown (tradeanalysis.io/drawdown-calculator,
  forex.eu.com/tools/drawdown-calculator,
  calculatorai.app/blog/risk-of-ruin-trading) and forward testing
  (backtrex.com/en/blog/forward-testing-trading-strategy-results-analysis,
  fxterminal.app/academy/lesson/forward-testing-and-going-live): the forward
  test is the honest check, and a small sample needs a warning.

## What shipped

- **Exit quality helpers (`frontend/src/excursions.ts`)**: `exitQuality(summary)`
  reads the excursion summary from `GET /api/stats/excursions` and returns the
  share of the best move winners kept (`capturePct`, rounded), the R left on
  the table (`leftOnTableR`) and whether the sample is small (under 10
  measured trades). It returns null when there are no candles, no covered
  trades or no winners. `exitQualityLine(summary)` says "Winners kept 62% of
  their best move. Left on the table: 2.4R." and adds "Only 4 trades measured
  so far: a guide, not a verdict." under 10 trades.
- **Exit quality line on the Simple home (`SimpleDashboard.tsx`)**: the What
  worked card now shows the exit quality line (`data-what-works-exit-quality`)
  after the consistency line. It reads the excursions endpoint again when the
  paper trade count changes.
- **Journal tags and notes on recent closes (`SimpleDashboard.tsx`,
  `styles.css`)**: each recent close in the Simple home now shows the journal
  tags and the note saved for that trade (`data-recent-journal`,
  `data-recent-tag`), so what you planned and what you wrote sit next to the
  result.
- **Words in plain English (`SimpleDashboard.tsx`)**: a new "Left on the
  table" row (`data-glossary-row="left-on-table"`): the best move a winning
  trade reached minus what it actually made, in R. A low share kept means the
  exit gave back a move that was there. The glossary row count in
  `simple-home-280.test.tsx` moved from 18 to 19 on purpose.
- **Tests**: new `frontend/src/__tests__/simple-home-294.test.tsx` (5 tests).
- **Docs**: README release line, research status, Simple home and limits;
  `docs/README.md` new research note.

## Limits

- The exit quality line needs candles that cover each trade and line up with
  its open and close time. Trades without candles are left out, and the line
  says how many trades were measured. Under 10 measured trades it says it is a
  guide, not a verdict.
- The line uses the high and low of each candle while the trade was open, so
  it is an estimate of the best and worst move, not a tick-by-tick record.
- The journal tags and notes are the ones saved on this PC. A trade without a
  journal entry shows nothing extra.
- Paper only. Paper fills are not real fills. The sealed holdout from
  2026-12-01 is untouched.
