# Verify this build

1. Start `MotorIA-Registry.exe`.
2. Open `http://127.0.0.1:8787`.
3. Press **Check my setup** in the top bar.
4. The screen must show the installed release, newer release, browser, registry, what is missing and the last error. If the release feed is offline, `Newer release` must say `not checked`; it must not show a made-up number.
5. `Browser: connected` and a run count mean the local page reads the registry.
6. If `Registry: not loaded`, the server is not serving `/api/state`; open the page from the running exe.

The check reads the local registry and asks the GitHub release feed for the latest tag with a 2.5 second timeout. This repo is private, so set `GH_TOKEN` with read access before starting the exe if you want the newer-release row. Without it, the row says `not checked` and names the missing token. It does not run a backtest and does not change a run. The feed result is cached for ten minutes.

The one step that needs your files: download the BTC 5m cache with `python research/load_data.py` before a full check. The quick check does not need it.

Open **Overview** after the setup check. The `Why runs fail` card must show one bar for each gate with `pass === false`. A gate with `null` is missing data and has no bar.

The `Risk map` card must show one dot per saved run with both a net PF and a max drawdown. The dashed line is PF 1.00. A run with a missing number must not be drawn. The summary must count the runs above 1.00 and the worst drawdown.

The `Month spread` card must pool month-over-month returns from every saved run with at least two positive equity points. It shows six fixed bins from `≤ -10%` to `≥ 10%`, the count above each bar, the pooled median, the share of positive months, and a text table per run. A run with one point is not drawn. An empty registry says it has no curve; it must not draw a fake bar.

The `Underwater time` card must show one bar for each saved run with at least two monthly equity points. The bar length is the number of months below the prior high; the label is that length and the depth. A run that recovered stays blue; a run still under the prior high stays red. The summary shows runs mapped, longest episode, still under and deepest episode. An empty registry says it has no runs; it must not draw a fake bar.
