# Round 0.24.0: new families (FRAMA, PPO, SMI, PFE, Renko, Chande forecast oscillator, options expiration week, SOXX/ITB/XRT/EWZ, MARA)

Paper research only. No account, no key, no order. The native research agent read the 0.6.0 book plus the earlier promotions (Chandelier exit and Know Sure Thing confirm), the memory of every earlier round (230 failed ideas) and the new journal features. The macro series come from Yahoo (SOXX, ITB, XRT, EWZ, MARA, XLC, XLI, XLB, IBIT, VNQ, VTV, VUG, QQQ, XBI, KRE, XLY, XLP, XLE, XLV, TIP, TLT, GDX, EWG). The journal had no negative bucket for the new families, so the agent proposed no new idea; the round pre-registered one fixed probe per new family (12 probes: Only trade when the FRAMA slope is above 0, Only trade when the PPO histogram is above 0, Only trade when the SMI is above 0, Only trade when the PFE is above 0, Only trade when the Renko brick is up, Only trade when the Chande forecast oscillator is above 0, Skip the options expiration week, Only trade when SOXX/SPX is above its SMA(50), Only trade when ITB/SPX is above its SMA(50), Only trade when XRT/SPX is above its SMA(50), Only trade when EWZ/SPX is above its SMA(50), Only trade when MARA is above its SMA(50)) and the strict gate tested all 12 on the 28 base coins with the real engine. None passed every bar, so the strategy stays as in round 0.6.0 plus the earlier promotions.

- Pre-registration: `docs/research/round-0.24.0-preregistration.md` (sha256 `bd73f1564bc196d9e8987f5b5a22abe534824630b52b4947ebb4b0c209f84761`)
- Full numbers: `docs/research/round-0.24.0-report.json` and `docs/research/round-0.24.0-strategy.md`
- Web research: `docs/research/round-0.24.0-research.md`
- Window: 2020-01-01 to 2026-12-01. The sealed holdout is not opened.

## What the agent read

- **The 0.6.0 book:** 868 trades, profit factor 2.294, net 593,086.23, 7-year CAGR 58.13%, closed drawdown 13.38%, marked drawdown 14.00%, losing years none; without the best trade 474,883.00; 2024-2026 fresh 90,104.48; daily Sharpe 0.1406 over 563 days.
- **The deterministic attribution over the 868 closed trades:** top mistakes CCI: mid: 37 trades, 14% wins, -0.53 R each, PF 0.13, net -42,672.02; Return entropy: high: 6 trades, 17% wins, -0.47 R each, PF 0.16, net -3,256.43; VXN/VIX: mid: 9 trades, 22% wins, -0.41 R each, PF 0.10, net -1,470.73; top wins Donchian width: low: 15 trades, 47% wins, +5.39 R each, PF 14.97, net +228,361.19; Bollinger bandwidth: low: 47 trades, 32% wins, +1.79 R each, PF 4.97, net +229,699.65; funding and open interest: crowded long: 10 trades, 30% wins, +1.62 R each, PF 3.48, net +3,095.07.
- **The new family buckets in the same book:**
  - FRAMA slope: below: 448 trades, +0.23 R each, net +246,964.56; above: 420 trades, +0.54 R each, net +346,121.85.
  - PPO histogram: below: 447 trades, +0.10 R each, net +129,645.65; above: 421 trades, +0.69 R each, net +463,440.76.
  - SMI: above: 396 trades, +0.69 R each, net +454,900.93; below: 388 trades, +0.12 R each, net +78,053.67; mid: 84 trades, +0.17 R each, net +60,131.81.
  - PFE: below: 442 trades, +0.11 R each, net +147,113.49; above: 426 trades, +0.67 R each, net +445,972.92.
  - Renko brick: down: 440 trades, +0.27 R each, net +273,110.81; up: 427 trades, +0.50 R each, net +320,392.82; none: 1 trades, -0.63 R each, net -417.22.
  - Chande forecast oscillator: below: 448 trades, +0.55 R each, net +378,640.76; above: 420 trades, +0.20 R each, net +214,445.65.
  - Options expiration week: normal: 674 trades, +0.34 R each, net +346,576.40; opex: 194 trades, +0.52 R each, net +246,510.01.
  - SOXX/SPX vs SMA50: above: 522 trades, +0.37 R each, net +217,484.06; below: 346 trades, +0.41 R each, net +375,602.35.
  - ITB/SPX vs SMA50: below: 480 trades, +0.41 R each, net +449,989.73; above: 388 trades, +0.35 R each, net +143,096.68.
  - XRT/SPX vs SMA50: below: 503 trades, +0.33 R each, net +307,162.14; above: 365 trades, +0.46 R each, net +285,924.27.
  - EWZ/SPX vs SMA50: below: 516 trades, +0.49 R each, net +536,398.88; above: 352 trades, +0.22 R each, net +56,687.53.
  - MARA vs SMA50: above: 435 trades, +0.31 R each, net +170,325.38; below: 433 trades, +0.46 R each, net +422,761.03.

## What was tested

