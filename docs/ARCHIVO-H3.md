# H3 file — cross-sectional momentum on perpetuals

**Verdict:** archived 2026-11-27. The candidate loses -30.9% in the
OOS validation (PF 0.70); the development benefit depended on five periods
and does not survive the change of regime.

## What was tested

Panel of 7 USDT perpetuals (BTC, ETH, BNB, XRP, ADA, LTC, LINK), 17,363 daily
closes 2020-2026 (SHA-256 `c31a916a…`). On each rebalance, it goes long the 2 assets
with the best return of the last `L` days and short the 2 worst, equal weighted,
dollar-neutral, 1× gross (12.5% per leg). Execution at the end of the next
day, cost 7 bp per leg and side (5 bp taker + 2 bp slippage). Five
pre-registered variants; candidate H3-28-7.

## Development (2020-01-01 / 2025-01-01, 5.0 years)

| Variant | Periods | Trades | Net | CAGR | PF | DD | P&L without top-5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 14/7 | 257 | 2.056 | +162,78 % | 21,31 % | 1,3523 | -53,76 % | +14.297,91 |
| **28/7** | **255** | **2.040** | **+31,65 %** | **5,65 %** | **1,1449** | **-56,79 %** | **-16.586,61** |
| 56/7 | 251 | 2.008 | -18,43 % | -3,99 % | 1,0233 | -67,84 % | -28.987,83 |
| 28/14 | 127 | 1.016 | +65,32 % | 10,57 % | 1,3174 | -52,33 % | -18.603,24 |
| 28/7/3 | 252 | 3.024 | +54,06 % | 9,02 % | 1,1991 | -32,48 % | -3.121,35 |

## OOS Validation (2025-01-01 / 2026-11-01, 1.83 years)

| Variant | Periods | Trades | Net | CAGR | PF | DD | P&L without top-5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 14/7 | 93 | 744 | +0,79 % | 0,43 % | 1,0468 | -27,49 % | -7.528,49 |
| **28/7** | **91** | **728** | **-30,92 %** | **-18,29 %** | **0,7046** | **-35,05 %** | **-13.417,41** |
| 56/7 | 87 | 696 | -28,96 % | -17,03 % | 0,6792 | -31,40 % | -12.530,62 |
| 28/14 | 46 | 368 | -43,02 % | -26,44 % | 0,4737 | -46,10 % | -16.311,45 |
| 28/7/3 | 91 | 1.092 | -22,21 % | -12,81 % | 0,7394 | -28,00 % | -10.084,35 |

## Gates (candidate)

| Gate | Threshold | Result | Status |
|---|---:|---:|---|
| OOS trades | ≥ 100 | 728 | pass |
| PF OOS | > 1,10 | 0,7046 | **fail** |
| OOS expectancy | > 0,05 R | -0,0447 R | **fail** |
| Weighted cost | < 0,25 R | 0,0063 R | pass |
| P&L without top-5 | > 0 | -13.417,41 | **fail** |
| PBO | ≤ 0,20 | not run | OOS PF already fails |
| DSR | ≥ 0,95 | not run | OOS PF already fails |
| Stress 2× | PF > 1.00 | not executed | PF OOS already fails |
| Positive CPCV | > 50 % | not run | OOS PF already fails |
| Random entries | p < 0,05 | not run | OOS PF already fails |

## Reading

- **The crypto momentum has run out.** The 2020-2024 development was +5.65% annually with
  DD -57% and the entire P&L in five periods; in 2025-2026 the long-short loses
  -30.9%. The 2020-2021 alt-season regime was not repeated.
- **Rotation is not the problem.** The cost is 0.0063 R per operation, very much
  below 0.25 R; the gross is already negative in OOS. It's not friction, it's a sign.
- **Concentration gives it away.** Removing the five best periods leaves the
  development at -16,586 USD: the "advantage" was five streaks, not a premium
  stable. The 14/7 variant is the only one that does not lose in OOS, but its PF 1.047
  does not reach 1.10 and its P&L without top-5 is -7,528.
- **Declared biases:** universe chosen by 2020 liquidity (survivorship),
  unmodeled funding and execution at the close of the next day. All three
  would push the result up, not down.

## Artifacts

- Pre-registration: `docs/PRE-REGISTRO-H3.md`.
- Simulator: `server/momentum.py`; tests: `tests/test_momentum.py`.
- Panel: `data/momentum/perp_1d_panel.csv` (`c31a916a…` hash).
- Outputs: `data/h3_dev.txt`, `data/h3_val.txt`.
