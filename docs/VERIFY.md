# Verify ezur bot

Start `ezur.exe` and open the dashboard at `http://127.0.0.1:8765`.

## This round

Tested on 2026-12-14 on Linux with Python 3.12.3 and Node 22:

- `python3 -m pytest -q --cov=server --cov-fail-under=85`: 1437 passed, 2 skipped, coverage 89.97% (gate 85%).
- `python3 -m ruff check server tests research_engine installer run.py scripts`: pass.
- `python3 tools/check_english.py`: pass.
- `cd frontend && npm run build`: pass.
- `npm test`: 409 tests in 65 files pass.
- `npm audit --omit=dev --audit-level=high`: 0 vulnerabilities.
- `python3 desktop.py --self-test`: pass. The launcher started the server, read `/api/health`, `/api/status` and the dashboard HTML.
- `python3 -m pytest tests/test_ui_browser.py -o addopts="" -q`: 3 tests pass. The real Chromium walk opened Start, the risk budget, the session clock, the open risk guard, the 360 px layout, the tabs and the daily report download.
- The 360 px capture `docs/screenshots/ezur-bot-360x800.png` comes from that walk. It checks that the guard stays inside its card and that the page has no sideways scroll.

Not tested here: a signed Windows build, the real WebView2 window on a Windows desktop, and a real broker account. The app is paper only. The Windows workflow runs `ezur.exe --self-test` and the window smoke test on `windows-latest`; this Linux machine cannot run that binary. The 00:00 UTC reset follows the engine day; a signed-in broker clock is not tested because the app has no broker path.

## Check my setup

1. Open **Setup Check** in the sidebar.
2. The page must show installed version, new release, account and browser, missing data, last error, last update, and four file lines: app files, profile file, paper database, data folder.
3. A ready paper setup says `Browser connected. Paper engine. No broker account is used.`
4. The header badge counts the passing checks, for example `13/13 checks pass`. A failed line makes it amber.
5. If it says `Check the local server and the browser link`, reload the page and start the engine.
6. Press **Copy report**. The status must say `Report copied. It contains saved state only.` Paste it in a text editor: each line starts with `PASS` or `CHECK`.
7. Press **Check again**. The button must say `Checking…` while it works and the status must end with `Release and file checks are current.` or a clear failure cause.
8. Stop the engine for 20 seconds. The state line changes to `Not updated for more than 15s` and turns amber.
9. The page is read-only. It does not place an order and it does not write a probe file.
10. The file lines name real values: the database line counts saved paper trades and the data-folder line gives free space. A failure names the path and the next step.
11. The page ends with **Risk budget** and **Session clock**. The risk line reads the same loss and trade figures as Start. A blocked budget is amber. No limit says so and does not block the page.
12. The Open risk line reads the same money, equity share and budget share as the Start card. `Above the profile risk` is amber; a missing value fails the line.
13. The Session clock line reads the same reset and open-position figures as the Start card. A fresh state passes; a stale state is carried by the Last update line.

## Loss runway (0.1.72)

1. Open **Start** with a paper snapshot that has `daily_loss_limit` 500, `risk_per_trade_pct` 1, equity 25000 and a day loss of 80.
2. The **Risk budget** card shows a strip under the headline: the large number `1`, the words `full-risk loss fits today` and `Each loss risks 250 at 1% of equity.`
3. The count is a floor. With 420 left, one loss of 250 fits; the second does not.
4. With a day loss of 450 the room is 50. The strip says `Less than one full-risk loss fits today.` and shows `0`.
5. Remove `risk_per_trade_pct` from the snapshot. The strip disappears. It does not print a zero.
6. Reach the loss limit. The card says `Blocked` and hides the strip.
7. Open **Check my setup**. The **Risk budget** line ends with the same runway sentence, and the page still has 13 checks.
8. At 360 px the strip wraps inside the card and the page does not scroll sideways.

The unit and render tests are `frontend/src/__tests__/risk-budget.test.ts` and `risk-budget.test.tsx`. The doctor text is checked in `frontend/src/__tests__/setup-check-page.test.tsx`. The 360 px walk is `tests/test_ui_browser.py`.

## Open risk (0.1.71)

