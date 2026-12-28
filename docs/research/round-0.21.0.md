# Round 0.21.0: new families (Hull moving average, Arnaud Legoux moving average, Chande momentum, Yang-Zhang volatility ratio, variance ratio, McGinley dynamic, XLY/XLP, XLE/XLV, TIP/TLT, GDX, EWG, turn of the month)

Paper research only. No account, no key, no order. The native research agent read the 0.6.0 book plus the earlier promotions (Chandelier exit and Know Sure Thing confirm), the memory of every earlier round (194 failed ideas) and the new journal features. The macro series come from Yahoo (XLY, XLP, XLE, XLV, TIP, TLT, GDX, EWG). The journal had no negative bucket for the new families, so the agent proposed no new idea; the round pre-registered one fixed probe per new family (12 probes: Only trade when the HMA slope is above 0, Only trade when the ALMA slope is above 0, Only trade when the Chande momentum is above 0, Only trade when the Yang-Zhang volatility ratio is below 1, Only trade when the variance ratio is above 1, Only trade when the McGinley slope is above 0, Only trade when XLY and XLP are above their SMA(50), Only trade when XLE and XLV are above their SMA(50), Only trade when TIP and TLT are above their SMA(50), Only trade when GDX is above its SMA(50), Only trade when EWG is above its SMA(50), Only trade in the turn of the month) and the strict gate tested all 12 on the 28 base coins with the real engine. None passed every bar, so the strategy stays as in round 0.6.0 plus the earlier promotions.

- Pre-registration: `docs/research/round-0.21.0-preregistration.md` (sha256 `b10de06a380773f5c98fdd87c21d5a5ee35b04375efae60c97d105cc63811346`)
- Full numbers: `docs/research/round-0.21.0-report.json` and `docs/research/round-0.21.0-strategy.md`
- Web research: `docs/research/round-0.21.0-research.md`
- Window: 2020-01-01 to 2026-12-01. The sealed holdout is not opened.

## What the agent read

- **The 0.6.0 book:** 868 trades, profit factor 2.294, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%, losing years none; without the best trade 474,883.00; 2024-2026 fresh 90,104.48; daily Sharpe 0.1406 over 563 days.
- **The deterministic attribution over the 868 closed trades:** top mistakes CCI: mid: 37 trades, 14% wins, -0.53 R each, PF 0.13, net -42,672.02; Return entropy: high: 6 trades, 17% wins, -0.47 R each, PF 0.16, net -3,256.43; VXN/VIX: mid: 9 trades, 22% wins, -0.41 R each, PF 0.10, net -1,470.73; top wins Donchian width: low: 15 trades, 47% wins, +5.39 R each, PF 14.97, net +228,361.19; Bollinger bandwidth: low: 47 trades, 32% wins, +1.79 R each, PF 4.97, net +229,699.65; funding and open interest: crowded long: 10 trades, 30% wins, +1.62 R each, PF 3.48, net +3,095.07.
- **The new family buckets in the same book:**
  - HMA slope: below: 442 trades, +0.11 R each, net +144,789.10; above: 426 trades, +0.67 R each, net +448,297.31.
  - ALMA slope: below: 443 trades, +0.11 R each, net +139,787.17; above: 425 trades, +0.67 R each, net +453,299.24.
  - Chande Momentum Oscillator: mid: 475 trades, +0.22 R each, net +175,314.38; low: 200 trades, +0.19 R each, net +32,739.58; high: 193 trades, +0.98 R each, net +385,032.45.
  - Yang-Zhang vol ratio: high: 345 trades, +0.41 R each, net +260,483.88; mid: 282 trades, +0.68 R each, net +315,254.70; low: 241 trades, -0.01 R each, net +17,347.83.
  - Variance ratio: mid: 555 trades, +0.31 R each, net +347,519.27; low: 258 trades, +0.60 R each, net +237,116.95; high: 55 trades, +0.09 R each, net +8,450.19.
  - McGinley slope: below: 443 trades, +0.11 R each, net +138,087.45; above: 425 trades, +0.67 R each, net +454,998.96.
  - Cyclicals vs defensives (XLY/XLP): above: 506 trades, +0.32 R each, net +363,056.73; below: 362 trades, +0.47 R each, net +230,029.68.
  - Energy vs health (XLE/XLV): below: 445 trades, +0.29 R each, net +202,327.54; above: 423 trades, +0.48 R each, net +390,758.87.
  - Inflation breakeven (TIP/TLT): above: 548 trades, +0.39 R each, net +394,899.11; below: 320 trades, +0.38 R each, net +198,187.30.
  - GDX vs SMA(50): above: 479 trades, +0.43 R each, net +424,336.21; below: 389 trades, +0.32 R each, net +168,750.20.
  - EWG vs SMA(50): above: 475 trades, +0.50 R each, net +429,585.37; below: 393 trades, +0.25 R each, net +163,501.04.
  - Turn of month: out: 756 trades, +0.42 R each, net +594,846.16; in: 112 trades, +0.16 R each, net -1,759.75.

## What was tested

