# Verify ezur bot

Start `ezur.exe` and open the dashboard at `http://127.0.0.1:8765`.

## Check my setup

1. Open **Setup Check** in the sidebar.
2. The page must show installed version, new release, account and browser, missing data, last error and last update.
3. A ready paper setup says `Browser connected. Paper engine. No broker account is used.`
4. If it says `Check the local server and the browser link`, reload the page and start the engine.
5. The page is read-only. It does not place an order.
6. Stop the engine for 20 seconds. The state line changes to `Not updated for more than 15s` and turns amber.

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