1. Open **Start** with an open paper position. The **Open position** card ends with **Open risk**.
2. The big number is the money up to the stop. The line names its share of equity and its share of today's loss budget, for example `250 at risk · 1% of equity · 50% of today's loss budget`.
3. The flat 4 px meter is the share of the daily loss budget. The words carry the state: `Below the profile risk`, `Aligned with the profile` or `Above the profile risk`.
4. Above 110% of `risk_per_trade_pct` the state is `Above` and the line is amber or red. Between 50% and 110% it is `Aligned`. Below 50% it is `Below`.
5. With no open position, the card says `No money at risk` and names what the next trade can risk from equity and `risk_per_trade_pct`. It draws no meter.
6. A missing `open_risk` says `Open risk is not known`; it does not print a zero.
7. Use a screen reader. The meter is a progress bar with a text value such as `50 percent of today's loss budget at risk.`
8. Open **Check my setup**. The **Open risk** line must show the same numbers. A mismatch is a bug.
9. At 360 px the guard stays inside the card and the page does not scroll sideways.

The unit and render tests are `frontend/src/__tests__/risk-guard.test.tsx`. The page test is `frontend/src/__tests__/setup-check-page.test.tsx`. The 360 px check is in `tests/test_ui_browser.py`.

## Risk budget

1. Open **Start** with a paper snapshot that has a daily loss limit of 500 and a daily trade cap of 8.
2. The card sits below the headline and above the result tape. It shows `500 left to lose today`, the loss meter `0 of 500 used` and the trade meter `3 of 8 used`.
3. With a daily loss of 80, the loss meter reads `80 of 500 used` and `420 left`. The bar is 16% full.
4. At a loss of 500 the state says `Blocked` and `Daily loss limit reached.`. The trades meter at 8 of 8 also says `Blocked`.
5. Turn on a screen reader. Both meters read as progress bars with a text value. The state is also a word: `Room left`, `Blocked` or `Not set`.
6. With no limit in the snapshot, the card says `No risk budget is set.` and draws no bar. It does not show a fake zero.
7. Open **Check my setup**. The last line reads the same figures. A blocked budget is amber.

## Session clock

1. Open **Start**. The **Session clock** sits beside the risk budget at wide widths and below it at 360 px.
2. It says `Risk day resets in ...` and shows `00:00 UTC` plus the same time in local time. The engine day is UTC; this is not a local-midnight countdown.
3. The solid day bar fills through the UTC day. It is decorative; the words carry the value.
4. A flat account says `No open position` and does not show a made-up age.
5. Open a paper position and wait. The card shows the side, the symbol, the age and the same six holding-time bands as Statistics. A boundary trade uses the band it has reached: 60 minutes is `1h to 4h`.
6. Stop the engine and wait more than 15 seconds. The badge turns to `State old` and the line says `not updated for more than 15s`.
7. Use a screen reader. The card is one `timer`; it does not announce every tick. The state, countdown and position are also plain text.
8. The **Check my setup** line reads the same reset, state and position. A mismatch is a bug.

## Start page at 360 px

1. Set the browser to 360 by 800 and open **Start**.
2. The session line and the headline wrap inside the card. The risk budget, the session clock and the three cards fit.
3. The page has no sideways scroll. The meters and the clock stack in one column.
4. The README screenshots at 1440 by 900 and 360 by 800 show the same layout.

## Time in trade

1. Open **Stats**, then **Time in trade**.
2. The page shows six fixed bands: `Under 15m`, `15m to 1h`, `1h to 4h`, `4h to 12h`, `12h to 1d` and `Over 1 day`.
3. Each row shows the number of closed trades, the win rate and the net result. A row with no trade is not drawn as a result.
4. A trade at a boundary belongs to the band it closes: a 60 minute trade stays in `15m to 1h`.
5. The `Strongest net result` card waits for five trades and a positive net result. With less it says `No band has 5 trades and a positive net result yet`.
6. Turn on a screen reader. The chart is skipped and the table below it reads every band with count, win rate, net result and expectancy.
7. Tab to **Copy report** and **Check again** on Setup Check. Both keep a visible focus outline.
8. If the warning above says a trade closed before it opened, that trade is not in any band. It stays counted in the warning.

## Win rate by hour

1. Open Stats.
2. Find `Win rate by hour`.
3. Each bar is an hour with closed paper trades. The number is the win rate and the count.
4. An hour with no closed trade is absent, not a zero.
5. The best-hour line appears only when an hour has at least three closed trades. With fewer, the card says so and names no hour.
6. The header shows how many of the 24 hours have closes and the total closed trades. With no data the card says `No closed trades by hour yet.`

