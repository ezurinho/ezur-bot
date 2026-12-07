# Data Audit Charter — H12 (v2.0)

**Version:** 2.0
**Fecha:** 2026-11-29
**Estado:** **CONGELADO.** Sustituye al charter v1.0
(`docs/AUDIT-H12-DATOS.md`), which is not edited and remains as a historical version.
**Family:** H12 — passive liquidity in forced liquidation cascades.
**Essay:** none. This document does not assign a test number or modify
`docs/TRIALS.md`.
**Holdout:** 2026-12-01/2027-05-31, sellado. Este charter no lo usa, no lo mira
y no lo descarga.
**Pre-flight:** 2026-11-29, over the existing 30 days. Hashes in §10.

**Decisions frozen in this version:**

| Decision | v2.0 |
|---|---|
| Venue | **Binance USDⓈ-M perpetual (linear)** |
| Symbols | `BTCUSDT` and `ETHUSDT` |
| Window | **2025-11-01/2026-10-31 UTC**, 12 continuous months |
| Presupuesto | **≤500 EUR de datos** y ≤40 h de trabajo |
| Frecuencia | **G4-F** a 10 M: ≥50 clusters brutos y ≥30 efectivos |
| Economy | **G6-E** at 25 M: ≥10 events and ≥20 conservative fills |
| Partial pass | **Does not exist** GO CONDITIONAL; only GO or NO GO |
| 25M event | Observation **unconfirmed**; not used as anchor |

---

## 0. What this charter decides, and what it doesn't

Decide **whether the available data allow you to measure H12 without inventing the book, the
liquidaciones ni los fills**. No decide si H12 gana.

It is not a pre-registration. It does not contain entry/exit rules for a strategy,
no calcula P&L, PF, DSR ni PBO, no ejecuta paper ni live y no pone capital.

A **GO** verdict only authorizes writing a separate pre-registration. That
pre-registration, if written, will freeze the strategy, evaluation window,
the doors and the test number. None of that is done here.

**This document does not initiate any downloads.** Running the audit requires
a separate authorization and starts at the cheap settlement checkpoint
(§2.4 y §8).

---

## 1. Hypothesis and why v2.0 exists

Forced liquidation cascades generate a large offending flow and little
elastic. A passive limit order, placed on the opposite side of that flow
before or during the waterfall, can be filled at a better price than the mid
later and capture part of the impact and reversal. The payer is the
settled and the settlement engine; the edge is not predicting the cascade, it is
proveer liquidez.

El audit comprueba cuatro precondiciones:

1. Settlements can be identified with timestamp, side, price and size.
2. The L2 book can be rebuilt in the event window.
3. Un modelo de fills conservador produce fills verificables, no imaginarios.
4. There are enough independent episodes, capacity and regime for a
   pre-registro futuro no repita H2/H8.

v1.0 counted the clusters with the floor of 10 M and, with that same sample,
estimaba capacidad, coste y markout. Eso mezcla dos preguntas:

1. **Frequency (10M):** Are there enough independent cascades to measure?
2. **Economy (25 M):** Does the large waterfall pay the edge after costs?

v2.0 separates the gates: **G4-F** decides if there is a sample; **G6-E** decides if
event economy ≥25M pays. None replaces the other and there is no
compensation between them.

### 1.1 30-day evidence

In the 30-day descriptive sample (`docs/H12-ESTUDIO-REVERSION.md`), with the
v1.0 trigger and 30 minute separation:

| Suelo de 5 min | Minutos-disparo | Clusters |
|---|---:|---:|
| 10 M | 8 | 5 |
| 25 M | 1 | 1 |
| 50 M | 0 | 0 |

The 5 10M clusters have a median reversal of **1.1 bp at 1 minute**,
19,4 pb a 5 min, 58,3 pb a 30 min y 99,99 pb a 60 min; **0/5** llegan a 100 pb
on the horizon of the probe. The only 25M event (26.78M at 5 min) is the
better at 60 min (146.7 bp), but its reversion at 1 min is **−3.3 bp** and at 5 min
19,4 pb.

