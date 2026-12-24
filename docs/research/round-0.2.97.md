# Round 0.2.97: this week in review, a simpler interface, and the 30% drawdown rule

Paper research only. No account, no key, no order. The sealed holdout from
2026-12-01 is untouched.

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

## What shipped: this week in review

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

## What shipped: a simpler interface

- **One name for the two modes: Simple and Advanced.** The top bar switch
  said "Essential" while the Auto Trading page and the command palette said
  "Simple" and "Basic". Now the top bar, the sidebar title and foot, the
  Simple settings label, the shortcuts help and the command palette all say
  Simple and Advanced (`TopBar.tsx`, `Sidebar.tsx`, `SimpleSettings.tsx`,
  `Shortcuts.tsx`, `App.tsx`).
- **Auto Trading page (`AutoTrading.tsx`)**: its own view switch is now
  Summary and Full (it used the same Simple and Advanced names as the app
  mode switch), the lead says "Switch to Full for every number and change",
  and the page title uses the same title style as the other pages.
- **Simple home folds the long lists (`SimpleDashboard.tsx`, `styles.css`)**:
  the paper test card keeps the top lines (average win and loss, breakeven,
  expectancy, the R histogram, the goal line, the rule, the hint and the
  2020-2026 test line) and folds the rest (hold time, drawdown, streaks,
  recovery factor, pace, profit dependence, t-statistic, trades to pass,
  chance to pass, test-numbers chance, the profit factor curve and the
  "Against the old test" block) into a closed "More about the test numbers"
  details block (`data-paper-goal-more`). The glossary folds its 22 rows into
  a closed "Open the word list" details block (`data-glossary-more`). The
  What worked card folds its extra lines (profit concentration, months, day
  stats, day ride, consistency, exit quality) into a closed "More about this
  year" details block (`data-what-works-more`). Every number is still on the
  page and opens with one click.
- **Page titles and tabs**: History in Advanced mode (Record in Simple),
  Laboratory (was Lab), Operations and Configuration use the same page title
  style as the other pages; the Configuration tabs are capitalized
  (Instruments, Strategy, Risk, Schedule, Live, Advanced).
- **Daylight theme contrast (`styles.css`)**: muted text `#74849a` to
  `#5d6d82` (3.49 to 4.83 on the page background) and accent `#0f9e8f` to
  `#0b7c71` (3.33 to 5.08 on white). Both pass 4.5:1 on the page, the panel
  and surface-1. The other themes already passed.
- **Toast fix (`App.tsx`)**: a failed engine command said "Engine pausedUnable
  To"; now it says "Could not pause the engine" (start, pause, stop).
- **Overscroll (`styles.css`)**: the command palette list and the shortcuts
  panel keep their scroll inside (`overscroll-behavior: contain`).
- **Tests**: new `frontend/src/__tests__/ui-ux-297.test.tsx` (10 tests: the
  mode names, the Auto Trading Summary and Full switch, the shell copy, the
  three details blocks, the daylight contrast).

## What shipped: the strategy research (more money in the honest test)

- Pre-registration: `docs/research/round-0.2.97-preregistration.md` (sha256
  `a7fc62f266d6f00f6aac3c68397f2452a40a6cb5bb4efd51ca796d5012521216`). Full
  report: `docs/research/round-0.2.97-strategy.md` and
  `docs/research/round-0.2.97-report.json`. Script: `tools/run_297_research.py`.
- Window 2020-01-01 to 2026-12-01, 25,000.00 USDT start, 5 bps taker per side,
  one tick slippage, next-open fills, real Binance funding for BTC, ETH, SOL
  and XRP. 14 selection rules, 15 sizing combos, 8 strategy variants.
- **Chosen rule `year_pf16_n75_dd30_core`**: the same rule as round 0.2.91
  except the drawdown cap in the yearly coin list goes from 25% to 30% of
  25,000 (min trades 75, min PF 1.6, net above zero, core coins BTC, ETH, SOL
  and XRP always in, yearly rebalance). Same construction (4 slots, 6% open
  risk, 1% risk, volatility target 48%, short weight 0.85, max correlation
  0.0), same brake (20% limit, floor 1.0, halt 1.25), same strategy.
