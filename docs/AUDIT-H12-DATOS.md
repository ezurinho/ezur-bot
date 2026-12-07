# Data audit charter — H12

**Version:** 1.0
**Fecha:** 2026-11-29
**Status:** **FROZEN before downloading a single H12 data.**
**Family:** H12 — passive liquidity in forced liquidation cascades.
**Essay:** none. This document does not assign a test number or modify
`docs/TRIALS.md`.
**Holdout:** 2026-12-01/2027-05-31 sellado. Este audit no lo usa, no lo mira y
no lo descarga.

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
(§8).

---

## 1. Hypotheses that are audited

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

Si cualquiera de las cuatro falla, H12 no se pre-registra.

---

## 2. Alcance, venue y fuentes

### 2.1 Minimal universe

- **Un venue:** Bybit USDT perpetual (linear).
- **Two symbols:** `BTCUSDT` and `ETHUSDT`.
- **No alts in this audit.** If the mechanism only exists in alts, it is another
  audit, with another budget and another charter. No symbols are added after
  ver que faltan eventos.

### 2.2 Ventana

The actual intersection between L2 coverage, trade coverage and
settlements, with these limits:

- **Minimum:** 12 continuous months.
- **Maximum:** 2023-04-05/2026-10-31.
- **Prohibited:** any data since 2026-12-01. H11 holdout not used
  neither as a warm-up nor as a control.

If the chosen provider only covers 2025-06 onwards, it is accepted, but the
report must declare it and the regime gate (§6, G4) continues to apply.

### 2.3 Fuente primaria

A single primary source for L2, trades and settlements, with:

- exchange and reception timestamps;
- sequence numbers in the book;
- settlements with timestamp, side, price and size;
- esquema documentado, checksums y licencia/ToS;
- verifiable coverage by day and symbol.

Current candidates, to be verified in the execution:

| Source | Potential use | Limit |
|---|---|---|
| Tardis.dev | L2, Bybit trades and settlements; L2 top-500 since 2023-04-05; settlements since 2020-12-18 | Paid subscription; check plan and window |
| CryptoStruct | L2, trades y liquidaciones de Bybit; liquidaciones desde 2025-06; €1/instrument-day | Cobertura corta; verificar calidad |
| Native Bybit | L2/public file trades | Does not guarantee complete settlement history |
| CoinGlass | Liquidation Aggregates | **Contrast only**; 4 hours is not enough to time a waterfall |

**Source bake-off required:** compare at least two candidates within 5 days of
evento sobre esquema, timestamps, huecos de secuencia, recall de liquidaciones y
cost. **one** primary source is chosen; the others only contrast. They don't mix
timestamps from different vendors without documented alignment.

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

### 3.2 Trigger primario

Un evento existe cuando, en t0:

1. The notional settled at the **last minute** is **≥ 5 M USD**.
2. The notional settled in the **last 5 minutes** is
   **≥ max(10 M USD, 0,5 × profundidad a 10 pb en t0)**.
3. There are **≥ 5 settlement records** in the 5-minute window.

The event ends after **15 minutes without a registration ≥ 1M USD**. The window of
5 minutes and calm closing are cataloging rules; are not used for
decide the fill, which can only use information available at t0.

### 3.3 Two-stage selection

**Etapa A — solo liquidaciones (barata):**

- Candidatos con 1 min ≥ 5 M y 5 min ≥ 10 M.
- Al menos 5 registros.
- De-duplication for 30 minutes.
- This stage does not use a book or subsequent price.

**Stage B — with L2 (after unloading windows):**

- Aplicar el filtro de profundidad `5 min ≥ 0,5 × profundidad a 10 pb`.
- The final catalog is that of stage B.
- The catalog freezes **before** looking at the rollback or markout.

If stage A yields less than 30 clusters, the audit stops before purchasing L2.
If stage B leaves less than 30 clusters, it stops after L2. Doesn't get off
the threshold to reach 30.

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
(§6, G5) exige **≥100 fills conservadores**, no un porcentaje aislado.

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
- **Profundidad a 10 pb:** p25 ≥ 2× el bruto previsto (50.000 USD); mediana
  ≥ 5× (125.000 USD).
- **Aggressor volume of the event:** p25 ≥ 1× the expected gross (25,000 USD).
- **Concentration:** each probe command ≤5% of the visible size of its level
  en t0.
- If H12 is to scale above $25,000, the gate is recalculated to AUM
  target: 10× at the 25th percentile, not 2×.

A conditional laboratory GO can accept p25 ≥1× and median ≥3×, but
queda limitado a 25.000 USD y no autoriza escalado.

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
detiene el audit.

### G0. Alcance

- One venue, two symbols, declared window, no holdout, no paper/live.
- Charter frozen before first download.
- **Stop:** another universe is used, a symbol is added after viewing events or
  se toca el holdout.

### G1. Procedencia e integridad

- Manifiesto con fuente, licencia/ToS, fecha, SHA-256, esquema y zona horaria.
- 100% of files verified by hash.
- Duplicados de `(timestamp, secuencia)` < 0,01 %.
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

### G4. Muestra e independencia

- ≥50 clusters brutos y ≥30 clusters efectivos.
- ≥10 clusters per year; ≥3 different quarters.
- Both directions: ≥25% of longs liquidation events and ≥25% of shorts.
- Top-5 clusters ≤50% of the total notional for GO; >50% forces GO
  CONDITIONAL with additional window.
