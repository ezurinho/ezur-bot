# Pre-registro H1 — tendencia BTC spot 1 h

**Fecha:** 2026-11-27
**Status:** frozen before deploying and before running any backtest.
**Hypothesis:** the trend following in BTC spot at 1 hour maintains a net advantage
after costs because it reduces the rotation 4× compared to 15 m without losing the signal
de tendencia. Si falla una puerta dura, H1 se archiva y no se reajusta.

## Feasibility correction (before measuring)

The plan called for 4 h and ≥100 OOS operations. The count of signals on the dataset
canonical showed that 4 h cannot be fulfilled in a single pair: with a channel of 55
candles and SMA200 filter there are 31 signals spaced 24 hours apart in 2025; with 40 candles, 36;
with 10 candles, 55. Even without position occupation, none reaches 100.

Fixes framework to **1 hr** before deploying or running anything, and extends
validation to 2025-01-01/2026-11-01 (22 months, without touching the holdout of
2026-12). With 1h and 10-20 candle channel there are 121-150 spaced signals in 2025,
enough to exceed 100 OOS operations after deducting occupancy.
The correction is for sample viability, not for results: it has not been run
no H1 backtest yet.

## Why would there be an advantage?

- **Rotation:** 15 m is 96 candles/day (35,040/year); 1 hour is 24/day (8,760/year).
  Friction budget drops 4×. BLL (IRFA 2024) measures break-even costs of
  4.21–6.10% daily versus 0.58–0.98% 60 m: cost is close to
  gross when lowering the frequency, but 1 h is still above the threshold.
- **Who pays:** under-reaction to information and disposition effect on
  BTC holders (sell winners early), extrapolative adoption
  of retail after the increases (BIS WP 1049: 73–81% of retail lost in its
  first investment) and leveraged longs that finance the basis. The trend
  follower charges the continuation; funding is an implementation cost, not
  the source of the bonus (BIS WP 1087).
- **Stops:** the evidence converges on 3–4 ATR as a robust zone and that 8–12
  ATR is no longer a stop, but a catastrophe stop that requires another exit. By
  That's why H1 uses 3 ATR and leaves by trailing, not by fixed objective.

**Honest Limit:** There is no peer-reviewed study of trend following BTC-only a
1 hour with net return and drawdown. The evidence of high frequencies is
consisting of the fact that the gross exists and the cost decides; this is a hypothesis
pre-registered, not a promise.

## Reglas exactas (congeladas)

| Campo | Regla |
|---|---|
| Instrument | BTC spot (`BTCUSDT_SPOT`), single position, no shorts, no pyramid |
| Sign frame | 1h, UTC candles added from 5m dataset |
| Entry | close > high of previous 1h `N` candles **and** close > 1h SMA(200) |
| Execution | opening of the next candle (`next_open`), slippage and profile commission |
| Stop inicial | entrada − `k` × ATR(14) de 1 h |
| Trailing | after each closed candle: stop = max(stop, high high from entry − `k_trail` × ATR(14)); never goes down |
| Objective | 100 R (disabled for practical purposes; output is trailing) |
| Time stop | 1.000.000 de velas (desactivado) |
| Risk | 0.25% of capital per operation; profile limits `okx` (1 position, 4 trades/day, DD 2.5%) |
| Costs | `okx` profile: commission 0.049 per unit per side, average spread 0.07 bp, slippage 1 tick, maximum 5 ticks |
| Datos | `data/btc_5m_spot_canonical.pkl`, 718.386 velas, hash `90d33bd1…`, 2020-01-01/2026-10-31 |

Entry is to the market at the next opening, no limit. The engine only has
`next_open` and `signal_price`; `signal_price` degrades to `next_open` when candled
it doesn't cross the price, so using it would have mixed up two runs. You choose the
Conservative option: always pay taker. It is declared as a deviation from the
original idea ("limit input") before measuring, not after.

## Universo pre-registrado (5 variantes)

| ID | N | k (stop) | k_trail | Papel |
|---|---:|---:|---:|---|
| H1-10-3 | 10 | 3,0 | 3,0 | canal corto |
| **H1-15-3** | **15** | **3,0** | **3,0** | **candidata a priori** |
| H1-20-3 | 20 | 3,0 | 3,0 | canal largo |
| H1-15-4 | 15 | 4.0 | 4.0 | wider stop |
| H1-15-25 | 15 | 3.0 | 2.5 | tighter output |

The candidate is the one in the center of the grid, chosen **before** seeing results.
The best variant of the cycle is not chosen: the cycle measures the procedure, not
crown a winner. No variants are added after this date.

## Ventanas

| Bloque | Periodo | Uso |
|---|---|---|
| Development | 2020-01-01 / 2025-01-01 | PBO, DSR, WFA, CPCV, stress |
| Validation | 2025-01-01 / 2026-11-01 | Real OOS, one time, frozen rules |
| Holdout | 2026-12-01 / 2027-05-31 | sealed; does not open with this pre-registration |
| No usado | — | no queda tramo sin asignar |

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

If one fails, H1 is archived. It is not retried with the same data, it is not changed
the threshold and the holdout is not opened.

## Phase 1 acceptance criteria

Pre-registration committed before deploying, dataset with hash, rules and
frozen variants, and no backtest execution until this document
is at `master`.
