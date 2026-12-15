# Verify this build

1. Start `MotorIA-Registry.exe`.
2. Open `http://127.0.0.1:8787`.
3. Press **Check my setup** in the top bar.
4. The screen must show the installed release, newer release, browser, registry, paper only, storage, what is missing and the last error. If the release feed is offline, `Newer release` must say `not checked`; it must not show a made-up number.
5. `Browser: connected` and a run count mean the local page reads the registry.
6. `Storage: writable` means the server wrote a temporary file in the database folder and removed it. `Storage: read-only` names the folder problem in **Next step**.
7. If `Registry: not loaded`, the server is not serving `/api/state`; open the page from the running exe.

## One gate away (1.0.50)

1. Open **Overview**.
2. Find **One gate away** below **Strategy readiness**. The large number counts the saved runs that block on exactly one gate.
3. The card names the closest run and its blockers. A blocker says `fail` or `no data`. A missing gate is not a pass.
4. Open **Closest runs, in text** and check the table has the same runs, a caption and header cells.
5. At 360 px the page must not scroll sideways and the card must stay inside the viewport.

The screenshot `docs/screenshots/one-gate-away-360x800.png` shows the card at 360 px. The test `tests/ui/paper.test.js` calls the shipped script and checks the closest run, the one-gate count, the blocker words, the text table, the flat markup and the empty state. `app/test_doctor.py` checks the **One gate away** row and its next step. `app/test_coverage_browser.py` serves four fixture runs in Chromium, checks the card at 1440 and 360 px, and fails when the page scrolls sideways or the card leaves the 360 px viewport.

## Strategy readiness (1.0.49)

1. Open **Overview**.
2. Find **Strategy readiness** below **Paper readiness**. The large number is the count of strategies with at least one saved run that clears every gate.
3. Each row names the strategy, its saved run count and `N of M clear`. The state is a word: `has a clear run`, `blind gate` or `fails a gate`. A strategy with no clear run is not ready.
4. Open **Strategies, in text** and check the table has the same counts, a caption and header cells.
5. At 360 px the page must not scroll sideways. The strategy rows stack.

The screenshot `docs/screenshots/strategy-360x800.png` shows the card at 360 px. The tests `app/test_paper_map.py` and `tests/ui/paper.test.js` call the shipped script. They check the group counts, the sort order, the empty state and the flat markup. `python3 -m unittest app.test_doctor` checks the new **Strategy readiness** row and its next step. `app/test_coverage_browser.py` checks the card in Chromium at 1440 and 360 px; the screenshots `registry-1440x900.png` and `registry-360x800.png` come from that fixture.

## Paper readiness (1.0.48)

1. Open **Overview**.
2. Find **Paper readiness**. The large count is the number of saved runs that clear all twelve gates. It is 0 when no run clears every gate; that is a result, not a loading error.
3. The facts are **Saved runs**, **Runs with a blind gate** and **Runs that fail a gate**. A run with any missing gate is blind, not clear.
4. Each row in **Latest runs** has the run label, its strategy and date, the pass count and a text state. A missing date is a dash, not a zero.
5. Open **Latest runs, in text** and check the table has the same counts. The table has a caption and header cells.
6. At 360 px the page must not scroll sideways. The details table stays inside its own wrapper.

The tests `app/test_paper_map.py` and `tests/ui/paper.test.js` call the shipped script. They check a missing gate, a clear run, a fail run, the empty state and 20,000 saved runs. `app/test_coverage_browser.py` checks the card in Chromium at 1440 and 360 px. The screenshots `registry-1440x900.png` and `registry-360x800.png` come from that fixture.

## Gate coverage (1.0.47)

1. Open **Overview**.
2. Find the **Gate coverage** card. It has one row for each of the twelve saved gates.
3. A green row passed. A red row failed. A gray `NO DATA` row has no result for that gate. Gray is not a pass.
4. The card puts the gates with a blind spot first. Press **Gate coverage, in text** to read the same counts in a table.
5. At 360 px wide the page must not scroll sideways. Each row stays readable.

The test `app/test_coverage_browser.py` serves three fixture runs in Chromium. It checks the twelve rows, the `NO DATA` label and its screen-reader text, the text table, and the 360 px layout. The screenshot `docs/screenshots/registry-360x800.png` comes from that fixture at 360x800.

The check reads the local registry and asks the GitHub release feed for the latest tag with a 2.5 second timeout. This repo is private, so set `GH_TOKEN` with read access before starting the exe if you want the newer-release row. Without it, the row says `not checked` and names the missing token. It does not run a backtest and does not change a run. The feed result is cached for ten minutes.

The one step that needs your files: download the BTC 5m cache with `python research/load_data.py` before a full check. The quick check does not need it.

## What round 55 did not test

