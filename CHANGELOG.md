## 0.2.61 - 2026-12-15

- Show a short **what's new** under the update strip: the first two bullets of the latest release body, or the running version's own changelog entry when the body is empty. The API and `update-check --json` carry the same `notes` list.
- Keep the notes in the six-hour cache, so a cached answer still says what changed.
- Add tests for the bullet extraction, the changelog fallback and the cache round trip.

## 0.2.60 - 2026-12-15

- Add `--json` to `pares update-check`. It prints one JSON object with the same fields as `/api/update` and nothing else on stdout, so a script can read the installed version, the latest release and the cache age. The human output stays the same.
- Give the update strip's action buttons a short hover lift and a press, stop them with reduce-motion, and set its version numbers in tabular figures.
- Add CLI tests for the JSON output and the human output; update the README examples.

# Changelog

## 0.2.59 - 2026-12-14

- Add `pares update-check` and `GET /api/update`. Both compare the installed version with the latest public GitHub release, ignore prereleases and malformed tags, and cache the answer for six hours in the user cache folder. A failed feed is reported as `unknown`, never as a made-up version.
- **Check my setup** now has **Check now**, a release-page link and the `git pull` upgrade step when a newer tag exists. The dashboard shows a compact update strip with the installed and latest versions, the check time and the same actions. The automatic check runs once on page load and stays silent when the feed is offline.
- Correct the LICENSE copyright holder to `ezurinho`.
- Add a security policy and an issue template.

## 0.2.58 - 2026-12-14

- Add the **candle age** to the Data health band: the saved candle shows `2h 14m old` plus `fresh under 3h` or `stale at 3h`, with the same rule as the setup score.
- Return `latest_bar_age` from the doctor and append it to the **Latest candle** row in **Check my setup**.
- Test a fresh candle, a stale candle and the doctor field; the band still fits 360 px with no sideways scroll.
- Save the sources and decisions in `docs/ROUND58.md`.

## 0.2.57 — 2026-12-14

- Add a **Setup score** to the Data health band: one `N/5` number for quality, fresh candle, walk-forward study, saved screen and paper lock, with the first gap named in words.
- Return the same score and first gap from the doctor, and add a **Setup score** row to **Check my setup**.
- Give the score a large tabular number and a flat rule; the health band stays readable at 360 px with no page scroll.
- Test the 5/5, 4/5 and 1/5 states, the first gap, the doctor row and the 360 px layout.

## 0.2.56 - 2026-12-14

- Add an **Evidence verdict** above the walk-forward chart. It counts the windows that end positive at 1x cost and the windows that stay positive at 5x cost, then gives one plain state: `evidence holds`, `cost fragile`, `no edge`, `cost unknown`, `thin sample` or `no study`. The rule is a plain majority; a missing 5x bill is not a zero.
- Enlarge the longest losing run, worst window and out-of-sample drawdown numbers to 18 px tabular figures with small uppercase labels.
- Add an **Evidence** row to **Check my setup** with the same state, and test every state.
- Add browser tests for the verdict states and the 360 px width; the page must not scroll sideways.
- Save the research sources and decisions in `docs/ROUND56.md`.

## 0.2.55 - 2026-12-14

- Add a **Data health** band above the charts. It shows data quality, the latest candle, the latest saved out-of-sample day and the saved screen. Each cell has a value, a plain state word and a link to the panel that owns the detail. The band reads the payloads the page already fetched, so it adds no request. A missing value stays missing.
- Give the first read more room: larger body type, wider panel spacing and a two-column health band at 360 px. The flat theme stays: solid rules only, no gradient and no card shadow.
- Add the saved screen to **Check my setup** and show a loading row while the saved-data check runs.
- Add browser tests for the health cell states and the two-column 360 px layout. Add a full saved-screen fixture at 360 px with 40 pairs; the table scrolls inside its box and the page stays at 360 px.
- Save the research sources and decisions in `docs/ROUND55.md`.

## 0.2.54 - 2026-12-14