- ≥200 potential orders (4 per event); the real fills crawl in G5.
- 20 ventanas de control sin evento.
- **Stop:** <30 raw clusters, <30 effective, or all events in a
quarter or a single address.
- **Condicional:** 30-49 clusters brutos, o top-5 >50 % del notional; se permite
  pre-registration only with longer window or grouped symbols and calculation of
  potencia.

### G5. Modelo de fills

- Modelo documentado, determinista y conservador (§4.2).
- **≥100 conservative fills** in the audit sample.
- p25 of the notional filled per event ≥1× the order size (3,125 USD).
- Published offset fill curve; the best offset is not chosen afterwards.
- Sensitivity: latency ×2 and tail ×2 do not lower the fill rate more than 10 pp.
- Calibration: if there are real fills, the errors of §4.3; if not, declare no
  calibrated and the pre-registration must include a calibration plan.
- **Stop:** <100 conservative fills, p25 of notional fill <1× the order,
  fill rate <10% at all offsets, or the model only works with queue
  perfecta.

### G6. Capacity, cost and risk

- Capacidad: p25 de profundidad a 10 pb ≥2× bruto y mediana ≥5×; p25 de volumen
  agresor ≥1× bruto.
- Concentration: order ≤5% of the level.
- All-in cost ≤25% of the median move at 5 min and ≤0.25 R per operation.
- Markout adverso p95 ≤1 R.
- **Condicional:** capacidad p25 1-2× bruto o mediana 3-5×; solo laboratorio a
  25.000 USD, sin escalado.
- **Stop:** p25 capacity <1× gross, cost ≥ typical movement, or risk of
  self-liquidation.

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
- ≤250 EUR data.
- Primer checkpoint: solo liquidaciones, 4-6 h.
- **Stop:** the budget is exceeded or L2 is purchased before knowing whether stage A
  da al menos 30 clusters.

---

## 7. Criterio de stop/go

| Decision | Condition |
|---|---|
| **STOP** | Any hard gate G0-G3, G5-G8 fails; there are <30 raw or <30 effective clusters; there are only 4-h aggregates; look-ahead appeared; or the budget is exhausted. H12 is filed as “not auditable with current data” and **is not pre-registered**. |
| **CONDITIONAL GO** | All hard gates pass, but there are 30-49 raw clusters, 100-199 fills, p25 capacity 1-2× (lab only), top-5 >50% of notional or the model is not calibrated. It is allowed to write the pre-registration only with a longer window or grouped symbols, power calculation that guarantees ≥100 fills and the frozen conservative model. The event threshold is not lowered. |
| **GO** | ≥50 raw and ≥30 effective clusters, ≥200 potential orders, ≥100 conservative fills (≈50% of the 200 orders), sensitivity ≤10 pp, p25 capacity ≥2× and median ≥5×, cost ≤25% of typical movement, zero leaks. Then it is authorized to write the H12 pre-registration. |

**GO is not the pre-registration.** The pre-registration would be a separate document and
would freeze strategy, evaluation window, doors and trial number. This
charter does not touch `TRIALS.md` or the DSR denominator.

---

## 8. Presupuesto y artefactos

### 8.1 Presupuesto

| Bloque | Horas | Comentario |
|---|---:|---|
| Source bake-off and manifest | 3-4 | 5 days of event, two candidates |
| Checkpoint de liquidaciones (etapa A) | 4-5 | Solo historia de liquidaciones |
| Catalog of events | 5-7 | Deduplication, clusters, controls |
| Descarga y calidad de L2/trades | 7-9 | Solo ventanas de evento + 20 controles |
| Fills and calibration model | 8-10 | Fixed probe, tail, markout |
| Capacity, cost and memo | 4-5 | Gates and decision |
| **Total** | **≤40** | **≤250 EUR data** |

No se descarga la historia completa de L2. Se descargan ventanas de −10/+60
minutes around each event plus 20 70-minute controls. If the provider
only sells per instrument-day, the budget is calculated for different days, not
por ventanas.

### 8.2 Artefactos previstos

- `data/h12/audit/manifest.json` — fuentes, hashes, cobertura y esquema.
- `data/h12/audit/event_catalog.parquet` — eventos, clusters y controles.
- `data/h12/audit/book_quality.json` — huecos, cruces, profundidad y latencia.
- `data/h12/audit/fill_model.json` — probe, queue, fills, calibration and markout.
- `data/h12/audit/capacity.json` — profundidad, volumen y coste.
- `docs/AUDIT-H12-RESULTADO.md` — one page memo with STOP/GO CONDITIONAL
  /GO and the evidence by gate.

None of these artifacts spawn in this charter. The execution starts alone
with separate authorization.

---

## 9. Control de cambios y sello

- **v1.0 — 2026-11-29.** Version frozen before first download.
- The SHA-256 of this file is published in the commit and in the report
  execution. It is the seal of the version.
- Cualquier cambio en definiciones, umbrales, sonda, gates o presupuesto crea
  a **v2.0** with a new hash. v1.0 is not edited.
- A threshold is not changed after viewing the event count, book, or
  markout. Si un gate resulta imposible, se declara **NO GO**; no se relaja.
- If an error is detected after starting the download, the audit is stopped and
  the amendment is written before continuing. The data already seen is not used to
  choose the new rule.

---

## 10. Lo que este charter no hace

- Does not download data.
- No ejecuta backtest ni calcula P&L, PF, DSR o PBO.
- You do not choose entry, exit, stop, size or schedule of a strategy.
- Does not use the holdout 2026-12-01/2027-05-31.
- No ejecuta paper ni live.
- It does not pre-register H12 or assign it a trial number.
- Does not replace rule 10: when H12 is pre-registered, you must declare your gross
  minimum per position and pass it before any backtest.