- **7 years**: 998 trades, profit factor 2.06, win rate 30.06%, net
  470,941.61 (+1883.8%), 7-year CAGR 53.23% (was 52.01%), closed drawdown
  16.91%, marked drawdown 17.24%, no losing year. Years: 2020 +23,223; 2021
  +9,706; 2022 +3,107; 2023 +74,040; 2024 +120,303; 2025 +35,019; 2026
  +205,543.
- **Without the best trade**: 998 trades, profit factor 1.84, net 363,688.05,
  7-year CAGR 47.99%, closed drawdown 16.91%, marked drawdown 17.24%, no
  losing year (the bar was above 354,264.29).
- **2024-2026 fresh start**: 501 trades, profit factor 2.07, net 66,788.90,
  closed drawdown 16.91%, marked drawdown 27.21%, no losing year (the bar was
  above 61,772.81).
- **Real engine against the replay**: 2024-2026 replay 63,274.82 / 444 trades
  against the engine 63,428.94 / 439 trades (net 0.24%, trades 1.13%,
  accepted); 2026 only replay 17,694.86 / 142 trades against the engine
  19,648.39 / 142 trades (net 11.04%, trades 0.00%, accepted, explained by
  the live signal path).
- **Monte Carlo** (2,000 draws of one year): median +50.93% (p5 +2.74%, p95
  +201.05%), median max drawdown 7.59% (p95 13.97%), 3.8% chance of a losing
  year, 0% ruin; 143 trades a year. Capital for 24,000 a year at the average
  year: 8,918 USDT.
- **What did not pass**: 13 of the 14 selection rules (lower PF or trade
  thresholds make less, top 3/5/6/8 by PF make less, half and quarter
  rebalance make less, the 365-day window has a deeper drawdown 18.99%, the
  Sharpe-like top 5 makes less, the 100-trade rule has a fresh marked
  drawdown 31.23%); every sizing combo that makes more (vol 0.52: 56.15% CAGR
  with 18.23% closed drawdown; vol 0.56: 59.01% / 19.54%; risk 1.1%: 58.27% /
  18.50%; risk 1.2%: 62.41% / 20.06%; short 1.0: 54.79% / 17.09%; long 1.1:
  57.36% / 18.40%; 5 slots: 52.99% / 19.02%) and the combos that change
  nothing (8% open risk, brake 24, no brake); every strategy variant that
  makes more (channel 20: 58.35% / 20.27%; stop 2.5: 61.86% / 17.23%; trail
  5: 65.28% / 19.57% and losing 2022; channel 20 + stop 2.5: 65.45% / 21.99%;
  ADX 20: 59.37% / 18.66%) and the ones that make less (slope 10: 38.38%;
  ATR min 0.5%: 45.38%; breakout 0.2 ATR: 55.57% but fresh net 56,168.69
  below 61,772.81).
- **Profile**: `profiles/okx/config.json` `portfolio.max_dd_pct` 25.0 to
  30.0; `config/okx-validation.json` the same; `data/okx/walk_forward.json`
  `rule.max_dd_pct` 25.0 to 30.0. The 2026 and 2027 lists stay BTC, ETH, FIL,
  SOL and XRP (the 2025 list adds DOGE, in the past). The real profile on
  this PC was updated and the hidden engine restarted.
- **Limits**: 2020-2023 was used in earlier rounds to pick the base rules, so
  this is still in-sample research, not a live forward record. The core list
  is the four coins with a real funding file (data availability, not a
  performance pick). The marked drawdown is the pain while trades are open.
  Nothing here is a promise.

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
- The details blocks on the Simple home are closed by default; every number
  is still in the page and opens with one click.
- Paper only. Paper fills are not real fills. The sealed holdout from
  2026-12-01 is untouched.