That does not prove that the 25M economy fails: it is a single observation and is not
a backtest. What it does show is that **the 10 M count does not inform about the
economy of 25 M**. v2.0 cannot use the 5 10M clusters as proof of
that large events pay, nor can it require 30 25M clusters to
empezar a mirar.

### 1.2 Pre-flight 2026-11-29

Three checks were run on the 30-day CSV. The detail is in
`docs/H12-CHECKS-GRATIS.md`.

**Venue parity.** Only Binance crosses the 10M floor:

| Venue | Minutes-shot | Raw Clusters | Effective | 25M | Maximum 5 min |
|---|---:|---:|---:|---:|---:|
| **Binance** | **8** | **5** | **4** | **1** | **26,78 M** |
| Bybit | 0 | 0 | 0 | 0 | 8,40 M |
| OKX | 0 | 0 | 0 | 0 | 4,43 M |

The v1.0 venue, Bybit, has **zero** events in the sample. v2.0 does not
inherits “venue Bybit”: the only venue with events is Binance. Binance signal plus
Bybit execution would be another hypothesis (H13), with its own lead-lag and basis, and not
is mixed with this charter.

**25M adjusted.** The only event in the sample is Binance ETH 2026-07-15
12:53 UTC: 26.78 M raw. With the cross-check ratios (0.807 ETH; 0.855
total; 0.949 window) remains at **21.61-25.41 M**:

| Correction | Factor | adjusted notional |
|---|---:|---:|
| ETH, ratio diario | 0,807 | **21,61 M** |
| Total for the day | 0.855 | 22.90M |
| Event window | 0.949 | **25.41 M** |

At 20 M there is 1 event; at 25M, 1; at 30 M, 0. There is no other event other than
26.78 M between 20 and 30 M. **Without confirmation, the 25 M count of the sample does not
is 0: remains indeterminate between 0 and 1. It is only 0 if the correction is applied
daily ETH (0.807 → 21.61 M); with the total ratio or that of the window follows
being 1.** That is why the event is not used as a calibration anchor (§9).

**Gates 10/20.** With 1 event every 30 days (12.17/year), P(≥10 events)=0.772.
With 10 events and 50% fill, P(≥20 fills)=0.563; the median is 20 and the
5th percentile is **15**. The joint probability is **0.686** with 50% fill,
0.468 with 40% and 0.173 with 30%. The 20 fill gate is the median, not a floor
conservative: a correct model fails 43.7% of the time. It remains 20
and the risk of false negative is declared; it does not present itself as a neutral door.

**Quote.** CryptoStruct charges 1 EUR/instrument-day and the credit includes
L2, trades and settlements. 250 EUR = 375 instrument-days; BTC 12m = 365;
BTC+ETH 12m = 730 = **500 EUR**. The only 25M event is ETH; BTC-only no
It has a prior of 25 M. The minimum viable for v2.0 is **500 EUR**; 250 EUR only
cubre BTC 12 m o BTC+ETH 6 m, y ambos probablemente fallan.

**Consequence:** v2.0 freezes with primary Binance, 500 EUR for BTC+ETH
12 m and the 25 M event as an unconfirmed observation. You don't buy anything
until the audit has separate execution authorization.

---

## 2. Alcance, venue, ventana y fuentes

### 2.1 Universo

- **Un venue:** Binance USDⓈ-M perpetual (linear).
- **Two symbols:** `BTCUSDT` and `ETHUSDT`.
- **No alts, no spot, no COIN-M and no second venue.** If the mechanism
  It only exists in alts, it is another audit, with another budget and another charter. I don't know
  they add symbols after seeing that events are missing.
- **Without Binance signal + Bybit execution.** That combination is H13 and requires a
  estudio de lead-lag y basis; no se mezcla con H12.

### 2.2 Ventana

The frozen window is **2025-11-01 00:00 UTC to 2026-10-31 23:59:59 UTC**:
the full 12 months prior to freezing, within the maximum allowed.

- **Minimum:** 12 continuous months.
- **Maximum allowed:** 2023-04-05/2026-10-31.
- **Prohibited:** any data since 2026-12-01. The holdout is not used even as
  calentamiento ni como control.
- The window is set **before** counting 12 month events. If the provider
  primary does not cover that entire window, the audit stops before purchasing
  or change sources within budget; **the window is not shortened afterwards
  de ver el conteo**.

