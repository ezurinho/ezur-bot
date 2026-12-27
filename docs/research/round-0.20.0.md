# Round 0.20.0: new families (Coppock curve, Elder Impulse, ADX rating, T3 slope, linear regression R2, range contraction, XLF, XLK, LQD, GVZ, EWJ, XLP)

Paper research only. No account, no key, no order. The native research agent read the 0.6.0 book plus the earlier promotions (Chandelier exit and Know Sure Thing confirm), the memory of every earlier round (136 failed ideas) and the new journal features. The macro series come from Yahoo (XLF, XLK, LQD, GVZ, EWJ, XLP). The journal had no negative bucket for the new families, so the agent proposed no new idea; the round pre-registered one fixed probe per new family (12 probes: Coppock curve confirms the trade, Elder Impulse confirms the trade, Only trade when the ADX rating is above 25, Only trade when the T3 slope is above 0, Only trade when the linear regression R2 is above 0.5, Only trade when the bar range is below the average, Only trade when XLF is above its SMA(50), Only trade when XLK is above its SMA(50), Only trade when LQD is above its SMA(50), Only trade when GVZ is below its SMA(50), Only trade when EWJ is above its SMA(50), Only trade when XLP is below its SMA(50)) and the strict gate tested all 12 on the 28 base coins with the real engine. None passed every bar, so the strategy stays as in round 0.6.0 plus the earlier promotions.

- Pre-registration: `docs/research/round-0.20.0-preregistration.md` (sha256 `cb4b4aa49f172aa4f988e9e58cd24a36069a95b651c1ed74db734de60c923262`)
- Full numbers: `docs/research/round-0.20.0-report.json` and `docs/research/round-0.20.0-strategy.md`
- Web research: `docs/research/round-0.20.0-research.md`
- Window: 2020-01-01 to 2026-12-01. The sealed holdout is not opened.

## What the agent read

- **The 0.6.0 book:** 868 trades, profit factor 2.294, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%, losing years none; without the best trade 474,883.00; 2024-2026 fresh 90,104.48; daily Sharpe 0.1406 over 563 days.
- **The deterministic attribution over the 868 closed trades:** top mistakes CCI: mid: 37 trades, 14% wins, -0.53 R each, PF 0.13, net -42,672.02; Return entropy: high: 6 trades, 17% wins, -0.47 R each, PF 0.16, net -3,256.43; VXN/VIX: mid: 9 trades, 22% wins, -0.41 R each, PF 0.10, net -1,470.73; top wins Donchian width: low: 15 trades, 47% wins, +5.39 R each, PF 14.97, net +228,361.19; Bollinger bandwidth: low: 47 trades, 32% wins, +1.79 R each, PF 4.97, net +229,699.65; funding and open interest: crowded long: 10 trades, 30% wins, +1.62 R each, PF 3.48, net +3,095.07.
- **The new family buckets in the same book:**
  - Coppock curve: below: 446 trades, +0.12 R each, net +137,302.45; above: 422 trades, +0.67 R each, net +455,783.96.
  - Elder Impulse: up: 345 trades, +0.76 R each, net +427,257.04; down: 342 trades, +0.20 R each, net +164,419.75; neutral: 181 trades, +0.00 R each, net +1,409.62.
  - ADX rating: high: 634 trades, +0.39 R each, net +459,462.49; mid: 231 trades, +0.36 R each, net +133,966.38; low: 3 trades, -0.27 R each, net -342.46.
  - T3 slope: below: 446 trades, +0.08 R each, net +90,813.72; above: 421 trades, +0.70 R each, net +503,080.87; flat: 1 trades, -0.35 R each, net -808.18.
  - Linear regression R2: mid: 343 trades, +0.46 R each, net +340,281.47; high: 286 trades, +0.40 R each, net +126,410.30; low: 239 trades, +0.25 R each, net +126,394.64.
  - Bar range ratio: mid: 341 trades, +0.32 R each, net +185,913.87; high: 293 trades, +0.46 R each, net +216,809.96; low: 234 trades, +0.37 R each, net +190,362.58.
  - XLF vs SMA(50): above: 556 trades, +0.51 R each, net +543,705.63; below: 312 trades, +0.16 R each, net +49,380.78.
  - XLK vs SMA(50): above: 593 trades, +0.36 R each, net +437,047.29; below: 275 trades, +0.44 R each, net +156,039.12.
  - LQD vs SMA(50): below: 483 trades, +0.29 R each, net +282,955.89; above: 385 trades, +0.51 R each, net +310,130.52.
  - GVZ vs SMA(50): below: 516 trades, +0.45 R each, net +308,513.84; above: 352 trades, +0.28 R each, net +284,572.57.
  - EWJ vs SMA(50): above: 534 trades, +0.34 R each, net +354,447.29; below: 334 trades, +0.44 R each, net +238,639.12.
  - XLP vs SMA(50): above: 518 trades, +0.48 R each, net +425,623.05; below: 350 trades, +0.24 R each, net +167,463.36.

## What was tested