- Add a **Focus pair** panel for the selected symbol. It reads the saved screening payload, picks the best passed pair, and shows beta, half-life, BH q and EG p. It says when the saved window has no pair for that symbol. It never runs a screen and never writes a report.
- The panel has a button that moves focus to the same row in the pair table. The table row takes keyboard focus and marks the match.
- Rework the topbar into a paper stamp with `paper / no orders`, and number every dashboard section. The headings, spacing and table focus ring are flat: no gradient and no card shadow.
- Rework the layout at 360 px: the topbar wraps, the focus stats use two columns, the chart is shorter, and the focus button is full width. The page has no horizontal scroll.
- Cache the parsed `/api/screen` payload for ten seconds. A repeated poll reads no report file; a test counts the reads.
- Add browser tests for the focus pair states and the table handoff. Add static tests for the paper stamp, the flat theme and the narrow layout.
- Save the research sources and decisions in `docs/RESEARCH-R54.md`.

## 0.2.53 - 2026-12-13

- Add a coverage calendar under the price chart. One cell is one UTC day for the selected symbol and market; the bar is the share of the 24 hourly bars that exist. Complete, partial and missing days are counted in the summary. A missing day is drawn as missing, never as a zero price.
- The calendar is a real table with weekday row headers and a full-date label on every day cell. The summary is linked with `aria-describedby`, and the bar length plus the named legend carry the state without colour.
- Reuse the series already loaded for the price chart, so the calendar adds no request. A minute refresh with the same timestamps skips the DOM rebuild; a browser test paints twice and reads one render.
- Check my setup now shows the paper mode. A live flag is the first missing item, before any data problem.
- Restore the coverage table scroll position from its own scroll box. The old code read the first `.table-scroll` on the page.
- Add browser tests for the calendar states, the empty range and the unchanged redraw, plus doctor tests for paper and live mode. Save the research sources and decisions in `docs/RESEARCH-R53.md`.

## 0.2.52 - 2026-12-13

- Add a window timeline to the walk-forward panel. One row per saved window on a shared date axis: the muted span is in-sample, the solid span is out-of-sample, and the net value says whether the window finished positive or negative. A window without a complete date pair stays out of the drawing and is counted in the note.
- Show the drawdown of the stitched out-of-sample sequence and the window where the drop happened.
- Add a text summary beside the walk-forward chart with the window count, net at 1x and 5x cost, positive windows and drawdown. The chart points to it with `aria-describedby`.
- Rework the dashboard in a flat paper theme with solid rules, no gradients and no rounded cards. The price, funding, basis and pair charts use the same saved data with ink colours that hold contrast on the light surface.
- Check my setup now names the saved walk-forward window count and the latest out-of-sample day.
- Cache the price series and basis payloads for ten seconds. A repeated panel request no longer reads the same Parquet range again; the new test measures the skipped read.
- Add tests for the timeline, the drawdown, the text summary, a window with no dates and the series cache.
- Save the three research sources and decisions in `docs/RESEARCH-R52.md`.

## 0.2.51 - 2026-12-13

- Add a flat cost hurdle chart to the walk-forward panel. It reads the saved gross result and cost bill for each window, says which positive-gross windows clear cost and which end below zero after cost, and marks the others `no edge`. The API exposes `gross_usd` and `cost_usd` per window and the positive-gross count in the summary.
- Cache the saved walk-forward read for ten seconds, so the dashboard does not reparse a large report on every refresh.
- Check my setup now shows the latest candle, the quality state and one next step. A failed quality report names `pares verify-data`. The panel opens on the close button, closes with Escape and keeps focus on the button.
- Fix the walk-forward panel when a newer `.manifest.json` sits beside the report. The panel now ignores manifests and reads the saved study.
- Add a browser test for the cost hurdle, API tests for the new fields and doctor tests for passed and failed quality states.
- Save the three research sources and decisions in `docs/RESEARCH-R51.md`.

## 0.2.50 - 2026-12-13

- Show a flat 5x cost survival strip in the walk-forward panel. Each cell is a real window with a 5x bill: green when its net stays positive, red when it does not. The note names the worst 5x window.
- Add keyboard focus and labels to the scrollable walk-forward tables, and describe the chart for screen readers.

## 0.2.49 - 2026-12-13

- Decode the browser harness output as UTF-8 on Windows and check the new labels without a non-ASCII separator.

## 0.2.48 - 2026-12-13

- Show the longest losing run and the worst window in the walk-forward panel.
  Both use the saved windows, and the worst label keeps the original window number.
- Load the independent dashboard panels together instead of one after another.

## 0.2.47 - 2026-12-13

- Refresh the locked environment for the 0.2.46 feature release.

## 0.2.46 - 2026-12-13

- Add Check my setup, a local doctor for version, release, browser, data and the last error.
- Show the positive-window share in the walk-forward screen.

## 0.2.45 - 2026-12-12