### 2.3 Fuentes

**Fuente primaria candidata:** CryptoStruct, 1 EUR/instrument-day, con L2,
trades and liquidations. The 500 EUR pack gives 750 instrument days; are consumed
730 (BTC+ETH × 365) y quedan 20 de reserva.

**Blocking condition:** before paying, the source bake-off must verify that
CryptoStruct covers Binance for the full window, with the fields and
quality that G2 demands. If it is not covered, the audit stops; Tardis Academic
(958 EUR) falls outside the budget of 500 EUR and is not used without a decision
nueva.

**Contrast:** Tardis.dev for L2/trades/settlements and CoinGlass only for
aggregates. CoinGlass is not useful for timing a waterfall: its aggregates of
4 h does not have the trigger resolution.

**Source bake-off required:** compare at least two candidates within 5 days of
evento sobre esquema, timestamps, huecos de secuencia, recall de liquidaciones y
cost. **one** primary source is chosen; the others only contrast. I don't know
They mix timestamps from different vendors without documented alignment.

The primary source must have:

- exchange and reception timestamps;
- sequence numbers in the book;
- settlements with timestamp, side, price and size;
- esquema documentado, checksums y licencia/ToS;
- verifiable coverage by day and symbol.

### 2.4 Presupuesto y checkpoint barato

- **≤500 EUR data.** 730 instrument days for BTC+ETH 12 m; 20 reserve.
- **≤40 horas de trabajo.**
- **Primer checkpoint (etapa A):** solo liquidaciones, 4-6 h.
- **L2 is not purchased** until stage A passes G4-F: ≥50 raw clusters,
  ≥30 employees, ≥10/year, ≥3 quarters, ≥25% per direction and top-5 ≤50%.
  There is no conditional pass for 30-49 clusters.
- **Stop:** the budget is exceeded or L2 is purchased before knowing whether stage A
  pasa G4-F.

---

## 3. Frozen definition of waterfall

### 3.1 Terms

- **t0:** first minute in which the trigger is crossed.
- **Settlement record:** Source row with timestamp, symbol, side
  (settled position), price and size/notional.
- **Forced flow:** if longs are liquidated, the flow is selling; if they are liquidated
  shorts, the flow is buying.
- **Passive side:** the opposite of forced flow. With longs liquidation, the
  passive side is purchase; with shorts clearance, it's a sale.
- **Depth at 10 bp:** for passive purchase, sum of bids from the best bid
  up to 10 bp below mid; for passive sales, sum of asks from the best
  ask up to 10 bp above the mid. It is measured in USD and in t0.
- **Gross cluster:** event with a minimum separation of 30 minutes from the
  former. Two symbols that fall within 30 minutes form **a cluster
  temporal**, no dos observaciones independientes.
- **Effective cluster:** collapse the raw clusters of the same week
  calendar and the same settlement address in one. It is the unit
  conservative for the sample gate.
- **Evento de 25 M:** subconjunto de los clusters de 10 M cuyo notional
  settled in 5 min is ≥25 M. It is not a new cluster nor is it counted twice.

### 3.2 Trigger primario

Un evento existe cuando, en t0:

1. The notional settled at the **last minute** is **≥5M USD**.
2. The notional settled in the **last 5 minutes** is
   **≥max(10 M USD, 0,5 × profundidad a 10 pb en t0)**.
3. There are **≥5 settlement records** in the 5-minute window.

The event ends after **15 minutes without a registration ≥1M USD**. The window of
5 minutes and calm closing are cataloging rules; are not used for
decide the fill, which can only use information available at t0.

### 3.3 Two-stage selection

**Etapa A — solo liquidaciones (barata):**

- Candidatos con 1 min ≥5 M y 5 min ≥10 M.
- Al menos 5 registros.
- De-duplication for 30 minutes.
- This stage does not use a book or subsequent price.

**Stage B — with L2 (after unloading windows):**

- Aplicar el filtro de profundidad `5 min ≥0,5 × profundidad a 10 pb`.
- The final catalog is that of stage B.
- The catalog freezes **before** looking at the rollback or markout.

