# Pre-registration H5 — cross-sectional funding carry

**Fecha:** 2026-11-27
**Status:** frozen before deploying the simulator and before measuring.
**Hypothesis:** Perpetuals with very high funding are loaded with longs
leveraged and pay to maintain that position; those with low or negative funding
They are loaded with shorts. A long dollar-neutral wallet of seconds and
short of the former charges that premium, if the relative price does not move in
against more than what the funding pays.

## Why would there be an advantage?

Funding is a cash payment between longs and shorts, not a commission. When the
long side becomes saturated, funding rises to compensate the short side for the risk
of squeeze; when the short side becomes saturated, it goes down. The premium exists due to a shortage of
arbitrage capital and retail leverage, and is dollar-neutral: no
It depends on the market beta. The literature documents it (BIS WP 1087;
Franz-Schmeling 2021) and warns of two things that this pre-registration assumes:
the carry level no longer pays and high funding can be a sign of momentum, not
of reversal.

## Data

20 perpetuos USD-M de Binance, 2020-01-01/2026-10-31: 141.980 pagos de funding
(8 h) y 47.255 cierres diarios. SHA-256 funding `36956d1c…`, cierres
`53c169aa…`. Universo elegido por liquidez de 2026: **sesgo de supervivencia
declarado**; no incluye perpetuos deslistados.

## Reglas exactas

| Campo | Regla |
|---|---|
| Universe by week | symbols with ≥ 90 days of funding and price on date |
| Signal | average of daily funding for the last 7 days, standardized against its 90-day average/deviation |
| Eligibility | at least 10 symbols; if there is less, the previous portfolio is maintained |
| Wallet | long the bottom quintile of signal, short the top, same notional by position |
| Exhibition | 25,000 USD gross (12,500 long / 12,500 short), dollar-neutral |
| Rebalancing | Monday at UTC close; stays for a week |
| Execution | at the close of Monday, with the sign of Sunday |
| Funding | se cobra/paga en cada evento de 8 h; corto recibe funding positivo |
| Costs | 6 sc per position and side (5 sc taker + 1 sc slippage) |
| Capital | 25.000 USD; sin apalancamiento |
| R | 1% of capital ($250) per trade |

## Variantes pre-registradas (5)

| ID | Quintile | Signal | Rebalancing |
|---|---|---|---|
| **H5-Q20-Z90-W** | 20 % | z-score 90 d | semanal |
| H5-Q30-Z90-W | 30 % | z-score 90 d | semanal |
| H5-Q20-RAW-W | 20 % | funding medio 7 d sin z | semanal |
| H5-Q20-Z90-D | 20 % | z-score 90 d | diario |
| H5-Q20-Z30-W | 20 % | z-score 30 d | semanal |

The candidate is the first: quintile, 90-day z-score and weekly rebalancing,
which is the version with the least documented fragility.

## Ventanas

| Bloque | Periodo | Uso |
|---|---|---|
| Desarrollo | 2020-01-01 / 2025-01-01 | PBO, DSR, estabilidad |
| Validation | 2025-01-01 / 2026-11-01 | Real OOS, once |
| Holdout | 2026-12-01 / 2027-05-31 | sellado |

## Hard doors (those in the plan, unchanged)

| Criterio | Umbral |
|---|---:|
| Operaciones OOS | ≥ 100 |
| PF OOS | > 1,10 |
| Esperanza OOS | > 0,05 R |
| Coste ponderado | < 0,25 R |
| PBO | ≤ 0,20 |
| DSR | ≥ 0,95 |
| Stress 2× | PF > 1.00 |
| CPCV positivos | > 50 % |
| Entradas aleatorias | p < 0,05 |
| P&L sin top-5 | > 0 |

## Mandatory diagnosis: price vs funding

The literature warns that a "carry" can be positive funding offset by
a greater relative price loss. That is why the simulator reports separately
the price P&L, the funding and the costs. If the net depends on the funding
but the relative price exceeds it on the contrary, it is not accepted as a carry although the
PF salga alto.

## Acceptance criteria

Pre-register in `master` before deploying, hashed data, rules and
frozen variants, no execution until closing this document.
