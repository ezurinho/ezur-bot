# Round 0.23.0: new families (pivot points, opening range break, NVI, PVI, anchored VWAP, Darvas box, moon phase, XLC/XLI/XLB, IBIT, VNQ)

Paper research only. No account, no key, no order. The native research agent read the 0.6.0 book plus the earlier promotions (Chandelier exit and Know Sure Thing confirm), the memory of every earlier round (218 failed ideas) and the new journal features. The macro series come from Yahoo (XLC, XLI, XLB, IBIT, VNQ, VTV, VUG, QQQ, XBI, KRE, XLY, XLP, XLE, XLV, TIP, TLT, GDX, EWG). The journal had no negative bucket for the new families, so the agent proposed no new idea; the round pre-registered one fixed probe per new family (12 probes: Only trade when the close is above the daily pivot, Only trade when the close is above the opening range high, Only trade when the NVI slope is above 0, Only trade when the PVI slope is above 0, Only trade when the close is above the monthly anchored VWAP, Only trade when the close is above the Darvas box high, Skip the new moon window, Only trade when XLC/SPX is above its SMA(50), Only trade when XLI/SPX is above its SMA(50), Only trade when XLB/SPX is above its SMA(50), Only trade when IBIT is above its SMA(50), Only trade when VNQ/SPX is above its SMA(50)) and the strict gate tested all 12 on the 28 base coins with the real engine. None passed every bar, so the strategy stays as in round 0.6.0 plus the earlier promotions.

- Pre-registration: `docs/research/round-0.23.0-preregistration.md` (sha256 `9673c05fc01115de53c880f9bb3cbff0154cceced53d2671d9d365add1cfde25`)
- Full numbers: `docs/research/round-0.23.0-report.json` and `docs/research/round-0.23.0-strategy.md`
- Web research: `docs/research/round-0.23.0-research.md`
- Window: 2020-01-01 to 2026-12-01. The sealed holdout is not opened.

## What the agent read

- **The 0.6.0 book:** 868 trades, profit factor 2.294, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%, losing years none; without the best trade 474,883.00; 2024-2026 fresh 90,104.48; daily Sharpe 0.1406 over 563 days.
- **The deterministic attribution over the 868 closed trades:** top mistakes CCI: mid: 37 trades, 14% wins, -0.53 R each, PF 0.13, net -42,672.02; Return entropy: high: 6 trades, 17% wins, -0.47 R each, PF 0.16, net -3,256.43; VXN/VIX: mid: 9 trades, 22% wins, -0.41 R each, PF 0.10, net -1,470.73; top wins Donchian width: low: 15 trades, 47% wins, +5.39 R each, PF 14.97, net +228,361.19; Bollinger bandwidth: low: 47 trades, 32% wins, +1.79 R each, PF 4.97, net +229,699.65; funding and open interest: crowded long: 10 trades, 30% wins, +1.62 R each, PF 3.48, net +3,095.07.
- **The new family buckets in the same book:**
  - Pivot state: above_r1: 282 trades, +0.77 R each, net +336,626.47; below_s1: 263 trades, +0.16 R each, net +69,459.87; below_p: 162 trades, +0.20 R each, net +61,976.12; above_p: 161 trades, +0.24 R each, net +125,023.95.
  - Opening range: inside: 327 trades, +0.35 R each, net +259,526.71; below_low: 275 trades, +0.13 R each, net +37,621.43; above_high: 266 trades, +0.67 R each, net +295,938.27.
  - NVI slope: above: 462 trades, +0.58 R each, net +525,784.22; below: 406 trades, +0.16 R each, net +67,302.19.
  - PVI slope: below: 449 trades, +0.09 R each, net +134,213.05; above: 419 trades, +0.69 R each, net +458,873.36.
  - Anchored VWAP distance: below: 411 trades, +0.10 R each, net +142,811.82; above: 400 trades, +0.71 R each, net +466,661.19; near: 57 trades, +0.12 R each, net -16,386.60.
  - Darvas box: inside: 618 trades, +0.33 R each, net +490,516.22; above_high: 125 trades, +0.93 R each, net +81,532.41; below_low: 125 trades, +0.12 R each, net +21,037.78.
  - Moon phase: quarter: 435 trades, +0.18 R each, net +251,210.23; full: 227 trades, +0.68 R each, net +219,307.14; new: 206 trades, +0.48 R each, net +122,569.04.
  - XLC/SPX vs SMA50: below: 444 trades, +0.36 R each, net +390,503.88; above: 424 trades, +0.40 R each, net +202,582.53.
  - XLI/SPX vs SMA50: below: 462 trades, +0.33 R each, net +394,229.65; above: 406 trades, +0.45 R each, net +198,856.76.
  - XLB/SPX vs SMA50: below: 538 trades, +0.30 R each, net +402,098.88; above: 330 trades, +0.52 R each, net +190,987.53.
  - IBIT vs SMA50: unknown: 440 trades, +0.47 R each, net +152,430.84; above: 240 trades, +0.35 R each, net +196,151.92; below: 188 trades, +0.23 R each, net +244,503.65.
  - VNQ/SPX vs SMA50: below: 631 trades, +0.35 R each, net +443,193.72; above: 237 trades, +0.47 R each, net +149,892.69.

## What was tested