**Regla de parada:** si la etapa A no alcanza 50 clusters brutos o 30 efectivos,
or does not meet the rest of G4-F, the audit stops before purchasing L2. If the
stage B leaves less than 50 brutes or less than 30 troops, stops after
L2. The threshold is not lowered to reach 30.

The catalog carries two flags: `cluster_10m` and `event_25m`. `event_25m` is ​​a
subset, never a new cluster. The counts are published separately, with
fechas, direcciones y notionals.

### 3.4 Sensibilidad declarada, no rescatable

Counts and quality are reported for:

| Parameter | Primary | Sensitivity |
|---|---:|---|
| Trigger de 1 minuto | 5 M USD | 2,5 / 5 / 10 M |
| Suelo de 5 minutos | 10 M USD | 10 / 25 / 50 M |
| Ratio de profundidad | 0,5× | 0,25 / 0,5 / 1,0× |
| Separation between events | 30 min | 15 / 30 / 60 min |
| Confirmation bin | 5 min | 1 / 5 / 15 min |

Sensitivity is published to understand the regime, **not to choose later
the threshold that gives more events or better markout**. The primary one is the one in the table and
freezes with this charter.

---

## 4. Sonda de fills

The probe is a measuring instrument, not a strategy. One rule for
all events, without parameter search.

### 4.1 Placement

En t0, en el lado pasivo:

| Offset from the best price | Order price |
|---:|---|
| 0 pb | Mejor bid (compra) o mejor ask (venta) |
| 2.5 bp | 2.5 bp below the bid or above the ask |
| 5 bp | 5 bp below the bid or above the ask |
| 10 bp | 10 bp below the bid or above the ask |

- Four post-only orders per event, **3,125 USD each**.
- Prices rounded to the tick; never cross the spread.
- Cancel at **60 seconds** or at the close of the event, whichever comes first.
- Without re-quoting, without chasing the price, without increasing size, without changing the
  offset after seeing the result.

With 50 clusters and 4 orders per event there are 200 potential orders. With a
50% fill rate reaches 100 fills; with 30% only at 60. The fills gate
(G5) exige **≥100 fills conservadores** en la muestra completa de 10 M, no un
porcentaje aislado.

### 4.2 Modelo conservador

- **Queue:** our order trails all the visible size at its level at t0.
- **Consumption:** a trade only consumes queue if it is executed at our price or worse.
- **No imaginary fills:** no fill is assumed for cancellations, hidden
  liquidity, iceberg orders or queue priority.
- **Partials:** proportional to the volume consumed by the queue; are allowed
  partial fills, but the capacity gate requires at least one full fill per
  evento en el percentil 25.
- **Latency:** the order arrives with the p95 latency measured in the audit or, otherwise
  can be measured, 500 ms. It doesn't fill up before you arrive.
- **Fees:** maker fee of the published level; exit to taker or passive at 60 s.
- **Price:** the fill is executed at our limit, never at a better price.

### 4.3 Calibration

Si existe una muestra de fills reales de un piloto posterior:

- ≥100 fills para calibrar.
- Error de tasa de fill ≤10 pp.
- Median absolute price error ≤1 tick; p95 ≤2 ticks.
- Size error ≤20%; zero overfills.
- Markout adverso p95 a 1/5/30 min ≤1 R.

If no such sample exists, the model is declared **uncalibrated**. A model does not
calibrated can serve for a pre-registration with a conservative lower bound, but
**does not authorize capital promotion**. Pre-registration must include a plan
explicit calibration.

**Decision v2.0:** G6-E uses the same conservative model from §4.2, calibrated —if
there is a real sample—on the complete sample of 10 M. It is not recalibrated in the
25 M events: they are too few and extrapolation is declared. If there is not
real sample, G6-E can only produce a conservative lower bound and not
autoriza capital.

### 4.4 Metrics that are published

- Fill rate by offset and by size.
- Queue visible ahead and time until fill.
- Notional llenado por evento (p25, mediana, p75).
- Sensibilidad a latencia ×2 y cola ×2.
- Markout a 1/5/30 min.
- Fills por cluster y fills totales.

---

## 5. Capacity, cost and risk

### 5.1 Capacidad

Capacity is not measured with the $3,125 probe: it is estimated with depth
and the aggressive volume of the event.

