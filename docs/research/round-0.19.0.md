# Round 0.19.0: new families (Twiggs Money Flow, Bollinger bandwidth, Donchian width, Chaikin volatility, Market Facilitation Index, Vertical Horizontal Filter, MSTR, COIN, IWM, VGK, UNG, USDCAD)

Paper research only. No account, no key, no order. The native research agent read the 0.6.0 book plus the earlier promotions (Chandelier exit and Know Sure Thing confirm), the memory of every earlier round (135 failed ideas) and the new journal features. The macro series come from Yahoo (MSTR, COIN, IWM, VGK, UNG, USDCAD). The journal had negative buckets for some of the new families, so the agent proposed 2 ideas from its catalog (Only trade when the Vertical Horizontal Filter is above 0.3, Only trade when the return entropy is below 0.9) and the round pre-registered one fixed probe per new family (12 probes: Twiggs Money Flow confirms the trade, Only trade when the Bollinger bandwidth is below 10%, Only trade when the Donchian width is above 4%, Only trade when the Chaikin volatility is below 50%, Only trade when the Market Facilitation Index is above 0, Only trade when the Vertical Horizontal Filter is above 0.3, Only trade when MSTR is above its SMA(50), Only trade when COIN is above its SMA(50), Only trade when IWM is above its SMA(50), Only trade when VGK is above its SMA(50), Only trade when UNG is above its SMA(50), Only trade when USDCAD is below its SMA(50)); the strict gate tested all 14 on the 28 base coins with the real engine. None passed every bar, so the strategy stays as in round 0.6.0 plus the earlier promotions.

- Pre-registration: `docs/research/round-0.19.0-preregistration.md` (sha256 `2c6312b2fb2090bf1dd038d11984f55a344b8549686eaec6259d9d35f9fa1610`)
- Full numbers: `docs/research/round-0.19.0-report.json` and `docs/research/round-0.19.0-strategy.md`
- Web research: `docs/research/round-0.19.0-research.md`
- Window: 2020-01-01 to 2026-12-01. The sealed holdout is not opened.

## What the agent read

- **The 0.6.0 book:** 868 trades, profit factor 2.294, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%, losing years none; without the best trade 474,883.00; 2024-2026 fresh 90,104.48; daily Sharpe 0.1406 over 563 days.
- **The deterministic attribution over the 868 closed trades:** top mistakes CCI: mid: 37 trades, 14% wins, -0.53 R each, PF 0.13, net -42,672.02; Return entropy: high: 6 trades, 17% wins, -0.47 R each, PF 0.16, net -3,256.43; VXN/VIX: mid: 9 trades, 22% wins, -0.41 R each, PF 0.10, net -1,470.73; top wins Donchian width: low: 15 trades, 47% wins, +5.39 R each, PF 14.97, net +228,361.19; Bollinger bandwidth: low: 47 trades, 32% wins, +1.79 R each, PF 4.97, net +229,699.65; funding and open interest: crowded long: 10 trades, 30% wins, +1.62 R each, PF 3.48, net +3,095.07.
- **The new family buckets in the same book:**
  - Twiggs Money Flow: above: 474 trades, +0.61 R each, net +513,860.91; below: 391 trades, +0.12 R each, net +83,651.61; flat: 3 trades, -0.70 R each, net -4,426.11.
  - Bollinger bandwidth: mid: 417 trades, +0.28 R each, net +159,522.86; high: 404 trades, +0.33 R each, net +203,863.90; low: 47 trades, +1.79 R each, net +229,699.65.
  - Donchian width: high: 517 trades, +0.26 R each, net +178,647.07; mid: 336 trades, +0.35 R each, net +186,078.15; low: 15 trades, +5.39 R each, net +228,361.19.
  - Chaikin volatility: above: 717 trades, +0.42 R each, net +565,935.49; below: 150 trades, +0.21 R each, net +27,077.09; flat: 1 trades, +0.27 R each, net +73.83.
  - Market Facilitation Index: flat: 548 trades, +0.29 R each, net +235,944.60; above: 320 trades, +0.54 R each, net +357,141.81.
  - Vertical Horizontal Filter: mid: 669 trades, +0.43 R each, net +522,997.15; high: 109 trades, +0.57 R each, net +107,436.46; low: 90 trades, -0.16 R each, net -37,347.20.
  - MSTR vs SMA(50): above: 448 trades, +0.34 R each, net +197,032.90; below: 420 trades, +0.43 R each, net +396,053.51.
  - COIN vs SMA(50): below: 435 trades, +0.41 R each, net +379,024.44; above: 330 trades, +0.26 R each, net +191,308.41; unknown: 103 trades, +0.68 R each, net +22,753.56.
  - IWM vs SMA(50): above: 509 trades, +0.44 R each, net +434,648.27; below: 359 trades, +0.31 R each, net +158,438.14.
  - VGK vs SMA(50): above: 517 trades, +0.44 R each, net +406,115.59; below: 351 trades, +0.30 R each, net +186,970.82.
  - UNG vs SMA(50): below: 514 trades, +0.51 R each, net +482,606.87; above: 354 trades, +0.19 R each, net +110,479.54.
  - USDCAD vs SMA(50): above: 484 trades, +0.33 R each, net +237,726.11; below: 384 trades, +0.44 R each, net +355,360.30.