## Drawdown recovery

1. Open **Stats**, then **Performance**.
2. Find **Drawdown recovery** below the R distribution and concentration cards.
3. The factor is the net result divided by the deepest drawdown. A factor under 1 means the deepest fall is larger than the net result so far.
4. The card shows the deepest drawdown in money and percent, plus the longest time underwater. Time is separate and does not change the factor.
5. Each bar is one dip from a running peak. `closed` means the equity reached that peak again. `open` means it has not.
6. With no drawdown the card says `No drawdown in this record.` and shows `—` for the factor.
7. The baseline line says whether it used the initial capital or the first loaded close.

## Session clock

1. Open **Stats**, then **Clock**.
2. The grid has seven rows, Monday to Sunday, and 24 columns, `00` to `23`.
3. A cell with a closed paper trade is filled. An empty slot is not a zero.
4. A slot with five trades or more has a stronger inner line. Hover a cell to read its day, hour, trades, net result and win rate.
5. The best and worst cards name a slot only with five trades and the matching sign. With fewer, the card says `no slot with 5 trades`.
6. The line under the cards states the timezone. Hours use the session clock, not the browser clock.
7. The visual grid is hidden from screen readers. The table below it reads every occupied slot with day, hour, trades, win rate, net result and expectancy R.
8. With no closed trade the card says `No closed trade by weekday and hour yet.`

## Record halves

1. Open **Statistics**, then **Summary**.
2. **Record halves** sits below the evidence card. It splits the latest 500 measured closes by close time: the older half on top, the newer half below.
3. Each row shows trades, the date range, win rate and the net result. The bars start at zero and share one scale.
4. With fewer than eight measured closes the card says the split is noise. It does not call the result stable.
5. A sign flip between the halves says `Do not treat the result as stable.` Two positive halves report the share the second half keeps of the first.
6. Turn on a screen reader. The visual bars are skipped and the table reads both halves with from, to, closes, wins, losses, win rate and net result.
7. A close without `pnl_net` or without a close time stays out and is counted in the note. It is not a zero.

## Result tape

1. Open **Start**.
2. The tape sits between the headline and the three cards.
3. Each mark is one measured close, oldest on the left. A plus is a win, a minus is a loss and a dot is flat.
4. The sentence below the strip gives the number of closes, wins, losses, the current streak and the net result.
5. A close without `pnl_net` stays out of the tape. It is not counted as a tie.
6. Tab through the page. Each mark is a list item with a screen-reader label; colour is not the only signal.

## Saved statistics

1. Open **Stats** and press **Refresh** twice.
2. The figures do not change between reads. The second read uses the engine cache.
3. Close a paper trade, then open Stats again. The count and the curve include the new close: a close clears the cache.

The one real-account step: none for paper. Run `python run.py --profile profiles/demo`, wait for the first state, and confirm the Setup Check shows `Paper engine`. Do not connect a live account.

## Loss ladder (0.1.73)

1. Open **Start** with a paper snapshot that has `daily_loss_limit` 500,
   `risk_per_trade_pct` 1, equity 25000 and a day loss of 80.
2. Under the **Risk budget** headline, read the **loss ladder**.

Pass: step `1 loss` says `170 left`; steps `2 losses` and `3 losses` say
`blocked`. The strip is three flat cells with one-pixel rules.
3. Use a screen reader on the ladder.

Pass: it reads as a list named `Room after full-risk losses: loss 1: 170
left. loss 2: blocked. loss 3: blocked.`
4. Remove `risk_per_trade_pct` from the snapshot.

Pass: the runway and the ladder both disappear. They do not print a zero.
5. Reach the day loss limit.

Pass: the card says `Blocked` and the ladder is hidden.
6. Open **Check my setup**.

Pass: the **Risk budget** line ends with `170 left after one full-risk loss.`
and the page still has 13 checks.
7. Set the browser width to 360 px.

Pass: the three cells stay in one row, the numbers fit, and the page does not
scroll sideways. The Chromium walk covers this path.

## Round 59 (0.1.74)

Tested on 2026-12-15 with Python 3.14 on Windows:

