# Pre-registration H3 — cross-sectional momentum on perpetuals

**Fecha:** 2026-11-27
**Status:** frozen before deploying the simulator and before measuring.
**Hypothesis:** within liquid perpetuals, the assets with the best return
from the last 2-8 weeks they continue to outperform the worst; a long-short
dollar-neutral captures that continuation after costs.

## Why would there be an advantage?

Crypto literature finds continuation of returns to horizons of
1-4 weeks (Liu, Tsyvinski, & Wu, 2022; Liu & Tsyvinski, 2021): attention
limited and staggered adoption mean that news is incorporated slowly,
and the retail flow reinforces the winners. It is an attention risk premium,
not a prophecy: it may disappear when the market matures or when the cost
of rotation exceeds the continuation.

**New data:** This hypothesis does not use the H1/H2 BTC dataset. Use a panel
de 7 perpetuos USDT de Binance (BTC, ETH, BNB, XRP, ADA, LTC, LINK), 17.363
cierres diarios 2020-01-01/2026-10-31, SHA-256 `c31a916a…`. El universo se fija
for 2020 liquidity, not for the survivors of 2026; even so there is bias
supervivencia y se declara.

## Reglas exactas

| Campo | Regla |
|---|---|
| Universo | 7 perpetuos USDT: BTC, ETH, BNB, XRP, ADA, LTC, LINK |
| Signal | close-to-close return of the last `L` days on the rebalancing date |
| Wallet | long the 2 best, short the 2 worst, equal weighted; dollar-neutral |
| Exhibition | 1× gross: 12.5% ​​of capital per leg, 50% long + 50% short |
| Rebalancing | every `H` days (Monday 00:00 UTC), with closing signal day |
| Execution | at the close of the next day (`t+1`), never with the signal price |
| Costs | 7 sc per leg and side: 5 sc taker + 2 sc slippage; are charged on turnover |
| Funding | it is not modeled on the base; is stressed with 2 bp/day on the gross |
| Capital | 25,000 USD; no additional leverage, no pyramid |
| Filter | If an asset does not have `L+1` closures, this rebalancing is excluded |

## Universo pre-registrado (5 variantes)

| ID | L (days) | H (days) | Legs | Paper |
|---|---:|---:|---:|---|
| H3-14-7 | 14 | 7 | 2/2 | short signal |
| **H3-28-7** | **28** | **7** | **2/2** | **candidata a priori** |
| H3-56-7 | 56 | 7 | 2/2 | long signal |
| H3-28-14 | 28 | 14 | 2/2 | less rotation |
| H3-28-7-3 | 28 | 7 | 3/3 | more diversification |

Candidate H3-28-7 is the median of the literature (4 weeks of training,
1 week of maintenance) and the one that adds the fewest parameters.

## Ventanas

| Bloque | Periodo | Uso |
|---|---|---|
| Desarrollo | 2020-01-01 / 2025-01-01 | PBO, DSR, estabilidad |
| Validation | 2025-01-01 / 2026-11-01 | Real OOS, once, frozen rules |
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

**Unit of operation:** each open or closed leg in a rebalance counts
like an operation; with 4 legs and 52 rebalances a year there are ~200 a year, very much
over 100 in 22 months. **Unit of R:** 1% of capital ($250); is declared
because the portfolio has no stop per operation.

## Acceptance criteria

Pre-register in `master` before deploying, hashed data, rules and
frozen variants, no backtest execution until closing this document.
The simulator is deterministic and separate from the command engine; does not touch
`live_enabled` ni el holdout.
