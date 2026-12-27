# Round 0.18.0: new families (Elder Ray, True Strength Index, Schaff Trend Cycle, Connors RSI, Ultimate Oscillator, KAMA slope, DBC, XLE, FXI, AUDJPY, JNK, XLU)

Paper research only. No account, no key, no order. The native research agent read the 0.6.0 book plus the earlier promotions (Chandelier exit and Know Sure Thing confirm), the memory of every earlier round (136 failed ideas) and the new journal features. The macro series come from Yahoo (DBC, XLE, FXI, AUDJPY, JNK, XLU). The journal had no negative bucket for the new families, so the agent proposed no new idea; the round pre-registered one fixed probe per new family (12 probes: Elder Ray confirms the trade, True Strength Index confirms the trade, Schaff Trend Cycle confirms the trade, Connors RSI stays below 70, Ultimate Oscillator confirms the trade, Only trade when KAMA is rising, Only trade when DBC is above its SMA(50), Only trade when XLE is above its SMA(50), Only trade when FXI is above its SMA(50), Only trade when AUDJPY is above its SMA(50), Only trade when JNK is above its SMA(50), Only trade when XLU is below its SMA(50)) and the strict gate tested all 12 on the 28 base coins with the real engine. None passed every bar, so the strategy stays as in round 0.6.0 plus the earlier promotions.

- Pre-registration: `docs/research/round-0.18.0-preregistration.md` (sha256 `163795bf32548c7523396646b31b1c7f05841eb16543732badbce7deedcc1c05`)
- Full numbers: `docs/research/round-0.18.0-report.json` and `docs/research/round-0.18.0-strategy.md`
- Web research: `docs/research/round-0.18.0-research.md`
- Window: 2020-01-01 to 2026-12-01. The sealed holdout is not opened.

## What the agent read

- **The 0.6.0 book:** 868 trades, profit factor 2.294, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%, losing years none; without the best trade 474,883.00; 2024-2026 fresh 90,104.48; daily Sharpe 0.1406 over 563 days.
- **The deterministic attribution over the 868 closed trades:** top mistakes CCI: mid: 37 trades, 14% wins, -0.53 R each, PF 0.13, net -42,672.02; Return entropy: high: 6 trades, 17% wins, -0.47 R each, PF 0.16, net -3,256.43; VXN/VIX: mid: 9 trades, 22% wins, -0.41 R each, PF 0.10, net -1,470.73; top wins funding and open interest: crowded long: 10 trades, 30% wins, +1.62 R each, PF 3.48, net +3,095.07; close streak: none: 6 trades, 17% wins, +1.26 R each, PF 11.27, net +14,553.09; month: November: 69 trades, 35% wins, +1.16 R each, PF 9.39, net +197,699.70.
- **The new family buckets in the same book:**
  - Twiggs Money Flow: no bucket with enough trades.
  - Bollinger bandwidth: no bucket with enough trades.
  - Donchian width: no bucket with enough trades.
  - Chaikin volatility: no bucket with enough trades.
  - Market Facilitation Index: no bucket with enough trades.
  - Vertical Horizontal Filter: no bucket with enough trades.
  - MSTR vs SMA(50): no bucket with enough trades.
  - COIN vs SMA(50): no bucket with enough trades.
  - IWM vs SMA(50): no bucket with enough trades.
  - VGK vs SMA(50): no bucket with enough trades.
  - UNG vs SMA(50): no bucket with enough trades.
  - USDCAD vs SMA(50): no bucket with enough trades.

## What was tested