- `python -m pytest -q`: full backend suite pass (exit 0).
- `python -m pytest tests/test_ui_browser.py -o addopts="" -q`: 3 browser walks pass in headless Chromium, including the new journal insights table, month calendar with day filter, week in review card (copy + `.md` download) and journal export.
- `python -m ruff check server tests research_engine installer run.py scripts`: pass.
- `python tools/check_english.py`, `scripts/check_docs_index.py`, `scripts/check_docs_placeholders.py`, `tools/check_readme_truth.py`: pass (version 0.1.74).
- `cd frontend && npm test`: 519 tests in 84 files pass; `npm run build` passes.
- `python desktop.py --self-test`: pass (health, status, dashboard HTML).

Manual path (headless browser walk mocks `/api/status` and `/api/trades`): open Record
with at least one journaled trade; the insights table lists the tag, trades, win
rate, net, average R and expectancy, and clicking the tag filters the table.
The calendar shows the day result; clicking a day filters the list; the week
card compares this week and last week and downloads `ezur-week-review-YYYY-MM-DD.md`.
`export journal` downloads `ezur-journal.md` with the saved note and tag summary.

## Round 71 (0.2.01)

Tested on 2026-12-18 with Python 3.14 on Windows:

- `python -m PyInstaller installer/ezur.spec --noconfirm --distpath dist_exe --workpath .build/pyi`: built `ezur.exe` (48.7 MB).
- `ISCC.exe installer/ezur.iss`: built `dist_installer/ezur-setup-0.2.01.exe` (50.0 MB).
- Silent install to a temp folder with `dist_installer/ezur-setup-0.2.01.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR=<temp>`: exit 0; `ezur.exe` and `unins000.exe` written; Apps & Features entry `ezur 0.2.01 | 0.2.01 | ezur | <dir> | unins000.exe`; Start Menu `ezur\ezur.lnk` and Desktop shortcut point to the installed exe; the installed `ezur.exe --self-test` exits 0 (health 200, version 0.2.01, paper engine, database created at `%LOCALAPPDATA%\ezur\data\terminal.db`); `unins000.exe /VERYSILENT` removes the exe, the shortcut and the Apps & Features entry and keeps the paper database.
- `python desktop.py --no-window` while another server holds the account lock: exits 0, prints `already_running: true` with the live URL, and does not take the lock (`tests/test_runtime_handoff.py`, real two-process test).
- `python -m pytest tests/test_update_download.py tests/test_runtime_handoff.py tests/test_update_install.py tests/test_update.py tests/test_update_e2e.py`: pass (dropped connection resumes with Range, 200-without-Range rewrites from zero, 500 is retried, a short body raises; the packaged update targets `sys.executable`, not `/app/ezur.exe`).
- `node tools/render_dashboard.mjs`: Simple and Advanced screenshots at 1920x1080, 1440x900 and 390x844; no sideways scroll; the Brain panel is visible in both (`docs/renders/dashboard-advanced-*.png`).

Not tested here: a signed installer, the in-app update swapping a real installed exe while the window is open (its unit tests cover the swap and digest; the silent install/uninstall above covers the installer), and the WebView2 window itself (headless only).

## Round 73 (0.2.05)