- Show the drawdown per leg for each symbol in the cost table. It normalizes risk by the number of legs.

## 0.2.44 - 2026-12-12

- Show the win rate of each symbol in the cost table. It uses the stored wins, losses and legs.

## 0.2.43 - 2026-12-12

- Show the best net result per leg at the end of the cost table.

## 0.2.42 - 2026-12-12

- feat: show the net result of each symbol for each leg

## 0.2.41 - 2026-12-12

- The walk-forward panel warns when a symbol breaks its prior worst window.
  It compares the newest window net with every earlier window for that symbol
  and names the current and prior values. A symbol that was absent from the
  newest window is not counted as zero. A browser test checks the warning.

## 0.2.40 - 2026-12-12

- Fix the frozen build version. The Windows executable reported 0.2.38 because its fallback string was not updated with the package. A test now compares that fallback with `pyproject.toml`, so a release cannot ship the old number again.

## 0.2.39 - 2026-12-12

- The walk-forward panel shows the best and worst symbols by net result, with win rate and leg count. It splits the symbols by rank, so a small report does not list the same symbol twice. A symbol win rate is a win count divided by its legs.

## 0.2.38 - 2026-12-12

- Show the worst drawdown of each symbol in the walk-forward table. Each pair trade splits its net result equally between its two legs, and a flat bar compares the depths. The table stays empty when the report has no trade legs.

## 0.2.37 - 2026-12-12

- Split the walk-forward cost bill by symbol: fees, slippage, funding, total cost and share. Each pair trade gives half of its bill to each leg. The table stays empty when the report has no trade legs, instead of inventing a split.

## 0.2.36 - 2026-12-12

- Show the walk-forward result at 1x and 5x fee and slippage on the same chart, with a Net 5x table column and CSV field. An old report without a cost bill stays empty instead of inventing a number.

## 0.2.35 - 2026-12-12

- The walk-forward panel has a table under the chart: one row per window with OOS dates, net, profit factor, trades and result. The browser test reads the table and its empty state.

## 0.2.34 - 2026-12-11

- Wait for the chart canvas to paint before the browser test reads its pixels; no gate changes.
- Export the walk-forward windows as CSV: window, in-sample, out-of-sample, net, profit factor and trades.
- Read the in-sample dates and the profit factor from the saved report; quote commas and quotes in the file.

## 0.2.30 - 2026-12-11

- Make the browser harness report ready before the first animation frame, so the empty state is testable too.

## 0.2.29 - 2026-12-11

- Test the walk-forward panel in a real headless browser: bars, running total and the empty state.
- Move the panel into `web/walkforward.js`, so the chart data and its test have one owner.

## 0.2.28 - 2026-12-11

- Add the walk-forward panel: one OOS net bar per saved window and a clear empty state.
- Read the newest saved study through `/api/walkforward`; never invent a window.

## 0.2.27 - 2026-12-11

- A basis row with a zero, NaN or infinite reference close is dropped. The chart keeps time and value aligned, and the API no longer returns invalid JSON.

## 0.2.26 - 2026-12-11

- A non-finite close is returned as null. One bad lake row no longer breaks `/api/series` with a 500.

## 0.2.25 - 2026-12-11

- `pares backfill --markets` rejects an empty list instead of doing nothing.

## 0.2.24 - 2026-12-11

- A duplicate timestamp in either venue frame now fails the pair comparison.
  Before, the merge could emit more rows than either side held, push the
  aligned ratio over 1 and let a pair with a missing bar look fully covered.
- Added a regression test for the duplicated frame.

## 0.2.23 - 2026-12-11

- Show the maker line in the dashboard footer and the CLI help.
- Use flat dashboard surfaces without shadows.

## 0.2.22 - 2026-12-11

- The cost report now covers the near-zero, 3x and 5x levels. The paper result
  stays negative at every level, so nothing is promoted.
- The walk-forward now runs the data-quality gate before any screen. It checks
  each series and the requested window, writes the report to `data/quality/`,
  and exits 1 when a series is short, gapped, duplicated or has no funding.
- A per-pair realized drawdown limit blocks a pair for the rest of the window
  after it loses its configured budget. The portfolio drawdown kill still runs.
- A BTC regime gate blocks a window when BTC is down more than 20% over 30 days.
  It uses only in-sample daily closes.
- Added an English strategy review with the current data audit and the honest
  OOS verdict: no edge after costs.

## 0.2.21 - 2026-12-09

