# Pre-registration H6 — TSMOM long-only on 20 perpetuals

**Fecha:** 2026-11-27
**Status:** frozen before deploying the simulator and before measuring.
**Hypothesis:** In crypto, an asset that rises in the last 4-12 weeks tends to
keep going up; a long-only portfolio that only holds assets with
positive trend captures the rise and stays out of the falls, with less
drawdown than buy and hold.

## Why would there be an advantage?

TSMOM is one of the few crypto anomalies with net evidence of costs
(Han, Kang & Ryu 2024: Sharpe 1.51 net with 15 bp per trade, 2013-2023,
vs 0.85 of the market; higher in 8 out of 10 years). The mechanism is overreaction
and flow of new entrants, not a classic risk premium. The short leg
lose money in crypto; that is why this hypothesis is **long-only**.

**Warning:** a long-only strategy can bypass absolute gates
only for beta. That is why a pre-registered benchmark gate is added: the net
it should outperform BTC buy-and-hold and the drawdown should be lower. Without that door, the
resultado no se acepta.

## Data

20 perpetuos USD-M, cierres diarios 2020-01-01/2026-10-31 (47.255 filas,
SHA-256 `53c169aa…`). It is the H5 panel; it is declared that **is not a dataset
new**, but a universe broader than that of H3 (7 symbols). Bias
survival: the 20 liquid names of 2026.

## Reglas exactas

| Campo | Regla |
|---|---|
| Universe | 20 perpetual; a symbol enters if it has a price and 28 days of history |
| Signal | 28-day return to Monday close |
| Entry | at Tuesday's close, only if the signal is > 0 |
| Output | at the close of the following Tuesday if the signal is no longer > 0 |
| Wallet | equal-weight between active assets; if there is none, 100% cash |
| Exhibition | 25,000 USD, long-only, no leverage |
| Rebalanceo | semanal (martes) |
| Costs | 7 sc per position and side |
| Capital | 25.000 USD |
| R | 1% of capital ($250) per trade |

## Variantes pre-registradas (5)

| ID | Lookback | Peso | Rebalanceo |
|---|---|---|---|
| **H6-28-EW** | 28 d | equal-weight | semanal |
| H6-60-EW | 60 d | equal-weight | semanal |
| H6-90-EW | 90 d | equal-weight | semanal |
| H6-28-IV | 28 d | inverso a volatilidad 20 d | semanal |
| H6-28-BI | 28 d | equal-weight | bisemanal |

The candidate is H6-28-EW: 4 weeks and equal-weight, the standard of the
literatura.

## Ventanas

| Bloque | Periodo | Uso |
|---|---|---|
| Desarrollo | 2020-01-01 / 2025-01-01 | PBO, DSR, estabilidad |
| Validation | 2025-01-01 / 2026-11-01 | Real OOS, once |
| Holdout | 2026-12-01 / 2027-05-31 | sellado |

## Puertas duras

| Criterio | Umbral |
|---|---:|
| Operaciones OOS | ≥ 100 |
| PF OOS | > 1,10 |
| Esperanza OOS | > 0,05 R |
| Coste ponderado | < 0,25 R |
| P&L sin top-5 | > 0 |
| **Net > BTC buy-and-hold** | yes |
| **Max DD < DD of BTC buy-and-hold** | yes |
| PBO | ≤ 0,20 |
| DSR | ≥ 0,95 |
| Stress 2× | PF > 1.00 |
| CPCV positivos | > 50 % |
| Entradas aleatorias | p < 0,05 |

The benchmark gate is added **before measuring** and is applied to all five
variants; You cannot choose the one that beats BTC later.

## Acceptance criteria

Pre-register in `master` before deploying, hashed data, rules and
frozen variants, no execution until closing this document.
