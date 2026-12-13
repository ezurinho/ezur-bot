# Verify Pares

Run `pares.exe serve` and open the dashboard. It is paper only.

## Check my setup

1. Press **Check my setup**.
2. Read the rows: installed version, latest release, paper mode, data quality, walk-forward windows, latest candle, browser, account, missing data, next step and last error.
3. The data quality row must say `Passed`. If it says `Failed`, run `pares verify-data` and read the first failed check.
4. The latest candle row must show the last saved UTC day. If it says `Unknown`, run `pares backfill`.
5. Read **Next step**. It names the first item to fix, or the walk-forward check when the setup is ready.
6. The walk-forward row names the saved window count and the latest out-of-sample day. If it says `No saved study`, run `pares walkforward --save`.
7. The paper mode row must say `On. live_enabled is false.` If it says `Off`, stop and set `live_enabled` to false.
8. The one real-account step: none. Pares uses saved data and a local dashboard.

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

## Paper check

The dashboard must show `paper`. If it shows anything else, stop and send a screenshot. Pares has no live order path.
