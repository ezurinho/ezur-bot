# Verify Pares

Run `pares.exe serve` and open the dashboard. It is paper only.

## Check my setup

1. Press **Check my setup**.
2. Read the rows: installed version, latest release, data quality, latest candle, browser, account, missing data, next step and last error.
3. The data quality row must say `Passed`. If it says `Failed`, run `pares verify-data` and read the first failed check.
4. The latest candle row must show the last saved UTC day. If it says `Unknown`, run `pares backfill`.
5. Read **Next step**. It names the first item to fix, or the walk-forward check when the setup is ready.
6. The one real-account step: none. Pares uses saved data and a local dashboard.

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
