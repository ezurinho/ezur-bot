# Reference strategy (unvalidated)

`server/strategy/reference.py` exists to test the infrastructure, not to
earn money. It is a crossing of moving averages with stops based on ATR, the
simplest construction that produces deterministic signals with phases, metrics,
zonas y marcadores.

**Not a market advantage.** Has not passed any validation gate. No
debe promoverse a LIVE.

## Reglas

| Parameter | Default | What does it do |
|---|---:|---|
| `fast` | 9 | Quick Average |
| `slow` | 21 | Slow medium (must be greater than `fast`) |
| `atr_period` | 14 | Periodo del ATR |
| `stop_atr` | 1.5 | Stop on ATR multiples |
| `rr` | 1.5 | Objective in risk multiples |

- **Entry:** bullish cross of `SMA(fast)` over `SMA(slow)` → long; down → short.
- **Stop:** `close ∓ stop_atr × ATR`.
- **Objetivo:** `close ± rr × distancia del stop`.
- **One input per signal**, identified by `sesión + dirección + instante`.
- **Filters:** none. No trend filter, no volatility filter, no
  time filter beyond the risk window.

## Phases exposed to the panel

| Fase | Significado |
|---|---|
| `warmup` | Candles missing to calculate slow average and ATR |
| `bias` | Current relationship between fast and slow average |
| `trigger` | Cross detected in the last closed candle |

## Resultado medido

Simulation of **180 synthetic sessions** × 390 candles (70,200 ticks), one unit
per operation according to the risk dimension:

| Metric | Value |
|---|---:|
| Operaciones | 540 |
| Ganadoras / perdedoras | 212 / 328 |
| Win rate | 39,3 % |
| Profit Factor | 0,34 |
| Expectativa | −0,58 R |
| P&L neto | −4.868,11 USD |
| Comisiones | 3.348,00 USD |
| Maximum Drawdown | $4,877.45 |
| Peor racha perdedora | 18 |
| IC bootstrap 80 % (inferior) | −0,635 R |
| P&L without top 5 | −5,060.86 USD |
| Average duration | 9.8 min |

Origin: `reports/backtest/simulation-180d.json` (deterministic: repeat the
command produces the same file).

Desglose: largos 285 ops / −2.453,17 USD; cortos 255 ops / −2.414,95 USD. Los
five days a week they lose, between −716 and −1,349 USD. There is no section that
hold the result: there is no result to hold.

Honest Read: On a Synthetic Random Walk, a Half Crossing Pays
commissions and you are left without edge. 69% of the loss is costs. Furthermore, the
limit of three daily trades is reached every day, so the sample
It is truncated by risk, not by signal.

## Automatic verdict

`GET /api/validation` and `server.simulation` closure evaluate the doors
measurable with the available data:

| Puerta | Estado | Detalle |
|---|---|---|
| G4 muestra | Pasa | 540 ops, 285 largos / 255 cortos |
| G5 edge | Falla | PF 0,34 < 1,25; expectativa −0,58 R < +0,10 R |
| G6 risk | Failure | DD 4,877.45 = 19.5% > 2%; streak 18 > 8 |
| G9/G10 concentration | Failure | P&L without top 5 −5,060.86 < 0 |
| G11 significancia | Falla | IC80 inferior −0,635 R |
| G13 barras ambiguas | Pasa | 0 % |
| G1/G3/G14, G8, G2, H1–H5 | No medible | Requieren datos reales, costes duplicados, golden test y holdout |

**Verdict: REJECTED.** The system rejects its own example strategy.
That's the protocol working.

## Why this result is useful

1. The motor truly runs, sizes, fills, brackets and persists.
2. Statistics are real and auditable, not mockups.
3. The system **rejects** the strategy with the protocol criteria
   (PF < 1.25, expectation < +0.10 R, high drawdown). That's the system
   funcionando, no fallando.

## What would it take for it to count?

- Real data, not synthetic.
- Reconciliation of costs against actual fills.
- Puertas G1–G14 en verde y holdout ejecutado una sola vez.
- An explicit economic hypothesis, not a crossing of averages.

None of those four things are done.