- **Bruto previsto del laboratorio:** 25.000 USD.
- **Profundidad a 10 pb:** p25 ≥2× el bruto previsto (50.000 USD); mediana
  ≥5× (125.000 USD).
- **Aggressor volume of the event:** p25 ≥1× the expected gross (25,000 USD).
- **Concentration:** each probe command ≤5% of the visible size of its level
  en t0.
- If H12 is to scale above $25,000, the gate is recalculated to AUM
  target: 10× at the 25th percentile, not 2×.

Capacity is measured against lab gross (25k), not 25M
of the event. The 25 M select the large waterfalls; they do not change the size of
la sonda.

### 5.2 Coste

- Coste all-in = maker fee + fee de salida + funding + slippage.
- Must be **≤25% of median absolute movement at 5 minutes** during the
  eventos.
- AND **≤0.25 R per transaction** (R = 250 USD).
- If the cost eats up the typical movement, there is no strategy to audit.

### 5.3 Risk

- Markout adverso p95 ≤1 R a 1/5/30 min.
- Margin and leverage compatible with not self-liquidating during the event.
- If the adverse scenario p95 exceeds 1 R, it is reduced in size or stopped.

---

## 6. Gates

Each gate is **pass/fail**. No compensation between gates: a hard failure
detiene el audit. No existe GO CONDICIONAL.

### G0. Alcance

- One venue (Binance USDⓈ-M), two symbols, declared window, no holdout, no
  paper/live.
- Charter frozen before first download.
- **Stop:** another universe is used, a symbol is added after viewing events or
  se toca el holdout.

### G1. Procedencia e integridad

- Manifiesto con fuente, licencia/ToS, fecha, SHA-256, esquema y zona horaria.
- 100% of files verified by hash.
- Duplicados de `(timestamp, secuencia)` <0,01 %.
- ≥95% of days present.
- No gap >5 minutes within an event window.
- **Stop:** transformaciones no documentadas, fuente sin checksums, huecos >5 %
  or mixing of sources without alignment.

### G2. Liquidaciones

- Primary font with timestamp, side, price and size; not just added daily.
- Independent contrast in ≥30 days:
  - recall de eventos ≥90 %;
  - notional capturado ≥80 %;
  - offset de timestamp mediano ≤1 s y p95 ≤5 s;
  - side/price/size present in ≥99% of records.
- Linkage with trades: in ≥80% of events, the settled notional falls between
  0.5× and 2× the aggressor volume on the same side in the window.
- Mapeo de lado verificado a mano en 10 eventos: cero errores.
- **Stop:** there are only 4 h aggregates, recall <80%, missing side/size or linkage
  <50 %.

### G3. Libro

- ≥99% of event windows are reconstructed without sequence gaps.
- ≤0,01 % de actualizaciones cruzadas tras 100 ms de gracia.
- ≥95% of windows have non-zero depth at 10 bp.
- Size of the best bid/ask present in 100% of the snapshots.
- Median update interval ≤100 ms; p99 ≤1 s.
- Deterministic reconstruction from snapshot + deltas; mandatory resnapshot
  si hay hueco.
- **Stop:** >1% of windows with gaps, >0.1% of crossed books or missing
  cola visible del mejor nivel.

### G4-F. Frecuencia (10 M)

**Question:** Are there enough independent clusters at 10M to measure?

**Definition of cluster:** that of §3.1. A 10M cluster is an event with 5 min
≥10 M, ≥5 records, minimum separation of 30 min from the previous one and
deduplication per week and direction. 25M events are **not** counted elsewhere
time as 10M clusters: they are the same cluster with a larger label.

**Criterios de pase:**

| Criterio | Umbral |
|---|---:|
| Clusters brutos | ≥50 |
| Clusters efectivos | ≥30 |
| Clusters by year | ≥10 |
| Trimestres distintos | ≥3 |
| Long/short address | ≥25% each |
| Top-5 over notional total | ≤50% |
| Potential orders | ≥200 (4 per raw cluster; 50 × 4) |
| Ventanas de control | 20 |