| Proposal | Source | Rule | Params | Result |
|---|---|---|---|---|
| Only trade when the close is above the daily pivot | probe | Skip entries when the close is below the classic pivot point of the previous day. | `pivot_level` p, `pivot_mode` above | failed base_28: 7-year CAGR 35.87% not above 42.21%; 295 trades, net 188648.39, CAGR 35.87%, closed drawdown 9.85%, marked drawdown 18.87%, PF 3.126, losing years [2022], without the best trade 142649.53 |
| Only trade when the close is above the opening range high | probe | Skip entries when the close is inside the first 4h bar range of the UTC day. | `orb_mode` above | failed base_28: 7-year CAGR 35.11% not above 42.21%; 267 trades, net 180427.19, CAGR 35.11%, closed drawdown 9.85%, marked drawdown 13.65%, PF 3.495, losing years [2022], without the best trade 135879.65 |
| Only trade when the NVI slope is above 0 | probe | Skip entries when the 20-bar Negative Volume Index slope is negative. | `nvi_bars` 20, `nvi_min` 0.0, `nvi_mode` above | failed base_28: 7-year CAGR 27.65% not above 42.21%; 389 trades, net 113047.71, CAGR 27.65%, closed drawdown 9.66%, marked drawdown 24.1%, PF 2.695, losing years [2022], without the best trade 86337.11 |
| Only trade when the PVI slope is above 0 | probe | Skip entries when the 20-bar Positive Volume Index slope is negative. | `pvi_bars` 20, `pvi_min` 0.0, `pvi_mode` above | failed base_28: 7-year CAGR 36.90% not above 42.21%; 300 trades, net 200301.78, CAGR 36.9%, closed drawdown 9.35%, marked drawdown 19.16%, PF 3.217, losing years [2022], without the best trade 152468.51 |
| Only trade when the close is above the monthly anchored VWAP | probe | Skip entries when the close is below the VWAP anchored at the start of the month. | `avwap_min` 0.0, `avwap_mode` above | failed base_28: 7-year CAGR 36.44% not above 42.21%; 300 trades, net 195104.17, CAGR 36.44%, closed drawdown 9.25%, marked drawdown 18.76%, PF 3.193, losing years [2022], without the best trade 148291.15 |
| Only trade when the close is above the Darvas box high | probe | Skip entries when the close is inside the 20-bar Darvas box. | `darvas_bars` 20, `darvas_mode` above | failed base_28: 7-year CAGR 35.87% not above 42.21%; 295 trades, net 188648.39, CAGR 35.87%, closed drawdown 9.85%, marked drawdown 18.87%, PF 3.126, losing years [2022], without the best trade 142649.53 |
| Skip the new moon window | probe | Skip entries within 2 days of the new moon. | `moon_days` 2, `moon_mode` skip, `moon_phase` new | failed base_28: 7-year CAGR 37.34% not above 42.21%; 587 trades, net 205471.5, CAGR 37.34%, closed drawdown 13.77%, marked drawdown 18.54%, PF 2.277, losing years none, without the best trade 158137.3 |
| Only trade when XLC/SPX is above its SMA(50) | probe | Skip entries when the communication services ratio is below its SMA(50). | `xlc_days` 50, `xlc_mode` all_above | failed base_28: 7-year CAGR 23.60% not above 42.21%; 293 trades, net 85179.45, CAGR 23.6%, closed drawdown 10.55%, marked drawdown 11.16%, PF 2.332, losing years [2022, 2025], without the best trade 60301.05 |
| Only trade when XLI/SPX is above its SMA(50) | probe | Skip entries when the industrials ratio is below its SMA(50). | `xli_days` 50, `xli_mode` all_above | failed base_28: 7-year CAGR 24.26% not above 42.21%; 314 trades, net 89336.43, CAGR 24.26%, closed drawdown 11.82%, marked drawdown 19.23%, PF 2.286, losing years [2025], without the best trade 63615.53 |
| Only trade when XLB/SPX is above its SMA(50) | probe | Skip entries when the materials ratio is below its SMA(50). | `xlb_days` 50, `xlb_mode` all_above | failed base_28: 7-year CAGR 14.79% not above 42.21%; 247 trades, net 40639.41, CAGR 14.79%, closed drawdown 10.28%, marked drawdown 19.25%, PF 2.397, losing years [2024, 2025], without the best trade 20675.19 |
| Only trade when IBIT is above its SMA(50) | probe | Skip entries when the spot Bitcoin ETF is below its SMA(50). | `ibit_days` 50, `ibit_mode` all_above | failed base_28: 7-year CAGR 37.11% not above 42.21%; 540 trades, net 202753.77, CAGR 37.11%, closed drawdown 13.28%, marked drawdown 18.95%, PF 2.484, losing years none, without the best trade 166523.32 |
| Only trade when VNQ/SPX is above its SMA(50) | probe | Skip entries when the real estate ratio is below its SMA(50). | `vnq_days` 50, `vnq_mode` all_above | failed base_28: 7-year CAGR 12.32% not above 42.21%; 187 trades, net 31379.44, CAGR 12.32%, closed drawdown 11.29%, marked drawdown 19.93%, PF 2.6, losing years [2022], without the best trade 13340.31 |

## Decision

- **Ship: False** — no proposal passed every bar; the strategy stays as in round 0.6.0.
- Gate baseline: 706 trades, net 269,082.91, 42.21% a year, closed drawdown 14.86%, marked drawdown 18.95%.
- The paper forward test stays the gate: 40 closed paper trades, profit factor above 1.335.

## Limits

- In-sample research, not a promise. Paper only, no real money until the forward test passes.
- The gate's engine rows are lower than the 0.6.0 research replay because of the engine's 400-day volatility warmup and the per-coin soft brake; the bars are the baseline measured the same way.

