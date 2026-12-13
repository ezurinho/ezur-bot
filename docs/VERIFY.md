# Verify ezur bot

Start `ezur.exe` and open the dashboard at `http://127.0.0.1:8765`.

## Check my setup

1. Open **Setup Check** in the sidebar.
2. The page must show installed version, new release, account and browser, missing data, last error and last update.
3. A ready paper setup says `Browser connected. Paper engine. No broker account is used.`
4. The header badge counts the passing checks, for example `6/6 checks pass`. A failed line makes it amber.
5. If it says `Check the local server and the browser link`, reload the page and start the engine.
6. Press **Copy report**. The status must say `Report copied. It contains saved state only.` Paste it in a text editor: each line starts with `PASS` or `CHECK`.
7. Press **Check again**. The button must say `Checking…` while it works and the status must end with `Release check is current.` or a clear failure cause.
8. Stop the engine for 20 seconds. The state line changes to `Not updated for more than 15s` and turns amber.
9. The page is read-only. It does not place an order.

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

The one real-account step: none for paper. Run `python run.py --profile profiles/demo`, wait for the first state, and confirm the Setup Check shows `Paper engine`. Do not connect a live account.