**The count is from the chosen venue.** In the 30-day sample, Binance has 8
minutes-shot, 5 raw and 4 effective clusters; Bybit and OKX have 0. G4-F does not
It can be evaluated “in general”: it is evaluated on Binance, the frozen venue.

**What authorizes:** only the passage to the next data section (L2 of the windows
of event) and the economic evaluation. **Does not authorize GO.**
**What it doesn't do:** It doesn't measure capacity, cost, markout or P&L; does not say that
estrategia sea buena; no autoriza L2 si falla.

### G5. Modelo de fills

- Modelo documentado, determinista y conservador (§4.2).
- **≥100 fills conservadores** en la muestra completa de 10 M.
- p25 of the notional filled per event ≥1× the order size (3,125 USD).
- Published offset fill curve; the best offset is not chosen afterwards.
- Sensitivity: latency ×2 and tail ×2 do not lower the fill rate more than 10 pp.
- Calibration: if there are real fills, the errors of §4.3; if not, declare no
  calibrated and the pre-registration must include a calibration plan.
- **Stop:** <100 conservative fills, p25 of notional fill <1× the order,
  fill rate <10% at all offsets, or the model only works with queue
  perfecta.

### G6-E. Economy (25M)

**Question:** in large cascades, does the passive probe win after costs
y aguanta el escenario adverso?

**Definition of 25M event:** subset of the 10M clusters whose
notional liquidated in 5 min is ≥25 M. The same 30 min separation applies
and the same deduplication; a 25M event is not counted twice. They are used
**all** 25M window events, not the best.

**Minimum evidence:**

| Condition | Threshold | If it is not fulfilled |
|---|---:|---|
| Eventos independientes de 25 M | ≥10 | <10: **NO EVALUABLE → NO GO** |
| Conservative fills in the 25 M subset | ≥20, with ≥1 fill in half of the events | **NOT EVALUABLE → NO GO** |
| Directions | ≥2 events per address | **NO GO**; is reported |
| Concentration | top-1 ≤50% of notional 25 M | **NO GO**; is reported |

The minimum of 10 events is not a global frequency gate: the frequency
global is judged in G4-F at 10 M. It is the minimum so that the economy of 25 M does not
decide with a single waterfall.

**Fills rule (explicit).** The probe launches 4 orders per event, so the
maximum fills of a section is `4 × eventos`. With 5 events the maximum is 20
orders and **30 fills is impossible**; with 9, the maximum is 36 orders and 30 fills
would require **83% fill**, well above the 50% assumed by the model
conservative. That is why the ground is expressed by event and not as an absolute:

- **≥20 fills in total**; with 10 events is equivalent to 2 fills per event
  average. It is the same 50% rate with which v1.0 reaches 100 fills with 200
  orders.
- **≥1 fill in at least half of the events**, so that the total does not depend
  de una sola cascada.
- **No hay tramo de 5-9 eventos ni GO CONDICIONAL.** Menos de 10 eventos o
  less than 20 fills is **NOT EVALUABLE → NO GO**, not a partial pass.

**Risk of false negative.** With the observed rate and fill of 50%, the
joint probability of passing 10 events and 20 fills is **0.686**; with fill of
40%, 0.468; with 30%, 0.173. The 20 is the median of Binomial(40; 0.5), not a
conservative percentile; the 5th percentile is **15**. Maintaining 20 requires declaring that
risk: the door can fail by sampling even if the premise is true.

**Economic criteria** (only on the 25 M subassembly, with the
3,125 USD and the conservative model):

| Criterio | Umbral |
|---|---:|
| Profundidad a 10 pb en el lado pasivo | p25 ≥2× 25 k; mediana ≥5× 25 k |
| Aggressor volume of the event | p25 ≥1× 25 k |
| Coste all-in | ≤25 % del movimiento absoluto mediano a 5 min y ≤0,25 R |
| Medium net markout at 1 min | >0 after costs |
| Markout adverso p95 a 1/5/30 min | ≤1 R |
| Fills model | §4.2/§4.3: calibrated if there is real sample; if not, not calibrated with lower bound; latency ×2 and tail ×2 do not turn the median negative; zero overfills |

**The markout that decides is 1 minute**, which is the real life of the probe
(§4.1). The markouts at 5/30/60 min are diagnostic and do not rescue the door: a
evento con 146,7 pb a 60 min y −3,3 pb a 1 min no pasa G6-E.