- The Windows `.exe` was not started on this Linux machine. The `windows-release` workflow builds it and runs the smoke checks on `windows-latest`.
- The paper card was tested with the fixture registry in Chromium. No new market backtest ran in this round; the card reads saved runs.
- The release feed was checked with the missing-token and offline paths, not with a live private token.

## What this round did not test

- The Windows `.exe` was not started on this Linux machine. The release workflow builds it and runs `--help`, `--version`, `/api/health` and the first page on `windows-latest`; read the workflow log before you install it.
- No real market backtest ran in this round. The checked runs are the saved registry and a seeded fixture.
- The release feed was checked with the missing-token and offline paths, not against the private repository with a live token.

## Runs sparklines

1. Open **Runs**.
2. Every run with at least two saved equity points has a line in the **Shape** column. A run without a curve shows a dash.
3. The lines in one table share one scale and the dashed zero line. A run that ends above its first point is green; a run that ends below it is red.
4. The text beside the line is the change from that run's first equity point, in percent.
5. Focus a row with Tab and press Enter. The run detail must open. Space must do the same.
6. At 390 px wide the page must not scroll sideways. The percentage is hidden; the line stays.

The test `app/test_sparkline_browser.py` starts a local server with three saved runs and checks this path in Chromium. The unit test `tests/ui/sparkline.test.js` checks the shared domain, the missing curve and the accessible name. The screenshot `docs/screenshots/runs-sparkline-1440x900.png` comes from that fixture at 1440x900; it shows the Shape column and the `made by ezur` line.

## Round 55 checks

Run from a source checkout on Linux with Python 3.12 and Node 22:

- `python3 app/test_paper_map.py` -> the shipped paper test and the page wiring pass.
- `node tests/ui/paper.test.js` -> the saved-run, empty, table and 20k speed checks pass.
- `python3 -m unittest app.test_doctor` -> the new **Paper only** row and next step pass.
- `python3 app/test_coverage_browser.py` -> 1 test OK in Chromium at 1440 and 360 px; the screenshots are refreshed.
- `python3 runner/verify_all.py --quick` -> the app, data, UI and docs checks pass; the registry check is skipped with `--quick`.
- `python3 tools/check_readme_truth.py` -> the README flags and commands match, version current.
- `python3 tools/check_english.py` -> clean.

## Round 54 checks

Run from a source checkout on Linux with Python 3.12 and Node 22:

- `python3 runner/verify_all.py --quick` -> the app, data, UI and docs checks pass; the registry check is skipped with `--quick`.
- `python3 app/test_coverage_browser.py` -> 1 test OK in Chromium at 1440 and 360 px.
- `python3 tools/check_readme_truth.py` -> the README flags and commands match, version current.
- `python3 tools/check_english.py` -> clean.
- `python3 -m unittest app.test_doctor app.test_server app.test_coverage_map` -> OK.

The Windows `.exe` is built by `.github/workflows/windows-release.yml` on `windows-latest`. It runs `--help`, `--version`, `/api/health`, the first page and the read-only database fallback. This Linux machine does not start the `.exe`.

## Round 53 checks

Run from a source checkout on Linux with Python 3.12 and Node 22:

- `python3 runner/verify_all.py --quick` -> 4 of 5 checks pass, the registry check is skipped with `--quick`.
- `python3 tools/check_english.py` -> 4 files clean.
- `python3 tools/check_readme_truth.py` -> 15 README flags and 3 commands match, version current.
- `node tests/ui/sparkline.test.js` -> 28 checks pass.
- `node tests/ui/family-picks.test.js` -> pass, 20,000 runs grouped in 10.6 ms.
- `python3 -m unittest app.test_doctor app.test_server` -> OK.
- `PLAYWRIGHT_BROWSERS_PATH=/home/ezur/.cache/ms-playwright python3 app/test_sparkline_browser.py` -> 1 test OK in Chromium.
- `python3 runner/test_ui_sparkline.py` -> 1 test OK.

Open **Overview** after the setup check. The `Why runs fail` card must show one bar for each gate with `pass === false`. A gate with `null` is missing data and has no bar.

The `Risk map` card must show one dot per saved run with both a net PF and a max drawdown. The dashed line is PF 1.00. A run with a missing number must not be drawn. The summary must count the runs above 1.00 and the worst drawdown.

The `Month spread` card must pool month-over-month returns from every saved run with at least two positive equity points. It shows six fixed bins from `≤ -10%` to `≥ 10%`, the count above each bar, the pooled median, the share of positive months, and a text table per run. A run with one point is not drawn. An empty registry says it has no curve; it must not draw a fake bar.

