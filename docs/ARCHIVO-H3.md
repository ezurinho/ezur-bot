# Archivo H3 — momentum cross-sectional en perpetuos

**Verdict:** archived 2026-11-27. The candidate loses -30.9% in the
OOS validation (PF 0.70); the development benefit depended on five periods
and does not survive the change of regime.

## What was tested

Panel de 7 perpetuos USDT (BTC, ETH, BNB, XRP, ADA, LTC, LINK), 17.363 cierres
journals 2020-2026 (SHA-256 `c31a916a…`). On each rebalance, I long the 2 assets
with the best return of the last `L` days and short the 2 worst, equal weighted,
dollar-neutral, 1× gross (12.5% ​​per leg). Execution at the end of the day
Next, cost 7 sc per leg and side (5 sc taker + 2 sc slippage). Five
variantes pre-registradas; candidata H3-28-7.

## Development (2020-01-01 / 2025-01-01, 5.0 years)

| Variante | Periodos | Ops | Neto | CAGR | PF | DD | P&L sin top-5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 14/7 | 257 | 2.056 | +162,78 % | 21,31 % | 1,3523 | -53,76 % | +14.297,91 |
| **28/7** | **255** | **2.040** | **+31,65 %** | **5,65 %** | **1,1449** | **-56,79 %** | **-16.586,61** |
| 56/7 | 251 | 2.008 | -18,43 % | -3,99 % | 1,0233 | -67,84 % | -28.987,83 |
| 28/14 | 127 | 1.016 | +65,32 % | 10,57 % | 1,3174 | -52,33 % | -18.603,24 |
| 28/7/3 | 252 | 3.024 | +54,06 % | 9,02 % | 1,1991 | -32,48 % | -3.121,35 |

## OOS Validation (2025-01-01 / 2026-11-01, 1.83 years)

| Variante | Periodos | Ops | Neto | CAGR | PF | DD | P&L sin top-5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 14/7 | 93 | 744 | +0,79 % | 0,43 % | 1,0468 | -27,49 % | -7.528,49 |
| **28/7** | **91** | **728** | **-30,92 %** | **-18,29 %** | **0,7046** | **-35,05 %** | **-13.417,41** |
| 56/7 | 87 | 696 | -28,96 % | -17,03 % | 0,6792 | -31,40 % | -12.530,62 |
| 28/14 | 46 | 368 | -43,02 % | -26,44 % | 0,4737 | -46,10 % | -16.311,45 |
| 28/7/3 | 91 | 1.092 | -22,21 % | -12,81 % | 0,7394 | -28,00 % | -10.084,35 |

## Puertas (candidata)

| Puerta | Umbral | Resultado | Estado |
|---|---:|---:|---|
| Operaciones OOS | ≥ 100 | 728 | pasa |
| PF OOS | > 1,10 | 0,7046 | **falla** |
| Esperanza OOS | > 0,05 R | -0,0447 R | **falla** |
| Coste ponderado | < 0,25 R | 0,0063 R | pasa |
| P&L sin top-5 | > 0 | -13.417,41 | **falla** |
| PBO | ≤ 0,20 | no ejecutado | PF OOS ya falla |
| DSR | ≥ 0,95 | no ejecutado | PF OOS ya falla |
| Stress 2× | PF > 1.00 | not executed | PF OOS already fails |
| CPCV positivos | > 50 % | no ejecutado | PF OOS ya falla |
| Entradas aleatorias | p < 0,05 | no ejecutado | PF OOS ya falla |

## Lectura

- **The crypto momentum has run out.** The 2020-2024 development was +5.65% annually with
  DD -57% and the entire P&L in five periods; in 2025-2026 the long-short loses
  -30.9%. The 2020-2021 alt-season regime was not repeated.
- **Rotation is not the problem.** The cost is 0.0063 R per operation, very much
  below 0.25 R; the gross is already negative in OOS. It's not friction, it's a sign.
- **Concentration gives it away.** Removing the five best periods leaves the
  development at -16,586 USD: the "advantage" was five streaks, not a premium
  stable. The 14/7 variant is the only one that does not lose in OOS, but its PF 1,047
  It does not reach 1.10 and its P&L without top-5 is -7,528.
- **Sesgos declarados:** universo elegido por liquidez de 2020 (supervivencia),
  unmodeled funding and execution at close of the next day. The three
  they would push the result up, not down.

## Artefactos

- Pre-registration: `docs/PRE-REGISTRO-H3.md`.
- Simulador: `server/momentum.py`; pruebas: `tests/test_momentum.py`.
- Panel: `data/momentum/perp_1d_panel.csv` (`c31a916a…` hash).
- Salidas: `data/h3_dev.txt`, `data/h3_val.txt`.