## What was tested

| Proposal | Source | Rule | Params | Result |
|---|---|---|---|---|
| Only trade when the Vertical Horizontal Filter is above 0.3 | agent | Skip entries when the VHF sits below 0.3. | `vhf_min` 0.3, `vhf_mode` above | failed base_28: marked drawdown 19.12% deeper than 18.95%; 669 trades, net 275576.14, CAGR 42.66%, closed drawdown 12.76%, marked drawdown 19.12%, PF 2.261, losing years none, without the best trade 214761.58 |
| Only trade when the return entropy is below 0.9 | agent | Skip entries when the 50-bar return entropy sits above 0.9 (noisy tape). | `entropy_bars` 50, `entropy_max` 0.9, `entropy_mode` confirm | failed base_28: 7-year CAGR 41.92% not above 42.21%; 676 trades, net 264880.77, CAGR 41.92%, closed drawdown 13.22%, marked drawdown 18.65%, PF 2.204, losing years none, without the best trade 205837.39 |
| Twiggs Money Flow confirms the trade | probe | Longs need Twiggs Money Flow (21 bars) above 50; shorts need it below 50. | `twiggs_mode` confirm | failed base_28: 7-year CAGR 41.76% not above 42.21%; 680 trades, net 262570.09, CAGR 41.76%, closed drawdown 15.49%, marked drawdown 19.86%, PF 2.143, losing years none, without the best trade 203754.91 |
| Only trade when the Bollinger bandwidth is below 10% | probe | Skip entries when the 20-bar Bollinger bandwidth sits above 10% of the middle band. | `bbw_max` 10.0, `bbw_mode` below | failed base_28: 7-year CAGR 26.46% not above 42.21%; 423 trades, net 104298.5, CAGR 26.46%, closed drawdown 16.53%, marked drawdown 16.9%, PF 1.96, losing years [2021, 2022], without the best trade 73761.6 |
| Only trade when the Donchian width is above 4% | probe | Skip entries when the 20-bar Donchian channel width sits below 4% of the close. | `donch_min` 4.0, `donch_mode` above | failed base_28: 7-year CAGR 33.84% not above 42.21%; 702 trades, net 167350.51, CAGR 33.84%, closed drawdown 13.39%, marked drawdown 18.86%, PF 1.974, losing years none, without the best trade 141389.74 |
| Only trade when the Chaikin volatility is below 50% | probe | Skip entries when the 10-bar Chaikin volatility sits above 50%. | `cvol_max` 50.0, `cvol_mode` below | failed base_28: 7-year CAGR 21.73% not above 42.21%; 558 trades, net 73998.78, CAGR 21.73%, closed drawdown 15.19%, marked drawdown 15.85%, PF 1.779, losing years none, without the best trade 54143.84 |
| Only trade when the Market Facilitation Index is above 0 | probe | Skip entries when the bar moved no price per unit of volume. | `bwmfi_min` 0.0, `bwmfi_mode` above | failed base_28: 7-year CAGR 42.21% not above 42.21%; 706 trades, net 269082.91, CAGR 42.21%, closed drawdown 14.86%, marked drawdown 18.95%, PF 2.165, losing years none, without the best trade 209119.74 |
| Only trade when the Vertical Horizontal Filter is above 0.3 | probe | Skip entries when the 28-bar Vertical Horizontal Filter sits below 0.3. | `vhf_min` 0.3, `vhf_mode` above | failed base_28: marked drawdown 19.12% deeper than 18.95%; 669 trades, net 275576.14, CAGR 42.66%, closed drawdown 12.76%, marked drawdown 19.12%, PF 2.261, losing years none, without the best trade 214761.58 |
| Only trade when MSTR is above its SMA(50) | probe | Skip entries when MicroStrategy, the levered bitcoin proxy, is below its SMA(50). | `mstr_days` 50, `mstr_mode` all_above | failed base_28: 7-year CAGR 19.11% not above 42.21%; 317 trades, net 60026.54, CAGR 19.11%, closed drawdown 11.94%, marked drawdown 12.92%, PF 2.09, losing years none, without the best trade 40140.77 |
| Only trade when COIN is above its SMA(50) | probe | Skip entries when Coinbase is below its SMA(50). | `coin_days` 50, `coin_mode` all_above | failed base_28: 7-year CAGR 11.16% not above 42.21%; 283 trades, net 27415.29, CAGR 11.16%, closed drawdown 12.79%, marked drawdown 21.47%, PF 1.778, losing years [2022], without the best trade 16432.55 |
| Only trade when IWM is above its SMA(50) | probe | Skip entries when the small caps ETF is below its SMA(50). | `iwm_days` 50, `iwm_mode` all_above | failed base_28: 7-year CAGR 26.63% not above 42.21%; 355 trades, net 105524.28, CAGR 26.63%, closed drawdown 14.1%, marked drawdown 19.42%, PF 2.578, losing years [2022], without the best trade 79027.69 |
| Only trade when VGK is above its SMA(50) | probe | Skip entries when the Europe ETF is below its SMA(50). | `vgk_days` 50, `vgk_mode` all_above | failed base_28: 7-year CAGR 26.62% not above 42.21%; 358 trades, net 105459.34, CAGR 26.62%, closed drawdown 11.92%, marked drawdown 17.57%, PF 2.695, losing years [2022], without the best trade 80073.81 |
| Only trade when UNG is above its SMA(50) | probe | Skip entries when the natural gas ETF is below its SMA(50). | `ung_days` 50, `ung_mode` all_above | failed base_28: 7-year CAGR 5.44% not above 42.21%; 271 trades, net 11224.85, CAGR 5.44%, closed drawdown 11.05%, marked drawdown 20.4%, PF 1.522, losing years [2024], without the best trade 9423.6 |
| Only trade when USDCAD is below its SMA(50) | probe | Skip entries when the dollar against the Canadian dollar is above its SMA(50). | `usdcad_days` 50, `usdcad_mode` all_below | failed base_28: 7-year CAGR 17.48% not above 42.21%; 260 trades, net 52222.48, CAGR 17.48%, closed drawdown 11.87%, marked drawdown 19.28%, PF 2.55, losing years none, without the best trade 36268.58 |

## Decision

- **Ship: False** — no proposal passed every bar; the strategy stays as in round 0.6.0.
- Gate baseline: 706 trades, net 269,082.91, 42.21% a year, closed drawdown 14.86%, marked drawdown 18.95%.
- The paper forward test stays the gate: 40 closed paper trades, profit factor above 1.335.

## Limits

- In-sample research, not a promise. Paper only, no real money until the forward test passes.
- The gate's engine rows are lower than the 0.6.0 research replay because of the engine's 400-day volatility warmup and the per-coin soft brake; the bars are the baseline measured the same way.