The `Underwater time` card must show one bar for each saved run with at least two monthly equity points. The bar length is the number of months below the prior high; the label is that length and the depth. A run that recovered stays blue; a run still under the prior high stays red. The summary shows runs mapped, longest episode, still under and deepest episode. An empty registry says it has no runs; it must not draw a fake bar.

## Next step (1.0.51)

1. Open **Overview**.
2. Read the **Next step** strip above the cycle band.
3. A saved cycle gate with `pass: false` gives `Review <gate>.` and the count
   of failed gates.
4. With no failed cycle gate and no saved run, it says `Add the first saved run.`
5. With saved runs and no failed gate, it says `All saved cycle gates pass.` and
   counts the runs.
6. The strip is a status region. The colours are words first. At 360 px it
   wraps and the page does not scroll sideways.

The test `tests/ui/nextstep.test.js` covers the three states and the gate
label. `app/test_ui_modules.py` checks the script order and the split.

## Dashboard modules (1.0.53)

1. Start `MotorIA-Registry.exe` and open `http://127.0.0.1:8787`.
2. Press **Check my setup**. The first rows must include `UI split: 27 modules
   + app.js`. The row counts the scripts the page loaded, so a page that
   skipped a module cannot show the full count.
3. Open the browser console. There must be no `404` for a `.js` file and no
   `ReferenceError`.
4. Open **Runner** and **Compare** at 360 px. Neither page scrolls sideways.
   A long artifact path wraps inside its card header.
5. Press **Add note**, write one line, save it. The page must open **Events**
   with the new note at the top. A hash the page does not know falls back to
   Summary, so this step catches a broken link.

`app/ui/app.js` keeps the shell, the router and the boot. The 13 modules are
`state.js`, `labels.js`, `views-registry.js`, `views-compare.js`,
`views-audit.js`, `views-runner.js`, `runner-card.js`, `runner-cycle.js`,
`runner-verify.js`, `modal.js`, `setup-panel.js`, `theme.js` and `wiring.js`.
The scripts load in this order: `format.js`, `state.js`, `labels.js`, the
chart and card modules, the views and runner modules, `modal.js`,
`setup-panel.js`, `theme.js`, `wiring.js`, then `app.js`.

`python3 -m unittest app.test_ui_modules` checks that every script is listed
once, that each module owns its functions, that `app.js` keeps no view and
that every `#/` target has a page. `python3 tools/check_english.py` reads every
dashboard module. During the round, 18 real page captures (9 pages at 1440 and
360) were compared with the old monolith: the text, element count, tables,
rows and cards matched, except file timestamps. The captures are in
`docs/screenshots/`; `strategy-360x800.png` is a full 360x800 window, not a
crop.

The old 1.0.51 split left four modules without a server route. This check
starts with a page that answers every script, so a missing route fails here.

## Shortcuts and copy summary (1.0.54)

1. Open the dashboard. Press `?`: the **Keyboard shortcuts** sheet lists `?`, `/`, `t`, `Enter` and `Esc`.
   Press `Esc`: the sheet closes and the focus returns to where it was.
2. Press `/`: the page opens **Runs** and focuses the search field. Type `?` there:
   the character goes into the field and no sheet opens.
3. Press `t`: the theme switches to light; press `t` again: back to dark.
4. Open one run. Press **copy summary**: the button says `copied` and the clipboard
   holds the run name, strategy, verdict, net PF with its 95% CI, t-stat, drawdown,
   expectancy, 2× cost and cycle. A run id that is not in the registry shows a banner,
   not a silent click.
5. The **shortcuts** button in the page actions opens the same sheet as `?`.

`tests/ui/shortcuts.test.js` checks that the sheet lists only keys that
`wiring.js` handles, that a field keeps its own keys, that an open dialog never
stacks a second one, and runs `runSummaryText` with the real formatters,
including a run without a CI or a bar. `runner/test_ui_shortcuts.py` runs that
test inside `runner/verify_all.py`. `app/test_runs_export_browser.py` drives the
sheet, the `/` focus, the `t` toggle and the real clipboard copy in Chromium.

## Sortable runs (1.0.55)

1. Open **Runs**. Click **Net PF · 95% CI**: the best net PF moves to the top
   and the header shows `↓` with `aria-sort="descending"`.
2. Click it again: the worst run moves to the top and the arrow is `↑`. Click a
   third time: the registry order returns and the arrow clears.
3. Repeat with **t-stat** and **MDD**. A run with no value for the column stays at
   the bottom in both directions.
4. With the OS reduced-motion setting on, the header keeps its focus ring and
   colour but does not move.

`tests/ui/run-sort.test.js` checks the metric map, the null guard, the direction
flip, `aria-sort`, the 160 ms transform/opacity motion and the reduced-motion
guard. `runner/test_ui_run_sort.py` runs it inside `runner/verify_all.py`.
