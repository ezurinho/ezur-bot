# Round 0.2.97: this week in review on the home

Paper research only. No account, no key, no order. No new backtest: the
strategy, the profile and the 2027 coin list stay as in round 0.2.91.

## What the web says about the weekly review

- Five questions for a weekly review (trd247.com/articles/weekly-trading-review-five-questions):
  did I follow my rules, what did each mistake cost by tag, which setups
  worked, did I keep my risk the same, and what is the one change for next
  week. "A losing trade that followed the plan is a pass." "No verdict before
  about 20 to 30 trades." "Make only one change per week."
- Twelve questions (edgetrail.app/guides/weekly-trading-review): the net in
  money and in R, the number of trades, rules and mistakes, the best and
  worst setup, the weekday, the daily limits, what to keep, stop and start,
  and the one lesson to focus on next week.
- Six steps (tradersync.com/weekly-trading-journal-routine): totals, by
  setup, plan against off-plan, mistakes, time and day, then decide.
- The Friday review (tradelyser.com/learn/trading-journal/how-to-review-your-trading-journal):
  three minutes a day, fifteen minutes on Friday, forty-five minutes a month;
  replay the worst trade; write one change down.

## What shipped

- **Week review helpers (`frontend/src/homeWeekReview.ts`)**: new
  `homeWeekReview(trades, journal, nowMs)` adds up this week's closed trades
  from Monday 00:00 UTC to next Monday 00:00 UTC (the same `weekStart` the
  History week review uses): trades, wins, losses, flats, net, average R,
  gross profit and loss, profit factor (null without a losing trade), fees,
  funding, costs, best and worst trade, green and red days, and one row per
  journal tag (a trade with two tags counts in both rows; tagged and untagged
  totals count it once). `homeWeekReviewBestLine`, `homeWeekReviewTagLine`,
  `homeWeekReviewDaysLine` and `homeWeekReviewCostsLine` write the plain
  lines; `homeWeekReviewSummaryText` writes the copy text.
- **"This week in review" card on the Simple home (`SimpleDashboard.tsx`,
  `styles.css`)**: a new card right after the week squares (`data-week-review`)
  shows the week range ("Week of Dec 21 to Dec 27", `data-week-review-range`),
  three tiles (`data-week-review-trades`, `data-week-review-net`,
  `data-week-review-pf`) with the trades and wins/losses, the net and average
  R, and the profit factor with the money made and lost, then the best and
  worst trade (`data-week-review-best`), the tag rows (`data-week-review-tags`,
  or `data-week-review-tags-empty`), the green and red days
  (`data-week-review-days`), the fees and funding line
  (`data-week-review-costs`) and the small-sample note (`data-week-review-note`:
  "A week is a small sample: a hint, not a verdict. Paper money only."). With
  no closed trades this week it says "No trades closed this week yet. The
  review fills in as trades close." (`data-week-review-empty`).
- **Copy week summary (`SimpleDashboard.tsx`)**: a "copy week summary" button
  (`data-week-copy`) copies the same review as plain text and says "summary
  copied", "clipboard not available" or "could not copy" (`data-week-copy-note`).
- **Words in plain English (`SimpleDashboard.tsx`)**: a new "Week review" row
  (`data-glossary-row="week-review"`): this week from Monday to Sunday:
  trades, net, average R, best and worst trade, and what each tag made; a week
  is a small sample, not a verdict. The "Tag" row now names both cards. The
  glossary row count in `simple-home-280.test.tsx` moved from 21 to 22 on
  purpose.
- **Tests**: new `frontend/src/__tests__/simple-home-297.test.tsx` (8 tests).
- **Docs**: README release line, research status, Simple home and limits;
  `docs/README.md` new research note.

## Limits

- A week is a small sample: the card says so and never calls a week a verdict.
  One big trade moves the net, the average R and the profit factor a lot.
- The week runs from Monday 00:00 UTC to next Monday 00:00 UTC, the same rule
  as the week squares and the History week review; a trade closed on Sunday
  night UTC counts in that week.
- The tag rows use the journal entries saved on this PC; a trade with two tags
  counts in both rows, so the tag rows do not add up to the tagged total, and
  the bot does not know which tags are mistakes or setups.
- The costs line uses the `fees` and `funding` fields on the closed trades; an
  older row without them counts as zero.
- Paper only. Paper fills are not real fills. The sealed holdout from
  2026-12-01 is untouched.