| Proposal | Source | Rule | Params | Result |
|---|---|---|---|---|
| Coppock curve confirms the trade | probe | Longs need the Coppock curve above 0; shorts need it below 0. | `coppock_mode` confirm | failed base_28: 7-year CAGR 41.33% not above 42.21%; 703 trades, net 256525.45, CAGR 41.33%, closed drawdown 14.9%, marked drawdown 19.05%, PF 2.145, losing years none, without the best trade 198400.89 |
| Elder Impulse confirms the trade | probe | Longs need the Elder Impulse up (EMA13 rising and MACD histogram rising); shorts need it down. | `impulse_mode` confirm | failed base_28: marked drawdown 19.22% deeper than 18.95%; 701 trades, net 279498.15, CAGR 42.92%, closed drawdown 14.57%, marked drawdown 19.22%, PF 2.228, losing years none, without the best trade 219198.64 |
| Only trade when the ADX rating is above 25 | probe | Skip entries when the ADX rating (today and 14 bars ago) sits below 25. | `adxr_min` 25.0, `adxr_mode` above | failed base_28: 7-year CAGR 40.12% not above 42.21%; 686 trades, net 240126.71, CAGR 40.12%, closed drawdown 12.76%, marked drawdown 17.62%, PF 2.172, losing years none, without the best trade 184963.03 |
| Only trade when the T3 slope is above 0 | probe | Skip entries when the T3 moving average slope is negative. | `t3_min` 0.0, `t3_mode` above | failed base_28: 7-year CAGR 36.57% not above 42.21%; 319 trades, net 196559.5, CAGR 36.57%, closed drawdown 9.96%, marked drawdown 20.09%, PF 3.02, losing years [2022], without the best trade 148067.09 |
| Only trade when the linear regression R2 is above 0.5 | probe | Skip entries when the 20-bar R squared of the close sits below 0.5. | `linreg_mode` above, `linreg_r2_min` 0.5 | failed base_28: 7-year CAGR 41.46% not above 42.21%; 549 trades, net 258316.3, CAGR 41.46%, closed drawdown 15.41%, marked drawdown 17.18%, PF 2.424, losing years none, without the best trade 200200.11 |
| Only trade when the bar range is below the average | probe | Skip entries when the last bar range is above 0.8 times the 7-bar average range. | `range_max` 0.8, `range_mode` below | failed base_28: 7-year CAGR 1.99% not above 42.21%; 54 trades, net 3703.91, CAGR 1.99%, closed drawdown 4.14%, marked drawdown 6.05%, PF 1.901, losing years [2022, 2023], without the best trade 2546.43 |
| Only trade when XLF is above its SMA(50) | probe | Skip entries when the financials ETF is below its SMA(50). | `xlf_days` 50, `xlf_mode` all_above | failed base_28: 7-year CAGR 31.05% not above 42.21%; 411 trades, net 140953.35, CAGR 31.05%, closed drawdown 13.12%, marked drawdown 19.32%, PF 2.408, losing years [2022], without the best trade 106187.66 |
| Only trade when XLK is above its SMA(50) | probe | Skip entries when the technology ETF is below its SMA(50). | `xlk_days` 50, `xlk_mode` all_above | failed base_28: 7-year CAGR 25.54% not above 42.21%; 419 trades, net 97887.62, CAGR 25.54%, closed drawdown 13.72%, marked drawdown 20.98%, PF 2.368, losing years [2022], without the best trade 69737.61 |
| Only trade when LQD is above its SMA(50) | probe | Skip entries when the investment grade credit ETF is below its SMA(50). | `lqd_days` 50, `lqd_mode` all_above | failed base_28: 7-year CAGR 16.30% not above 42.21%; 268 trades, net 46957.83, CAGR 16.3%, closed drawdown 10.93%, marked drawdown 15.69%, PF 2.419, losing years [2022], without the best trade 29352.26 |
| Only trade when GVZ is below its SMA(50) | probe | Skip entries when the gold volatility index is above its SMA(50). | `gvz_days` 50, `gvz_mode` all_below | failed base_28: 7-year CAGR 30.71% not above 42.21%; 397 trades, net 137947.12, CAGR 30.71%, closed drawdown 13.23%, marked drawdown 19.35%, PF 2.381, losing years [2025], without the best trade 102070.28 |
| Only trade when EWJ is above its SMA(50) | probe | Skip entries when the Japan ETF is below its SMA(50). | `ewj_days` 50, `ewj_mode` all_above | failed base_28: 7-year CAGR 22.86% not above 42.21%; 359 trades, net 80645.17, CAGR 22.86%, closed drawdown 13.61%, marked drawdown 15.19%, PF 2.326, losing years [2022], without the best trade 58000.07 |
| Only trade when XLP is below its SMA(50) | probe | Skip entries when the staples ETF is above its SMA(50). | `xlp_days` 50, `xlp_mode` all_below | failed base_28: 7-year CAGR 15.71% not above 42.21%; 266 trades, net 44440.9, CAGR 15.71%, closed drawdown 8.1%, marked drawdown 16.06%, PF 2.446, losing years none, without the best trade 30971.55 |

## Decision

- **Ship: False** — no proposal passed every bar; the strategy stays as in round 0.6.0.
- Gate baseline: 706 trades, net 269,082.91, 42.21% a year, closed drawdown 14.86%, marked drawdown 18.95%.
- The paper forward test stays the gate: 40 closed paper trades, profit factor above 1.335.

## Limits

- In-sample research, not a promise. Paper only, no real money until the forward test passes.
- The gate's engine rows are lower than the 0.6.0 research replay because of the engine's 400-day volatility warmup and the per-coin soft brake; the bars are the baseline measured the same way.