Tested on 2026-12-18 with Python 3.14 on Windows. This builds on 0.2.02-0.2.04 (another agent's English installer, `--self-test` smoke lock and handoff wait), which were reviewed and kept.

- Real PC proof of the split book before the fix: live engine (`profiles/okx/terminal.db`) had 3 paper trades, 2W/1L, net +346.68, equity 25,346.68; the old exe book (`%LOCALAPPDATA%\ezur\data\terminal.db`) had 6 trades, 0W/6L, net -139.95 — the numbers in Ezur's capture.
- Adoption: `adopt_shared_profile` snapshotted the live repo book into `%LOCALAPPDATA%\ezur\profiles\okx\terminal.db` (3 trades, +346.68) with its `config.json`; the WAL of the running engine was included.
- Watchdog and engine restarted headless on the new code (old watchdog 24588 and engine 7544 stopped, `pythonw scripts/watchdog.py` started, engine relaunched by the watchdog as pid 31420). `GET /api/health` now returns `storage.db = C:\Users\...\AppData\Local\ezur\profiles\okx\terminal.db`, `version 0.2.05`; `/api/status` shows `running` (paper), equity 25,346.68, day P&L 0.00, 3 closed trades 2W/1L, +346.68 — the same book as Brave.
- Local build: `python -m PyInstaller installer/ezur.spec --noconfirm --distpath dist_exe --workpath .build/pyi`; `ISCC.exe installer/ezur.iss` → `dist_installer/ezur-setup-0.2.05.exe`. Silent install to a temp folder: `INSTALLER OK` (Apps entry `ezur 0.2.05`, Start Menu `ezur.lnk` + `Uninstall ezur.lnk`, `--self-test` exit 0 with the database at `<data>\ezur\profiles\okx\terminal.db`, uninstall keeps the database).
- Real in-place upgrade on this PC: `ezur-setup-0.2.05.exe /VERYSILENT` over the old `%LOCALAPPDATA%\Programs\ezur`; Start Menu `ezur.lnk` + `Uninstall ezur.lnk` (the stale Spanish `Desinstalar ezur.lnk` was removed), Apps & Features entry `ezur 0.2.05 | 0.2.05 | ezur`.
- Handoff with the real installed exe: `ezur.exe --no-window` while the watchdog engine held the shared lock logged `another instance is running at http://127.0.0.1:8765; handing over`, exit 0; one listener on 8765 (pid 31420), no second engine; `terminal.lock.instance.json` sits beside the shared database.
- `desktop.py --updated` wait no longer uses the missing `InstanceLock.try_acquire()`; it probes with `lock_held()` (acquire + release).
- `pytest tests` and `npx vitest run` (609 tests), ruff, `check_english`, `check_readme_truth`, `check_workflow_hygiene`, `check_action_pins`, `node tools/render_dashboard.mjs` (1920x1080, 1440x900, 390x844, Simple and Advanced) were run before the release.

Not tested here: the WebView2 window itself (the handoff path was run with `--no-window`; no visible window was opened), and the in-app update swapping the installed exe while its window is open.

## Round 75 (0.2.10)

- `channel_trend` second filter (RSI / ADX / volume, default off): `server/strategy/channel_trend.py`, `server/strategy/indicators.py` (`rsi`, `adx`), tests in `tests/test_channel_trend.py` (5 new) and `tests/test_indicators.py` (2 new); `config/okx-4h-trend-vol.json` optional preset; real 4h backtest sweep on BTC/ETH/SOL/BNB/XRP in `docs/BACKTEST_REAL.md` (mixed: volume >= 1.0x SMA(20) lifts total net +5 %, BTC 1.72 to 1.80, ETH 2.30 to 2.40, SOL 2.51 to 2.19, BNB 1.34 to 1.36, XRP flat).
- Brain shows the confirmation phase (`confirmation_phase`, sentence `waiting for confirmation (...)`, chip `confirm: ...`), test in `tests/test_brain.py`.
- Record: `by month` chips and `avg hold` (`monthly`, `avgHoldMinutes`), tests in `record-curve.test.ts` and `record-performance.test.tsx`; renders regenerated 1920/1440/390 and viewed.
- English: Strategy block `Starting` (was `Iniciando`); `tests/test_snapshot_contract.py` updated.
- Checks: pytest targeted files, frontend `vitest run` 630/630, `npm run build`, ruff, check_english, check_readme_truth (0.2.10), `node tools/render_dashboard.mjs`.

## Round 74 (0.2.09)

- Record charts: `frontend/src/recordCurve.ts` (equity from zero in close order, UTC daily P/L, win rate, best/worst, drawdown from the peak) with `record-curve.test.ts` (5 tests); `frontend/src/components/RecordPerformance.tsx` with `record-performance.test.tsx` (4 tests: ready, empty, unmeasured, loading); rendered on the Record page (Simple) and History (Advanced) with the Brain panel beside it.
- Auto settings: `AutoPresetStrip` applies the suggested risk preset once on open (`ezur.autoPreset` in localStorage, default on, toggle to turn it off); `start-auto-preset.test.tsx` covers auto and manual modes.
- Update chip: `VersionBadge` re-checks on open, every 10 minutes, and on window focus / tab visible, throttled to one check per minute (`frontend/src/updateSchedule.ts`, `update-schedule.test.ts`); the button only shows for a newer tag.
- English: `scripts/watchdog.py` comments translated.
- Headless renders with a trade fixture for the Record page: `frontend/src/../docs/renders/record-{simple-1920x1080,simple-1440x900,simple-390x844,advanced-1440x900}.png` viewed.