| Proposal | Source | Rule | Params | Result |
|---|---|---|---|---|
| Only trade when the FRAMA slope is above 0 | probe | Skip entries when the 16-bar Fractal Adaptive Moving Average slope is negative. | `frama_bars` 16, `frama_mode` above | failed base_28: 7-year CAGR 33.83% not above 42.21%; 344 trades, net 167200.2, CAGR 33.83%, closed drawdown 10.42%, marked drawdown 20.0%, PF 2.955, losing years [2022], without the best trade 123798.38 |
| Only trade when the PPO histogram is above 0 | probe | Skip entries when the Percentage Price Oscillator histogram is negative. | `ppo_fast` 12, `ppo_mode` above, `ppo_signal` 9, `ppo_slow` 26 | failed base_28: 7-year CAGR 35.86% not above 42.21%; 297 trades, net 188633.67, CAGR 35.86%, closed drawdown 9.83%, marked drawdown 18.95%, PF 3.126, losing years [2022], without the best trade 142713.64 |
| Only trade when the SMI is above 0 | probe | Skip entries when the Stochastic Momentum Index is below 0. | `smi_bars` 14, `smi_min` 0.0, `smi_mode` above, `smi_smooth` 3 | failed base_28: 7-year CAGR 35.83% not above 42.21%; 301 trades, net 188293.66, CAGR 35.83%, closed drawdown 9.86%, marked drawdown 18.99%, PF 3.107, losing years [2022], without the best trade 142359.66 |
| Only trade when the PFE is above 0 | probe | Skip entries when the Polarized Fractal Efficiency is negative. | `pfe_bars` 10, `pfe_min` 0.0, `pfe_mode` above | failed base_28: 7-year CAGR 35.87% not above 42.21%; 295 trades, net 188648.39, CAGR 35.87%, closed drawdown 9.85%, marked drawdown 18.87%, PF 3.126, losing years [2022], without the best trade 142649.53 |
| Only trade when the Renko brick is up | probe | Skip entries when the last Renko brick is down. | `renko_atr` 1.0, `renko_mode` up | failed base_28: 7-year CAGR 35.87% not above 42.21%; 295 trades, net 188648.39, CAGR 35.87%, closed drawdown 9.85%, marked drawdown 18.87%, PF 3.126, losing years [2022], without the best trade 142649.53 |
| Only trade when the Chande forecast oscillator is above 0 | probe | Skip entries when the 14-bar Chande Forecast Oscillator is negative. | `cfo_bars` 14, `cfo_min` 0.0, `cfo_mode` above | failed base_28: 7-year CAGR 11.51% not above 42.21%; 376 trades, net 28580.99, CAGR 11.51%, closed drawdown 8.33%, marked drawdown 16.41%, PF 1.856, losing years [2025], without the best trade 20711.02 |
| Skip the options expiration week | probe | Skip entries in the Monday to Friday week of the third Friday of the month. | `opex_mode` skip | failed base_28: 7-year CAGR 23.57% not above 42.21%; 572 trades, net 85001.59, CAGR 23.57%, closed drawdown 14.19%, marked drawdown 19.15%, PF 1.683, losing years none, without the best trade 64943.54 |
| Only trade when SOXX/SPX is above its SMA(50) | probe | Skip entries when the semiconductor ratio is below its SMA(50). | `soxx_days` 50, `soxx_mode` all_above | failed base_28: 7-year CAGR 18.98% not above 42.21%; 359 trades, net 59394.64, CAGR 18.98%, closed drawdown 11.95%, marked drawdown 18.79%, PF 1.906, losing years none, without the best trade 39212.1 |
| Only trade when ITB/SPX is above its SMA(50) | probe | Skip entries when the home construction ratio is below its SMA(50). | `itb_days` 50, `itb_mode` all_above | failed base_28: 7-year CAGR 14.52% not above 42.21%; 279 trades, net 39581.22, CAGR 14.52%, closed drawdown 10.96%, marked drawdown 17.67%, PF 2.041, losing years [2024], without the best trade 19275.21 |
| Only trade when XRT/SPX is above its SMA(50) | probe | Skip entries when the retail ratio is below its SMA(50). | `xrt_days` 50, `xrt_mode` all_above | failed base_28: 7-year CAGR 16.96% not above 42.21%; 239 trades, net 49855.51, CAGR 16.96%, closed drawdown 12.41%, marked drawdown 22.95%, PF 2.269, losing years [2022], without the best trade 37790.68 |
| Only trade when EWZ/SPX is above its SMA(50) | probe | Skip entries when the Brazil ratio is below its SMA(50). | `ewz_days` 50, `ewz_mode` all_above | failed base_28: 7-year CAGR 2.96% not above 42.21%; 261 trades, net 5672.82, CAGR 2.96%, closed drawdown 14.01%, marked drawdown 20.03%, PF 1.253, losing years [2022, 2024], without the best trade 3703.19 |
| Only trade when MARA is above its SMA(50) | probe | Skip entries when the crypto miner MARA is below its SMA(50). | `mara_days` 50, `mara_mode` all_above | failed base_28: 7-year CAGR 15.22% not above 42.21%; 305 trades, net 42416.59, CAGR 15.22%, closed drawdown 11.83%, marked drawdown 19.56%, PF 2.083, losing years none, without the best trade 29435.18 |

## Decision

- **Ship: False** — research only: no proposal passed every bar; the paper test strategy stays as it is.
- Gate baseline: 706 trades, net 269,082.91, 42.21% a year, closed drawdown 14.86%, marked drawdown 18.95%.
- The paper forward test stays the gate: 40 closed paper trades, profit factor above 1.335.

## Limits

- In-sample research, not a promise. Paper only, no real money until the forward test passes.
- The gate's engine rows are lower than the 0.6.0 research replay because of the engine's 400-day volatility warmup and the per-coin soft brake; the bars are the baseline measured the same way.

