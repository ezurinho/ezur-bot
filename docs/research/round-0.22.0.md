# Round 0.22.0: new families (Heikin-Ashi, Chande Kroll stop, ZLEMA, Laguerre RSI, volume oscillator, A/D line slope, VTV/VUG, QQQ/SPX, HYG/LQD, XBI, KRE, presidential cycle)

Paper research only. No account, no key, no order. The native research agent read the 0.6.0 book plus the earlier promotions (Chandelier exit and Know Sure Thing confirm), the memory of every earlier round (206 failed ideas) and the new journal features. The macro series come from Yahoo (VTV, VUG, QQQ, XBI, KRE, XLY, XLP, XLE, XLV, TIP, TLT, GDX, EWG). The journal had negative buckets for some of the new families, so the agent proposed 1 ideas from its catalog (Only trade when the volume oscillator is above 0) and the round pre-registered one fixed probe per new family (12 probes: Only trade with the Heikin-Ashi candle colour, Only trade with the Chande Kroll stop, Only trade when the ZLEMA slope is above 0, Only trade when the Laguerre RSI is above 0.5, Only trade when the volume oscillator is above 0, Only trade when the A/D line slope is above 0, Only trade when value beats growth (VTV/VUG above its SMA(50)), Only trade when tech leads (QQQ/SPX above its SMA(50)), Only trade when credit risk is calm (HYG/LQD above its SMA(50)), Only trade when XBI is above its SMA(50), Only trade when KRE is above its SMA(50), Skip year 1 of the presidential term); the strict gate tested all 13 on the 28 base coins with the real engine. None passed every bar, so the strategy stays as in round 0.6.0 plus the earlier promotions.

- Pre-registration: `docs/research/round-0.22.0-preregistration.md` (sha256 `7620d96c3482205418ab0de9ccd71a83a4dbf015177e21c47063f9f28beb30a2`)
- Full numbers: `docs/research/round-0.22.0-report.json` and `docs/research/round-0.22.0-strategy.md`
- Web research: `docs/research/round-0.22.0-research.md`
- Window: 2020-01-01 to 2026-12-01. The sealed holdout is not opened.

## What the agent read

- **The 0.6.0 book:** 868 trades, profit factor 2.294, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%, losing years none; without the best trade 474,883.00; 2024-2026 fresh 90,104.48; daily Sharpe 0.1406 over 563 days.
- **The deterministic attribution over the 868 closed trades:** top mistakes CCI: mid: 37 trades, 14% wins, -0.53 R each, PF 0.13, net -42,672.02; Return entropy: high: 6 trades, 17% wins, -0.47 R each, PF 0.16, net -3,256.43; VXN/VIX: mid: 9 trades, 22% wins, -0.41 R each, PF 0.10, net -1,470.73; top wins Donchian width: low: 15 trades, 47% wins, +5.39 R each, PF 14.97, net +228,361.19; Bollinger bandwidth: low: 47 trades, 32% wins, +1.79 R each, PF 4.97, net +229,699.65; funding and open interest: crowded long: 10 trades, 30% wins, +1.62 R each, PF 3.48, net +3,095.07.
- **The new family buckets in the same book:**
  - Heikin-Ashi candle: down: 446 trades, +0.10 R each, net +139,686.27; up: 422 trades, +0.69 R each, net +453,400.14.
  - Chande Kroll stop: above_long: 312 trades, +0.73 R each, net +332,205.03; below_short: 300 trades, +0.16 R each, net +92,974.56; inside: 256 trades, +0.22 R each, net +167,906.82.
  - ZLEMA slope: below: 438 trades, +0.11 R each, net +145,970.18; above: 430 trades, +0.66 R each, net +447,116.23.
  - Laguerre RSI: low: 335 trades, +0.16 R each, net +81,385.75; high: 311 trades, +0.51 R each, net +352,560.60; mid: 222 trades, +0.54 R each, net +159,140.06.
  - Volume oscillator: above: 753 trades, +0.45 R each, net +601,332.44; below: 114 trades, -0.08 R each, net -9,367.94; flat: 1 trades, +0.95 R each, net +1,121.91.
  - A/D line slope: above: 472 trades, +0.65 R each, net +546,981.25; below: 396 trades, +0.07 R each, net +46,105.16.
  - Value vs growth (VTV/VUG): below: 551 trades, +0.31 R each, net +347,106.73; above: 317 trades, +0.50 R each, net +245,979.68.
  - Nasdaq vs S&P 500 (QQQ/SPX): above: 544 trades, +0.35 R each, net +316,666.02; below: 324 trades, +0.44 R each, net +276,420.39.
  - Credit risk ratio (HYG/LQD): above: 541 trades, +0.36 R each, net +377,662.10; below: 327 trades, +0.41 R each, net +215,424.31.
  - XBI vs SMA(50): above: 483 trades, +0.53 R each, net +502,627.17; below: 385 trades, +0.19 R each, net +90,459.24.
  - KRE vs SMA(50): above: 489 trades, +0.40 R each, net +439,843.68; below: 379 trades, +0.36 R each, net +153,242.73.
  - Presidential year: 1: 264 trades, +0.22 R each, net +83,228.18; 2: 243 trades, +0.29 R each, net +271,133.22; 4: 216 trades, +0.62 R each, net +160,609.31; 3: 145 trades, +0.48 R each, net +78,115.70.