**What authorizes:** only the judgment that the economy of events ≥25 M is
viable with the conservative model. **Does not authorize GO on its own.**
**What it doesn't do:** Does not count 25M events as additional frequency; does not lower the
suelo de 10 M; no usa el mejor evento; no autoriza capital.

### G7. Fuga y reproducibilidad

- Event detection uses only data up to t0; the fill uses the book in the
  arrival of the order.
- Poisoned Future Proof: Shifting subsequent data +1s does not change the
  catalog or fill decisions.
- Two executions produce the same result.
- Data hashes, catalog, configuration and model.
- **Stop:** cualquier look-ahead, resultado no determinista o ajuste manual no
  documentado.

### G8. Presupuesto

- ≤40 horas de trabajo.
- **≤500 EUR data.**
- Primer checkpoint: solo liquidaciones, 4-6 h.
- **Stop:** the budget is exceeded or L2 is purchased before knowing whether stage A
  pasa G4-F.

---

## 7. Decision matrix

| G4-F (10M frequency) | G6-E (25M economy) | Decision |
|---|---|---|
| PASA | PASA | **GO**, sujeto a G0-G3, G5, G7 y G8 |
| PASS | FAULT | **STOP**: there is frequency, but the large waterfall does not pay |
| PASA | NO EVALUABLE (<10 eventos o <20 fills) | **NO GO**: no se puede concluir; no se promociona |
| FALLA | PASA | **STOP**: pocos eventos no se compensan con unos pocos 25 M |
| FALLA | FALLA / NO EVALUABLE | **STOP** |

Reglas de la matriz:

1. **There is no compensation.** A pass in G4-F does not cover a miss in G6-E; a pass in
   G6-E no tapa un fallo en G4-F.
2. **There is no threshold reduction after viewing the count.** If there are not 10 events of
   25 M, no se baja a 20 M para llegar; se declara NO GO.
3. **There is no CONDITIONAL GO.** Each door passes or not; array only returns GO
   when G4-F and G6-E pass. There is no partial pass for 5-9 events or for
   capacity, fills or concentration.
4. **Window Enlargement** is only declared before looking at the results of
   25M; If it is decided later, it is look-ahead and the family is archived. A
   expanded window does not lower the minimums: if there are still <10 events or <20
   fills, it's NO GO.

---

## 8. How to measure and artifacts

- The event catalog has two flags: `cluster_10m` and `event_25m`.
  `event_25m` is a subset, never a new cluster.
- Counts are published separately: how many 10M clusters and how many events
  of 25 M, with their dates, addresses and notionals.
- The 12 month window is mandatory for G6-E. The 30-day checkpoint only
  gives a preliminary count; cannot close G6-E.
- The source bake-off and G2 still apply. If the primary source is missing
  settlements in 25M events, G6-E is **NOT EVALUABLE**, not a pass.
- L2 is not purchased before G4-F passes. You don't buy L2 to "find"
  25M events: detection is only with settlements.
- The probe remains at 3,125 USD. The 25M are notional of the event, not size of the
  order.
- No P&L, no paper, no live and no holdout.

Artefactos previstos (ninguno se genera en este charter):

- `data/h12/audit/manifest.json` — fuentes, hashes, cobertura y esquema.
- `data/h12/audit/event_catalog.parquet` — eventos, clusters y controles.
- `data/h12/audit/book_quality.json` — huecos, cruces, profundidad y latencia.
- `data/h12/audit/fill_model.json` — probe, queue, fills, calibration and markout.
- `data/h12/audit/capacity.json` — profundidad, volumen y coste.
- `docs/AUDIT-H12-RESULTADO.md` — one page memo with **STOP / NO GO / GO**
  and the evidence by gate.

---

## 9. The 25M event in this version

The Binance ETH event 2026-07-15 12:53 UTC is an **observation of the
pre-flight**, no un ancla del charter:

- 26,78 M en bruto; **21,61-25,41 M** tras el ajuste de sesgo.
- Without confirmation, the 30-day sample count is **indeterminate between
  0 and 1**. It is only 0 if the daily ETH correction is applied (0.807 → 21.61M);
  with the total ratio (0.855 → 22.90 M) or that of the window (0.949 → 25.41 M)
  sigue siendo 1.