| Proposal | Source | Rule | Params | Result |
|---|---|---|---|---|
| Elder Ray confirms the trade | probe | Longs need Bull Power above 0 and Bear Power above 0; shorts need both below 0. | `elder_ray_mode` confirm | failed base_28: 7-year CAGR 39.15% not above 42.21%; 660 trades, net 227492.79, CAGR 39.15%, closed drawdown 12.96%, marked drawdown 21.67%, PF 2.201, losing years none, without the best trade 179161.5 |
| True Strength Index confirms the trade | probe | Longs need the TSI (25, 13) above its signal line; shorts need it below. | `tsi_mode` confirm | failed base_28: closed drawdown 14.87% deeper than 14.86%; 706 trades, net 269883.57, CAGR 42.27%, closed drawdown 14.87%, marked drawdown 18.96%, PF 2.167, losing years none, without the best trade 209823.04 |
| Schaff Trend Cycle confirms the trade | probe | Longs need the STC above 25; shorts need it below 75. | `stc_high` 75.0, `stc_low` 25.0, `stc_mode` confirm | failed base_28: 7-year CAGR 41.39% not above 42.21%; 696 trades, net 257387.46, CAGR 41.39%, closed drawdown 14.87%, marked drawdown 19.32%, PF 2.147, losing years none, without the best trade 199513.19 |
| Connors RSI stays below 70 | probe | Skip entries when Connors RSI sits above 70. | `connors_max` 70.0, `connors_mode` below | failed base_28: 7-year CAGR 7.00% not above 42.21%; 359 trades, net 15139.58, CAGR 7.0%, closed drawdown 8.26%, marked drawdown 16.35%, PF 1.526, losing years [2021, 2025], without the best trade 13055.88 |
| Ultimate Oscillator confirms the trade | probe | Longs need the Ultimate Oscillator above 50; shorts need it below 50. | `uo_mid` 50.0, `uo_mode` confirm | failed base_28: 7-year CAGR 42.21% not above 42.21%; 706 trades, net 269082.91, CAGR 42.21%, closed drawdown 14.86%, marked drawdown 18.95%, PF 2.165, losing years none, without the best trade 209119.74 |
| Only trade when KAMA is rising | probe | Skip entries when the KAMA slope over the last bar is not positive. | `kama_min` 0.0, `kama_mode` above | failed base_28: 7-year CAGR 35.87% not above 42.21%; 295 trades, net 188648.39, CAGR 35.87%, closed drawdown 9.85%, marked drawdown 18.87%, PF 3.126, losing years [2022], without the best trade 142649.53 |
| Only trade when DBC is above its SMA(50) | probe | Skip entries when the broad commodity ETF is below its SMA(50). | `dbc_days` 50, `dbc_mode` all_above | failed base_28: 7-year CAGR 23.28% not above 42.21%; 393 trades, net 83200.91, CAGR 23.28%, closed drawdown 13.42%, marked drawdown 17.57%, PF 2.31, losing years none, without the best trade 59949.93 |
| Only trade when XLE is above its SMA(50) | probe | Skip entries when the energy ETF is below its SMA(50). | `xle_days` 50, `xle_mode` all_above | failed base_28: 7-year CAGR 27.64% not above 42.21%; 402 trades, net 112996.25, CAGR 27.64%, closed drawdown 15.8%, marked drawdown 17.88%, PF 2.236, losing years none, without the best trade 80725.21 |
| Only trade when FXI is above its SMA(50) | probe | Skip entries when the China large-cap ETF is below its SMA(50). | `fxi_days` 50, `fxi_mode` all_above | failed base_28: 7-year CAGR 28.93% not above 42.21%; 249 trades, net 123023.55, CAGR 28.93%, closed drawdown 13.09%, marked drawdown 16.24%, PF 3.529, losing years [2021], without the best trade 94424.7 |
| Only trade when AUDJPY is above its SMA(50) | probe | Skip entries when the Australian dollar against the yen is below its SMA(50). | `audjpy_days` 50, `audjpy_mode` all_above | failed base_28: 7-year CAGR 19.63% not above 42.21%; 442 trades, net 62643.32, CAGR 19.63%, closed drawdown 17.36%, marked drawdown 25.24%, PF 1.965, losing years [2025], without the best trade 42915.88 |
| Only trade when JNK is above its SMA(50) | probe | Skip entries when the high yield bond ETF is below its SMA(50). | `jnk_days` 50, `jnk_mode` all_above | failed base_28: 7-year CAGR 29.70% not above 42.21%; 312 trades, net 129318.7, CAGR 29.7%, closed drawdown 11.89%, marked drawdown 19.07%, PF 3.12, losing years [2022], without the best trade 96236.82 |
| Only trade when XLU is below its SMA(50) | probe | Skip entries when the utilities ETF is above its SMA(50). | `xlu_days` 50, `xlu_mode` all_below | failed base_28: 7-year CAGR 23.52% not above 42.21%; 263 trades, net 84702.28, CAGR 23.52%, closed drawdown 11.27%, marked drawdown 20.26%, PF 3.464, losing years [2025], without the best trade 60974.06 |

## Decision

- **Ship: False** — no proposal passed every bar; the strategy stays as in round 0.6.0.
- Gate baseline: 706 trades, net 269,082.91, 42.21% a year, closed drawdown 14.86%, marked drawdown 18.95%.
- The paper forward test stays the gate: 40 closed paper trades, profit factor above 1.335.

## Limits

- In-sample research, not a promise. Paper only, no real money until the forward test passes.
- The gate's engine rows are lower than the 0.6.0 research replay because of the engine's 400-day volatility warmup and the per-coin soft brake; the bars are the baseline measured the same way.