| Proposal | Source | Rule | Params | Result |
|---|---|---|---|---|
| Only trade when the HMA slope is above 0 | probe | Skip entries when the Hull moving average slope is negative. | `hma_bars` 20, `hma_min` 0.0, `hma_mode` above | failed base_28: 7-year CAGR 35.87% not above 42.21%; 299 trades, net 188705.09, CAGR 35.87%, closed drawdown 9.78%, marked drawdown 19.23%, PF 3.13, losing years [2022], without the best trade 142741.37 |
| Only trade when the ALMA slope is above 0 | probe | Skip entries when the Arnaud Legoux moving average slope is negative. | `alma_bars` 21, `alma_min` 0.0, `alma_mode` above, `alma_offset` 0.85, `alma_sigma` 6.0 | failed base_28: 7-year CAGR 35.87% not above 42.21%; 295 trades, net 188648.39, CAGR 35.87%, closed drawdown 9.85%, marked drawdown 18.87%, PF 3.126, losing years [2022], without the best trade 142649.53 |
| Only trade when the Chande momentum is above 0 | probe | Skip entries when the 14-bar Chande momentum oscillator is below 0. | `cmo_bars` 14, `cmo_min` 0.0, `cmo_mode` above | failed base_28: 7-year CAGR 35.87% not above 42.21%; 295 trades, net 188648.39, CAGR 35.87%, closed drawdown 9.85%, marked drawdown 18.87%, PF 3.126, losing years [2022], without the best trade 142649.53 |
| Only trade when the Yang-Zhang volatility ratio is below 1 | probe | Skip entries when the 10-bar Yang-Zhang volatility is above the 50-bar Yang-Zhang volatility. | `yz_long` 50, `yz_mode` below, `yz_ratio` 1.0, `yz_short` 10 | failed base_28: 7-year CAGR 17.78% not above 42.21%; 332 trades, net 53602.33, CAGR 17.78%, closed drawdown 14.02%, marked drawdown 22.84%, PF 2.162, losing years [2022], without the best trade 39476.82 |
| Only trade when the variance ratio is above 1 | probe | Skip entries when the 100-bar variance ratio (5-bar returns against 1-bar returns) sits below 1. | `variance_ratio_bars` 100, `variance_ratio_min` 1.0, `variance_ratio_mode` above, `variance_ratio_step` 5 | failed base_28: 7-year CAGR 9.20% not above 42.21%; 231 trades, net 21293.36, CAGR 9.2%, closed drawdown 6.41%, marked drawdown 18.6%, PF 1.925, losing years [2022], without the best trade 18547.24 |
| Only trade when the McGinley slope is above 0 | probe | Skip entries when the McGinley dynamic slope is negative. | `mcginley_bars` 14, `mcginley_min` 0.0, `mcginley_mode` above | failed base_28: 7-year CAGR 35.87% not above 42.21%; 295 trades, net 188648.39, CAGR 35.87%, closed drawdown 9.85%, marked drawdown 18.87%, PF 3.126, losing years [2022], without the best trade 142649.53 |
| Only trade when XLY and XLP are above their SMA(50) | probe | Skip entries when the cyclicals/staples ratio (XLY/XLP) is below its SMA(50). | `cyclicals_days` 50, `cyclicals_mode` all_above | failed base_28: 7-year CAGR 16.51% not above 42.21%; 356 trades, net 47857.31, CAGR 16.51%, closed drawdown 15.81%, marked drawdown 17.36%, PF 2.066, losing years [2022], without the best trade 31632.97 |
| Only trade when XLE and XLV are above their SMA(50) | probe | Skip entries when the energy/health ratio (XLE/XLV) is below its SMA(50). | `energy_health_days` 50, `energy_health_mode` all_above | failed base_28: 7-year CAGR 23.86% not above 42.21%; 338 trades, net 86815.14, CAGR 23.86%, closed drawdown 13.93%, marked drawdown 16.57%, PF 2.592, losing years none, without the best trade 61500.29 |
| Only trade when TIP and TLT are above their SMA(50) | probe | Skip entries when the breakeven ratio (TIP/TLT) is below its SMA(50). | `breakeven_days` 50, `breakeven_mode` all_above | failed base_28: 7-year CAGR 21.56% not above 42.21%; 429 trades, net 73066.3, CAGR 21.56%, closed drawdown 14.28%, marked drawdown 23.24%, PF 2.049, losing years [2025], without the best trade 49788.59 |
| Only trade when GDX is above its SMA(50) | probe | Skip entries when the gold miners ETF is below its SMA(50). | `gdx_days` 50, `gdx_mode` all_above | failed base_28: 7-year CAGR 25.94% not above 42.21%; 351 trades, net 100661.85, CAGR 25.94%, closed drawdown 11.99%, marked drawdown 23.42%, PF 2.827, losing years [2022], without the best trade 74721.79 |
| Only trade when EWG is above its SMA(50) | probe | Skip entries when the Germany ETF is below its SMA(50). | `ewg_days` 50, `ewg_mode` all_above | failed base_28: 7-year CAGR 28.49% not above 42.21%; 327 trades, net 119538.84, CAGR 28.49%, closed drawdown 12.01%, marked drawdown 17.62%, PF 3.006, losing years none, without the best trade 91481.38 |
| Only trade in the turn of the month | probe | Skip entries outside the last 3 and the first 3 days of the month. | `turn_of_month_days` 3, `turn_of_month_mode` only | failed base_28: 7-year CAGR 2.77% not above 42.21%; 84 trades, net 5262.51, CAGR 2.77%, closed drawdown 7.61%, marked drawdown 15.48%, PF 1.867, losing years [2022, 2023, 2025], without the best trade 3604.5 |

## Decision

- **Ship: False** — no proposal passed every bar; the strategy stays as in round 0.6.0.
- Gate baseline: 706 trades, net 269,082.91, 42.21% a year, closed drawdown 14.86%, marked drawdown 18.95%.
- The paper forward test stays the gate: 40 closed paper trades, profit factor above 1.335.

## Limits

- In-sample research, not a promise. Paper only, no real money until the forward test passes.
- The gate's engine rows are lower than the 0.6.0 research replay because of the engine's 400-day volatility warmup and the per-coin soft brake; the bars are the baseline measured the same way.