- **Not used as a calibration anchor** or to set the frequency prior
  of 12 months. The 1/30 day rate is a sensitivity, not a promise.
- Before citing it as an anchor, a third independent source is needed to
  2026-07-15. Free Tardis only covers the first day of each month and is not valid for
  that day.
- In the 12-month window, the count **does not inherit** the 0-1 from the pre-flight: it is
  It features the primary source notional and quality of G2. The correction
  Collector bias is reported as sensitivity, not as an official value.
- If the primary source does not play the event or does not pass G2, it is not counted and does not
  It is used to calibrate. If the 12-month count falls below 10 events,
  G6-E is NOT EVALUABLE → NO GO; is not filled in with this observation.

---

## 10. Freeze, seal and change control

**Frozen on 2026-11-29.** This is version 2.0. The v1.0
(`docs/AUDIT-H12-DATOS.md`) **it is not edited** and remains as the historical version
congelada. Cualquier cambio en definiciones, umbrales, sonda, gates o
budget creates a **v2.1 or v3.0** with new hash.

**Hashes de los artefactos citados:**

| Artefacto | SHA-256 |
|---|---|
| `docs/H12-CHECKS-GRATIS.md` (pre-flight) | `1ce5ed739d9c448f79b0a2098824d2640d501247cd47d9364c58f8c39dc49b35` |
| `scripts/h12_free_checks.py` | `b17c66c5c25d73ab3661df0b78d26d4585aa9b33214b56c58efd8c388b0ef256` |
| `data/h12/audit/liquidations_full_20260807.csv` | `c07351b498ea8cbe6e3255cff25f9d5bafd1b48c54019bd67ddeda7d2dc853c8` |
| `docs/AUDIT-H12-DATOS.md` (v1.0) | `bfc54b073d347b7f85abc96bf1dd2b8c8aa68a44ebb9ad0ec9bfe174e80edb20` |

**Stamp of this file:** the SHA-256 of `docs/AUDIT-H12-DATOS-v2.md` is calculated
after the write and is published in the freeze commit and in the report
execution, same as v1.0. It is not inserted into the body so as not to invalidate the
sello.

**Control de cambios:**

- A threshold is not changed after viewing the event count, book, or
  markout. Si un gate resulta imposible, se declara **NO GO**; no se relaja.
- If an error is detected after starting the download, the audit is stopped and
  the amendment is written before continuing. The data already seen is not used to
  choose the new rule.
- The pre-flight and the script mentioned are frozen by their hashes. If
  rerun and change, the charter does not change: the new output is reported as
  separate analysis.

---

## 11. Lo que este charter no hace

- Does not download or purchase data. Execution requires separate authorization.
- No usa L2, no calcula P&L, PF, DSR ni PBO.
- Does not use the holdout 2026-12-01/2027-05-31.
- It does not pre-register H12, it does not assign a trial number and it does not modify
  `docs/TRIALS.md`.
- You do not choose entry, exit, stop, size or schedule of a strategy.
- It does not convert a GO from the audit into a pre-registration: that would be a document
  separado y posterior.
- Does not replace rule 10: when H12 is pre-registered, you must declare your gross
  minimum per position and pass it before any backtest.
- No autoriza capital, paper ni live.

---

## 12. Referencias

- `docs/AUDIT-H12-DATOS.md` — charter v1.0 congelado; no se edita.
- `docs/H12-CHECKS-GRATIS.md` — pre-flight del 2026-11-29; paridad de venue,
  25 M ajustado y gates 10/20.
- `scripts/h12_free_checks.py` — script reproducible del pre-flight.
- `docs/H12-ESTUDIO-REVERSION.md` — 5 clusters at 10 M, 1 at 25 M; reversion
  descriptiva.
- `docs/H12-CROSSCHECK-TARDIS.md` — collector cross-check; 10M yes, 25M no
  on the sneaky day.
- `docs/PLAN-2027.md` — regla 10 y presupuesto.
- `docs/TRIALS.md` — registro de ensayos; no se modifica.
