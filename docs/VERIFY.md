# Verify Pares

Run `pares.exe serve` and open the dashboard. It is paper only.

## Check my setup

1. Press **Check my setup**.
2. Read the rows: installed version, latest release, paper mode, data quality, walk-forward windows, latest candle, browser, account, missing data, next step and last error.
3. The data quality row must say `Passed`. If it says `Failed`, run `pares verify-data` and read the first failed check.
4. The latest candle row must show the last saved UTC day. If it says `Unknown`, run `pares backfill`.
5. Read **Next step**. It names the first item to fix, or the walk-forward check when the setup is ready.
6. The walk-forward row names the saved window count and the latest out-of-sample day. If it says `No saved study`, run `pares walkforward --save`.
7. The saved screen row names the screen count and the latest screen report. If it says `No saved screen report.`, run `pares screen --from 2023-01-01 --save`.
8. The paper mode row must say `On. live_enabled is false.` If it says `Off`, stop and set `live_enabled` to false.
9. The one real-account step: none. Pares uses saved data and a local dashboard.
10. The topbar must show a bordered stamp with `paper` and `no orders`. A live mode is a stop sign, not a colour-only chip.

## Setup score (0.2.57)

1. Open the dashboard. The Data health band shows one score such as `4/5` beside `paper`.
2. The score counts five facts: quality pass, fresh candle, saved walk-forward study, saved screen and paper lock. A missing fact is a gap, not a zero.
3. The line under the number names the first gap, for example `first gap: fresh candle`. A full score says `all saved facts pass`.
4. Press **Check my setup**. The **Setup score** row shows the same number and the same first gap.
5. At 360 px the score sits beside the paper stamp and the page does not scroll sideways. The browser test reads `data-page-scroll="360"` and `data-score="ok"`.
6. The score adds no request: it reads the health payloads that the page already fetched.

The tests `tests/unit/test_web_health_browser.py` (5/5, 4/5, 1/5 and 360 px), `tests/unit/test_web_assets.py` (markup and wiring) and `tests/unit/test_doctor.py` (fresh 5/5 and the first gap) cover this path.

## Evidence verdict

1. Open the dashboard and scroll to **Walk-forward windows**. The verdict block is the first read, above the chart.
2. Read the big number: positive windows out of all saved windows. The facts line names how many of the windows with a 5× bill stay positive at 5× cost.
3. More than half positive at 1× and more than half of the known windows positive at 5× says `evidence holds`. A failing 1× majority says `no edge`. A passing 1× majority with a failing 5× majority says `cost fragile`.
4. A missing 5× bill says `cost unknown`; it is not a zero. Fewer than five saved windows says `thin sample` and is not scored. No saved study says `no study`.
5. The state is a polite status region. Colour is not the only signal: the state word and the counts are text.
6. Press **Check my setup**. The **Evidence** row names the same state and counts.
7. At 360 px the block stacks and the page must not scroll sideways. The browser test reads `document.body.scrollWidth` at 360.

## Data health

1. Open the dashboard. The band sits above the price chart and reads saved data only.
2. The quality cell says the check count and `pass`, `fail`, `no report` or `unavailable`. A failed cell names the count; do not read it as ready.
3. The latest candle cell names the last UTC day and `fresh` or `stale`. The stale rule is three hours for a 1 h candle. A missing candle says `none`; it is not zero.
4. The walk-forward cell names the saved window count and the latest out-of-sample day. The screen cell names the shortlist count and the saved date.
5. Each cell has an `open` word and a real link to the panel that owns the detail. The link has a plain label for a screen reader.
6. At 640 px and narrower the band uses two columns. At 360 px the page must not scroll sideways.
7. Stop the API while the page is open. The affected cells say `unavailable`; the other cells keep their values. A load in progress says `reading`, not an empty box.

## Focus pair

1. Select a symbol with a saved screening report. The **Focus pair** panel sits under the price chart.
2. The panel names the best saved pair for that symbol. It prefers a pair that passed every stage, then the lowest BH q.
3. Read beta, half-life, BH q and EG p. The sentence says `Shortlist pair` or `Watch pair`, and it says `Saved screen only. This is not an order.`
4. Press **Show in table**. The pair table scrolls into view, the matching row takes focus, and a solid outline marks it.
5. Select a symbol that has no pair in the saved window. The panel must say `No screen pair for SYMBOL in this window` and must not show a button.
6. Remove every saved screen report. The panel must say `No saved screening run` and name `pares screen --from 2023-01-01 --save`.
7. Stop the dashboard API while the page is open. The panel must say `The screening report did not answer` and the rest of the page must keep working.
8. The panel adds no request. It reads the payload that the pair table already fetched.

## 360 px layout

1. Open the dashboard at 360 px wide in a real browser.
2. The topbar must wrap into two rows: brand and paper stamp, then **Check my setup** and the status.
3. The focus stats must use two columns. **Show in table** must be full width.
4. The price chart must be shorter. Wide tables must scroll inside their own box.
5. The page must not scroll sideways: `document.documentElement.scrollWidth` must stay at 360 or less.
6. This round tested the empty state at 360 px on the real server. It did not test 360 px with a full saved report and a long pair table. That case is covered by the table scroll rule, not by a browser run.

## Coverage calendar

