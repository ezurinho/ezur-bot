# Changelog

## 1.0.48 - 2026-12-14

- Add a flat **Update** strip to the dashboard. It shows the installed and latest release, a **Check now** button, a release-notes link and the last check time.
- Check the public GitHub release feed once per page load, cached for six hours in the user cache directory. A network failure, a missing release or a malformed tag reports `unknown`; it never invents a version.
- In a source checkout the only upgrade action is **Copy git pull** plus the release page. The packaged app links to the release page and never replaces its own executable.
- Add `SECURITY.md` and a bug-report issue template.

## 1.0.47 - 2026-12-14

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
