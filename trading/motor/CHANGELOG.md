# Changelog

## Unreleased — 2026-12-15

- Add a canonical `result_digest` (SHA-256 over data, metrics, stress, robustness, benchmark, gates, verdict and equity; clock, paths, environment and source hash excluded) to every runner result, and print it as `digest` in the normal output.
- Add `runner/run_strategy.py --sample-bars N` (1000 to 120000 bars; requires `--sample`).
- Add `runner/reproduce.py`: runs the sample fixture twice, checks both digests match and compares them with the committed pin `runner/sample_fingerprint.json`. Flags: `--spec`, `--bars`, `--fingerprint`, `--update`, `--no-pin` and `--help`. Exit 1 on a mismatch, 2 on bad usage.
- Add `runner/test_reproduce.py` and wire it into `runner/verify_all.py`, `tools/check_readme_truth.py` and the README flag check.

## 1.0.55 — 2026-12-15

- Sort the runs page by **Net PF · 95% CI**, **t-stat** or **MDD**: the first click puts the best value on top, the second click flips the direction and the third returns the registry order. A run without the metric sinks to the bottom; it never counts as zero. Each header carries `aria-sort` and its button has a focus ring.
- The sort buttons press with one 160 ms transform/opacity step and honour `prefers-reduced-motion`; the active header names its arrow in the accent colour.
- Add `tests/ui/run-sort.test.js` and `runner/test_ui_run_sort.py`.

## 1.0.54 — 2026-12-14

- Add a keyboard shortcut sheet: `?` or the **shortcuts** button opens it, `/` focuses the run search on the runs page, `t` switches light or dark and `Esc` closes a dialog. A field keeps its own keys and an open dialog never stacks a second one.
- Add **copy summary** to the run page: one plain-text block with the run name, strategy, verdict, net PF and its 95% CI, t-stat, drawdown, expectancy, 2× cost and cycle. The button says `copied` or `copy failed`, and a run that is not in the registry says so.
- Fix the theme button label: it names the theme it switches to in lowercase (`light` while dark), matching its title, instead of the capitalised and mismatched text it showed after boot.
- Add `tests/ui/shortcuts.test.js` and `runner/test_ui_shortcuts.py`; the browser test drives the sheet, the `/` focus, the `t` toggle and the real clipboard copy in Chromium.

## 1.0.53 — 2026-12-14

- Split `app/ui/app.js` into 13 modules with one job each: `state.js`, `labels.js`, `views-registry.js`, `views-compare.js`, `views-audit.js`, `views-runner.js`, `runner-card.js`, `runner-cycle.js`, `runner-verify.js`, `modal.js`, `setup-panel.js`, `theme.js` and `wiring.js`. `app.js` keeps the shell, the router and the boot.
- Build the script and style routes from `index.html`: the server answers every `src` and `href` the page asks for. A new module can no longer return 404 and leave the page on its loading skeleton. This also fixes the old 404 for `format.js`, `charts.js`, `overview.js` and `nextstep.js`.
- Add the **UI split** row to **Check my setup**. It counts the scripts the page loaded: `27 modules + app.js`.
- Fix the note action: it opens the **Events** page, not the fallback Summary page. The English gate reads every dashboard module, not only `app.js`, and ignores repository URLs.
- Wrap the card headers and the cycle controls at 360 px. The Runner page no longer scrolls sideways (406 px before) and Compare fits (361 px before).
- Replace the cropped 336x333 strategy capture with a real 360x800 window capture.
- No behaviour change: 18 captures (9 pages at 1440 and 360) match the old monolith in text, element count, tables, rows and cards, except file timestamps. `app/test_ui_modules.py` checks the load order, the owner of every function, the router without views and every hash target.

## 1.0.52 — 2026-12-14

- Add a flat **Update** strip to the dashboard. It shows the installed and latest release, a **Check now** button, a release-notes link and the last check time.
- Check the public GitHub release feed once per page load, cached for six hours in the user cache directory. A network failure, a missing release or a malformed tag reports `unknown`; it never invents a version.
- In a source checkout the only upgrade action is **Copy git pull** plus the release page. The packaged app links to the release page and never replaces its own executable.
- Add `SECURITY.md` and a bug-report issue template.

## 1.0.51 — 2026-12-14

- Split `app/ui/app.js` by responsibility: `format.js`, `charts.js`, `overview.js` and `nextstep.js`. `app.js` keeps the shell, router and wiring. No view changes behaviour.
- Add the **Next step** strip to Overview. It names one action: review the first failed saved cycle gate, add the first run, or keep paper mode. It reads saved data only.
- Replace the cropped 360 capture with a full 360x800 window capture of the page with the card in view.
- Add `app/test_ui_modules.py` and `tests/ui/nextstep.test.js`; keep every existing test green.

## 1.0.50 — 2026-12-14

- Add a flat **One gate away** card to Overview. The large number counts the saved runs that block on exactly one gate, and the card names the closest run and its `fail` or `no data` blockers.
- Keep the three closest runs in a text table with a caption and header cells. A missing gate is not a pass.
- Add a **One gate away** row to **Check my setup**. The next step names the first blocker when a run is one gate away.
- Add a real 360 px capture and make the browser test fail on horizontal scroll or a card outside the viewport.

## 1.0.49 — 2026-12-14

- Add a flat **Strategy readiness** card to Overview. It counts the strategies with at least one saved run that clears every gate, lists each strategy with its clear, blind and fail counts, and keeps a text table.
- Add a **Strategy readiness** row to **Check my setup**. When no strategy has a clear run, the next step says to keep the registry as raw evidence.
- Enlarge the lead number and stack the strategy rows at 360 px. No gradient and no shadow.
- Keep the paper-only lock and the dash for missing data.

## 1.0.48 — 2026-12-14

- Add a flat **Paper readiness** card to Overview. It counts saved runs that clear every gate and runs with a blind gate. A missing gate is not a pass.
- List the latest runs with their pass and no-data counts. Keep the same numbers in a text table and use tabular numerals.
- Add a **Paper only** row to **Check my setup**. The card and the row do not add an order path.
- Keep the 360 px page free of horizontal scroll.

## 1.0.47 — 2026-12-14

- Add a flat **Gate coverage** card to Overview. It counts pass, fail and no data for the twelve saved gates. A gate with no result is gray `NO DATA`, not a pass.
- Put gates with a blind spot first. Repeat every count in a text table.
- Add a **Gate data** row to **Check my setup** and name the selection cycle when a gate has no data.
- Add a header eyebrow and a ruled title block. Use larger type and wider spacing. The loading state is a flat skeleton. Add a skip link, `aria-current` on the active tab and a two-column actions grid at narrow widths.
- Keep the 360 px page free of horizontal scroll.

## 1.0.46 — 2026-12-14

- Add a flat **Shape** column to the Runs table and to each strategy run table. Every line is the change from the first saved equity point. Lines in one table share one scale.
- Make each run row a keyboard stop. Enter or Space opens it.
- Add a **Storage** row to **Check my setup**. It writes and removes a temporary file in the database folder.

## 1.0.45 — 2026-12-14

- Add a flat **Month spread** card to Overview. It pools month-over-month returns from every saved run with at least two positive equity points.
- Report the pooled median, the share of positive months, the best and worst month, and a text table per run.