## What was tested

| Proposal | Source | Rule | Params | Result |
|---|---|---|---|---|
| Only trade when the volume oscillator is above 0 | agent | Skip entries when the 5/20 volume oscillator is below 0%. | `vol_osc_long` 20, `vol_osc_min` 0.0, `vol_osc_mode` above, `vol_osc_short` 5 | failed base_28: 7-year CAGR 40.69% not above 42.21%; 624 trades, net 247814.13, CAGR 40.69%, closed drawdown 14.42%, marked drawdown 18.88%, PF 2.275, losing years none, without the best trade 194058.65 |
| Only trade with the Heikin-Ashi candle colour | probe | Longs need a green Heikin-Ashi candle and shorts need a red one. | `ha_mode` confirm | failed base_28: 7-year CAGR 42.21% not above 42.21%; 706 trades, net 269082.91, CAGR 42.21%, closed drawdown 14.86%, marked drawdown 18.95%, PF 2.165, losing years none, without the best trade 209119.74 |
| Only trade with the Chande Kroll stop | probe | Longs need a close above the long stop and shorts need a close below the short stop. | `cks_atr` 10, `cks_bars` 10, `cks_mode` confirm, `cks_mult` 1.0 | failed base_28: 7-year CAGR 37.30% not above 42.21%; 634 trades, net 204994.03, CAGR 37.3%, closed drawdown 15.03%, marked drawdown 19.19%, PF 2.06, losing years none, without the best trade 157975.22 |
| Only trade when the ZLEMA slope is above 0 | probe | Skip entries when the zero-lag EMA(20) slope is negative. | `zlema_bars` 20, `zlema_min` 0.0, `zlema_mode` above | failed base_28: 7-year CAGR 35.87% not above 42.21%; 295 trades, net 188648.39, CAGR 35.87%, closed drawdown 9.85%, marked drawdown 18.87%, PF 3.126, losing years [2022], without the best trade 142649.53 |
| Only trade when the Laguerre RSI is above 0.5 | probe | Skip entries when the Laguerre RSI with gamma 0.5 is below 0.5. | `laguerre_gamma` 0.5, `laguerre_min` 0.5, `laguerre_mode` above | failed base_28: 7-year CAGR 35.86% not above 42.21%; 296 trades, net 188604.45, CAGR 35.86%, closed drawdown 9.85%, marked drawdown 18.87%, PF 3.125, losing years [2022], without the best trade 142607.47 |
| Only trade when the volume oscillator is above 0 | probe | Skip entries when the 5/20 volume oscillator is below 0%. | `vol_osc_long` 20, `vol_osc_min` 0.0, `vol_osc_mode` above, `vol_osc_short` 5 | failed base_28: 7-year CAGR 40.69% not above 42.21%; 624 trades, net 247814.13, CAGR 40.69%, closed drawdown 14.42%, marked drawdown 18.88%, PF 2.275, losing years none, without the best trade 194058.65 |
| Only trade when the A/D line slope is above 0 | probe | Skip entries when the 20-bar accumulation/distribution line slope is negative. | `ad_bars` 20, `ad_min` 0.0, `ad_mode` above | failed base_28: 7-year CAGR 33.81% not above 42.21%; 346 trades, net 166989.67, CAGR 33.81%, closed drawdown 16.53%, marked drawdown 17.38%, PF 2.732, losing years [2022], without the best trade 126366.94 |
| Only trade when value beats growth (VTV/VUG above its SMA(50)) | probe | Skip entries when the VTV/VUG ratio is below its SMA(50). | `value_growth_days` 50, `value_growth_mode` all_above | failed base_28: 7-year CAGR 21.27% not above 42.21%; 262 trades, net 71438.0, CAGR 21.27%, closed drawdown 12.45%, marked drawdown 16.91%, PF 2.851, losing years [2024, 2025], without the best trade 50716.85 |
| Only trade when tech leads (QQQ/SPX above its SMA(50)) | probe | Skip entries when the QQQ/SPX ratio is below its SMA(50). | `nasdaq_days` 50, `nasdaq_mode` all_above | failed base_28: 7-year CAGR 15.44% not above 42.21%; 372 trades, net 43283.92, CAGR 15.44%, closed drawdown 15.98%, marked drawdown 20.06%, PF 2.006, losing years [2022], without the best trade 30655.5 |
| Only trade when credit risk is calm (HYG/LQD above its SMA(50)) | probe | Skip entries when the HYG/LQD ratio is below its SMA(50). | `credit_ratio_days` 50, `credit_ratio_mode` all_above | failed base_28: 7-year CAGR 19.49% not above 42.21%; 426 trades, net 61952.59, CAGR 19.49%, closed drawdown 14.35%, marked drawdown 21.29%, PF 1.954, losing years [2022, 2025], without the best trade 42932.06 |
| Only trade when XBI is above its SMA(50) | probe | Skip entries when the biotech ETF is below its SMA(50). | `xbi_days` 50, `xbi_mode` all_above | failed base_28: 7-year CAGR 34.45% not above 42.21%; 336 trades, net 173575.22, CAGR 34.45%, closed drawdown 15.05%, marked drawdown 16.09%, PF 2.832, losing years [2021, 2022], without the best trade 133250.71 |
| Only trade when KRE is above its SMA(50) | probe | Skip entries when the regional banks ETF is below its SMA(50). | `kre_days` 50, `kre_mode` all_above | failed base_28: 7-year CAGR 19.22% not above 42.21%; 360 trades, net 60564.84, CAGR 19.22%, closed drawdown 13.06%, marked drawdown 20.06%, PF 2.265, losing years [2022], without the best trade 43027.84 |
| Skip year 1 of the presidential term | probe | Skip entries in year 1 of the four-year US presidential term. | `presidential_mode` skip, `presidential_year` 1 | failed base_28: 7-year CAGR 32.42% not above 42.21%; 469 trades, net 153444.94, CAGR 32.42%, closed drawdown 13.27%, marked drawdown 20.15%, PF 2.45, losing years [2025], without the best trade 117708.11 |

## Decision

- **Ship: False** — no proposal passed every bar; the strategy stays as in round 0.6.0.
- Gate baseline: 706 trades, net 269,082.91, 42.21% a year, closed drawdown 14.86%, marked drawdown 18.95%.
- The paper forward test stays the gate: 40 closed paper trades, profit factor above 1.335.

## Limits

- In-sample research, not a promise. Paper only, no real money until the forward test passes.
- The gate's engine rows are lower than the 0.6.0 research replay because of the engine's 400-day volatility warmup and the per-coin soft brake; the bars are the baseline measured the same way.