1. Select a symbol and market with saved 1 h bars. The calendar sits under the price chart.
2. One cell is one UTC day. A full bar means 24 bars, a short bar means 1 to 23, and a dashed cell means none.
3. The summary must give the start date, the end date and the complete, partial and missing counts.
4. A missing day must show `0 of 24 hourly bars` in its label and must not draw a price or a synthetic bar.
5. Change the range to 30 d, 90 d and 1 y. The calendar must follow the range and scroll sideways on a narrow screen.
6. Press Tab to the calendar. The table must read the weekday, the full date and the bar count. The summary is linked to the table.
7. The browser test uses saved fixtures because this checkout has no `data/` lake. I did not run the calendar against a live lake in this round.

## Window timeline

1. Open the Walk-forward screen with a saved study that has in-sample and out-of-sample dates.
2. Each row is one window on a shared date axis. The muted span is in-sample; the solid span is out-of-sample.
3. A green out-of-sample span ends positive. A red span ends negative. The net value is written at the end of the row, so colour is not the only signal.
4. The header names the saved window count and the full date range.
5. A window with a missing or reversed date pair stays out of the drawing. The note names how many did.
6. Press Tab. The scrollable saved-window table takes focus and keeps its label. The chart has a text description, and the same values are in the table.

## Out-of-sample drawdown

1. Open the Walk-forward screen.
2. **Out-of-sample drawdown** is the largest peak-to-trough drop of the stitched window sequence, starting at zero.
3. The value names the window where the drop happened. It is not a new backtest and it does not change a position.
4. The summary above the timeline gives the same totals in text.

## Cost hurdle

1. Open the Walk-forward screen with a saved study that has a gross result and a cost bill.
2. The **Cost hurdle** rows show each window with a saved gross result and cost bill: gross, cost and net. A positive-gross row says `clears` or `hurdle`; a window with no positive gross says `no edge`.
3. The label shows how many positive-gross windows clear cost and the cost as a share of gross. The note names the windows that end below zero after cost, or says there is no edge to protect.
4. A missing gross or cost field hides that window from the chart. It never treats a missing bill as zero.
5. This chart reads stored report fields. It does not change a strategy, a position or the cost model.

## Positive windows

1. Open the Walk-forward screen.
2. Run a study with `--save`.
3. The **Positive windows** bar shows how many windows ended with a positive net result.
4. A low share means most windows lost money. Do not trade from that study.
5. If the bar is missing, the study has no completed windows.
6. The **Longest losing run** and **Worst window** boxes use the windows in the selector. A run of negative net results counts as a loss; a zero or positive window breaks the run. The worst window shows the original window number, even after a filter.

## 5x cost survival

1. Open the Walk-forward screen with a saved study that has a 5x cost bill.
2. The **5x cost survival** strip shows one cell per window. Green means the window still has a positive net at 5x cost; red means it does not.
3. The note names the worst 5x window. A missing 5x bill hides the strip; it never treats a missing bill as zero.
4. Press Tab. The scrollable tables take focus and show their labels.

## Screen cache

1. Open the dashboard twice within ten seconds.
2. The second `/api/screen` call must reuse the parsed report. It reads no screen JSON file.
3. A new saved screen appears on the next poll after ten seconds. The panel never shows a half-written report.
4. The unit test counts the report index calls: one for two polls.

## What this round tested

- The focus pair in headless Chrome: a passed pair, a symbol with no pair, no saved report, an API error, the loading state and the table handoff.
- The flat theme: no gradient and no `box-shadow` in the shipped CSS.
- The real dashboard at 360 px with no saved data. The topbar wrapped and the page did not scroll sideways.
- The evidence verdict in headless Chrome: holds, fragile, no edge, cost unknown, thin sample and no study, plus no page scroll at 360 px.
- The data health band in headless Chrome: ready, stale, empty, loading and unavailable states, plus two columns and no page scroll at 360 px.
- A full saved-screen fixture at 360 px with 40 pairs. The full pair table scrolled inside its box and the page stayed at 360 px. This closes the round 54 layout gap.
- A saved-screen fixture at 360 px with the focus pair and the table handoff. The page still did not scroll sideways.
- 0.2.55 unit, API and browser tests, including the screen cache.
- The doctor shows the saved screen, a loading row, paper mode first and keeps its keyboard close.

## What this round did not test

- A real saved screen from the lake at 360 px. The new 40-pair test uses a fixture, not the lake.
- The Windows `.exe` in this checkout. The Windows workflow builds it and runs the packaged smoke test.
- A live data lake. The browser tests use saved fixtures.
- A screen reader on real hardware. The labels and focus order are checked in the DOM only.

## Paper check

The dashboard must show `paper`. If it shows anything else, stop and send a screenshot. Pares has no live order path.

## Candle age (0.2.58)

1. Open the dashboard and find **Latest candle** in the Data health band.
2. Read the small line under the date.

Pass: it says `Nh Nm old` and `fresh under 3h`, or `stale at 3h` when the saved
candle is older than three hours. A missing candle shows `none`, not a zero.
3. Press **Check my setup**. The **Latest candle** row shows the same date and
   the same age.
4. At 360 px the line stays inside its cell and the page does not scroll
   sideways. The browser test covers the fresh and stale cases.
