# Pre-registro H7 — desequilibrio de flujo de taker

**Fecha:** 2026-11-27
**Status:** frozen before deploying the simulator and before measuring.
**Hypothesis:** when the aggressive purchase (taker buy) dominates the volume of a
perpetual for several days, the price tends to continue rising in the
next 1-3 days; When aggressive selling dominates, it tends to continue going down.
A long dollar-neutral portfolio of high cash flows and short of low cash flows
that continuation after costs and funding.

## Why would there be an advantage?

Taker flow is information that the daily price does not contain: it measures who
crossed the spread and in what direction, not just where the candle closed. literature
encuentra poder predictivo real a horizontes cortos (Anastasopoulos et al.
2026: 0.2% daily and 0.9% weekly for 1 lagged order flow deviation),
but warns that at high frequencies the edge is on the order of cost. This
hypothesis tests it at 1-3 days, which is the most favorable horizon for a bot
slow, and with a diversified portfolio of 20 names.

**New data:** total volume and `taker_buy_base` per daily candle, fields that do not
se usaron en H1-H6. 47.255 barras de 20 perpetuos USD-M, 2020-01-01/2026-10-31,
SHA-256 `baa1a7bd…`; zero zero volumes.

## Reglas exactas

| Campo | Regla |
|---|---|
| Universe | 20 perpetual USD-M; eligible if your 20-day average notional ≥ 5M USD |
| Signal | `flujo = taker_buy_base / volume`; 20-day z-score; average of the last 3 z |
| Signal moment | closing of day t-1 |
| Entry | t-day close, never with signal price |
| Wallet | long of the upper quintile of flow, short of the lower, same notional |
| Exhibition | 25,000 USD gross (12,500 long / 12,500 short), dollar-neutral |
| Rebalancing | every 3 days at closing |
| Funding | se cobra/paga en cada evento de 8 h; corto recibe funding positivo |
| Costs | 6 sc per position and side (5 sc taker + 1 sc slippage) |
| Capital | 25.000 USD; sin apalancamiento |
| R | 1% of capital ($250) per trade |

## Variantes pre-registradas (5)

| ID | Signal | Rebalancing | Wallet |
|---|---|---|---|
| **H7-Z20-3D** | z 20 d, mean 3 d | 3 days | quintiles |
| H7-Z5-1D | z 5 d, media 1 d | diario | quintiles |
| H7-Z60-3D | z 60 d, mean 3 d | 3 days | quintiles |
| H7-Z20-3D-T | z 20 d, mean 3 d | 3 days | terciles |
| H7-BTC-TS | z 20 d of BTC | 1 day | long BTC if z>1, else cash |

The candidate is H7-Z20-3D: 20 days of z-score, 3-day average and rebalancing
every 3 days. He was not chosen based on results; It is the midpoint between daily noise and
coste.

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

## Sesgos declarados

- Survival: the 20 names are the liquids of 2026.
- Taker flow is added per candle, not book order flow; does not distinguish
  large orders from small.
- Funding is included; Without it, the perpetual long-short would be incomplete.
- The estimated cost is high (8 positions every 3 days): if the gross does not exceed
  friction, is archived without looking for a threshold that saves it.

## Acceptance criteria

Pre-register in `master` before deploying, hashed data, rules and
frozen variants, no execution until closing this document. The measure
It is done in the session of 2026-11-30 and the result is filed on the same day.