- `serve --host` now takes a bare address. A URL, a scheme or `host:port`
  exits 2 and says to use `--port`, instead of printing a doubled URL or
  sending the user to `--allow-remote` for a loopback address.
- A public host that includes its own port is accepted.

## 0.2.20 - 2026-12-09

- Ships the zero-port rejection and the console check that prints the live
  series count and source.
- `backfill --max-symbols 0` was a silent no-op and a negative limit downloaded
  almost every symbol. A non-positive limit is now a usage error.

## 0.2.19 - 2026-12-09

- The screen universe summary prints in English (`included`, `listed ≥`)
  instead of Spanish.

## 0.2.18 - 2026-12-09

- An unsupported `--timeframe` is a usage error with the allowed list, not a
  rich traceback. `pares backfill --timeframe zero` exited 1 and printed the
  stack; it now exits 2.

## 0.2.17 - 2026-12-09

- A zero-length window is now a usage error. `screen --days 0`,
  `stability --days 0` and `walkforward --is-days 0` used to fall back to the
  configured length through `value or default`, so the run measured a window
  the caller never asked for.

## 0.2.16 - 2026-12-09

- Reject an unknown `--venue` in `backfill` with a usage error instead of a
  stack trace, using the same venue list as `instruments`.

## 0.2.14 - 2026-12-09

- Print the trial inventory and the quality report line in English; the
  Markdown report and the CLI table no longer mix Spanish headings.
- Keep reading the old Spanish report label in archived run logs.
- Teach the English gate the words this pass missed.

## 0.2.13 - 2026-12-08

- Keep `--allow-remote --host 0.0.0.0` usable: a wildcard bind accepts IP-literal Hosts and still rejects domain names.
- Pass the allowed host into `create_app` instead of reading process-global state, and reject a malformed Host with 403.

## 0.2.12 - 2026-12-08

- Reject a dashboard Host header that is neither loopback nor the address the operator bound, closing the DNS-rebinding path into the unauthenticated panel.

## 0.2.11 - 2026-12-08

- Draw the header mesh once and redraw the correlation graph only when its data or pointer changes, instead of repainting both canvases 60 times a second while idle.

## 0.2.10 - 2026-12-08

- Read the missing-data count and the empty candle window as sentences.

## 0.2.9 - 2026-12-08

- Replace the empty dashboard chrome with a readable data state and a retry.
- Keep the coverage, report and chart empty states honest.
- Fix the rail footer to show the venue, no-data and failed counts.

## 0.2.8 - 2026-12-08

- Translate the remaining CLI output and report labels to English.
- Keep the English gate on the CLI and report sources.


## Unreleased

- The coverage gate checks line (71%) and branch (52%) coverage separately.

## 0.2.7 - 2026-12-07

- The Windows zip carries `web/` and `config.default/`, and a packaged build
  uses the default when no `config/` exists. A fresh download can run
  `pares.exe serve` without a repository checkout, while an existing config is
  never overwritten.
- The release test now extracts the zip into an empty folder and checks the
  dashboard there, and the bare exe is no longer published on its own.

## 0.2.6 - 2026-12-06

- Finish the English CLI text and generated stability report.
- Every entry point accepts `--version` and prints the packaged version.

## 0.2.5 - 2026-12-06

- Make the carry CLI English and print the version from the installed package.
- Keep the English refusal path and bind errors readable in narrow terminals.

## 0.2.4 - 2026-12-06

- Keep the dashboard on loopback and report a bind refusal without a traceback.
- Reject non-finite prices and funding, duplicate marks and settlements, a
  manifest that names other data, and a slippage floor above its cap.
- Pin the action set and check workflow hygiene in CI.

## 0.2.3 - 2026-12-06

- Read the package version from installed metadata when the package is not on
  the source path.

## 0.2.2 - 2026-12-06

- Package the dashboard from the repository root, normalize evidence paths on
  Windows and prove the packaged health endpoint before publishing.
- Keep the lockfile version in step with `pyproject.toml`.

## 0.2.1 - 2026-12-05

- Move past two audited advisories: pytest 9.0.3 and pyarrow 23.0.1.
- Add a mypy check for the clean domain/manifest subset and a pip-audit step.

## 0.2.0 - 2026-12-05

- A timezone-naive levels index is localized to UTC before the window slice,
  so a CSV/parquet index no longer crashes `slice_window`.
- The CLI median is the true median for an even count, not the upper middle.
- The adjacent Jaccard line comes from one tested helper.
