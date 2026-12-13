# Verify Pares

Run `pares.exe serve` and open the dashboard. It is paper only.

## Check my setup

1. Press **Check my setup**.
2. Read the rows: installed version, latest release, browser, data, last error.
3. The browser row must say the dashboard is open.
4. If data is missing, run `pares walkforward --save` and reload the page.

The one real-account step: none. Pares uses saved data and a local dashboard.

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
4. Press Tab. The three scrollable tables take focus and show their labels.

## Paper check

The dashboard must show `paper`. If it shows anything else, stop and send a screenshot. Pares has no live order path.
