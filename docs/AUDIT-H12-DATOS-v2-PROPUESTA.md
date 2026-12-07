# Propuesta de charter v2.0 — H12

**Fecha:** 2026-11-29
**Status:** **PROPOSED, not frozen.** It is not a pre-registration, it does not assign a number
test and does not modify the charter v1.0 (`docs/AUDIT-H12-DATOS.md`). does not touch
`docs/TRIALS.md`.
**Revision 2026-11-29:** closes G6-E fill arithmetic (§5.1); HE
eliminates the section of 5-9 events and the CONDITIONAL GO.
**Pre-flight 2026-11-29:** executed within the existing 30 days; leave in
evidence that the inherited venue and the budget of €250 are not sustainable. See
§1.1.
**Family:** H12 — passive liquidity in forced liquidation cascades.
**Holdout:** 2026-12-01/2027-05-31, sellado. Esta propuesta no lo usa.

---

## 0. What you propose

Separate two questions that v1.0 mixes in the same sample:

1. **Frequency (10M):** Are there enough independent cascades to measure?
2. **Economy (25 M):** Does the large waterfall pay the edge after costs?

v1.0 counts the clusters with the floor of 10 M and, with that same sample,
estima capacidad, coste y markout. Eso permite dos errores opuestos:

- that a frequent sample at 10 M makes an economy that only
  existe, si existe, en las cascadas de 25 M;
- requiring 30 clusters at 25 M kills the family per frequency although the few
  25M events are economically viable.

The proposed v2.0 separates the gates: **G4-F** decides if there is a sample;
**G6-E** decides if the economy of events ≥25M pays. None replaces
the other.

## 1. Why separate: the 30-day evidence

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

### 1.1 Pre-flight 2026-11-29 (free, without purchasing data)

Three checks were run on the 30-day CSV. The detail is in
`docs/H12-CHECKS-GRATIS.md`.

**Venue parity.** Only Binance crosses the 10M floor:

| Venue | Minutes-shot | Raw Clusters | Effective | 25M | Maximum 5 min |
|---|---:|---:|---:|---:|---:|
| Binance | 8 | 5 | 4 | 1 | 26,78 M |
| Bybit | 0 | 0 | 0 | 0 | 8,40 M |
| OKX | 0 | 0 | 0 | 0 | 4,43 M |

The v1.0 venue, Bybit, has **zero** events in the sample. v2.0 does not
can inherit «venue Bybit» without resolving this contradiction.

**25 M adjusted.** The only event is Binance ETH 2026-07-15 12:53: 26.78 M in
rough. With cross-check ratios (0.807 ETH; 0.855 total; 0.949 window)
remains at **21.61-25.41 M**: crosses the threshold. At 20 M there is 1 event; at 25M, 1;
at 30 M, 0. There is no other event other than 26.78 M between 20 and 30 M.

**Gates 10/20.** With 1 event every 30 days (12.17/year), P(≥10 events)=0.772.
With 10 events and 50% fill, P(≥20 fills)=0.563; the median is 20 and the
5th percentile is **15**. The joint probability is **0.686** with 50% fill,
0.468 with 40% and 0.173 with 30%. If the 25M event does not survive the adjustment,
is 0. The 20 fill gate is the median, not a conservative floor: a model
correct he misses it 43.7% of the time.

**Budget.** CryptoStruct: €250 = 375 instrument-days; BTC 12m = 365;
BTC+ETH 12 m = 730 = €500. The only 25M event is ETH; BTC-only does not have
prior of 25 M. The minimum viable for v2.0 is €500; €250 only covers BTC 12
m o BTC+ETH 6 m, y ambos probablemente fallan.

**Consequence:** v2.0 is ready to freeze only after deciding
(a) venue Binance o Bybit, (b) 500 € para BTC+ETH 12 m o un alcance menor, y
(c) if the 26.78 M is confirmed with a third source. The recommendation is
Primary Binance, €500 and event confirmation; 20 fills remains
only if the risk of false negative is declared.

## 2. Definition of 10 M and 25 M in this proposal

- **10 M:** notional settled in the 5-minute window, the same floor of the
  v1.0 trigger. It is the unit of **frequency**.
- **25 M:** notional settled in the 5 minute window, a subset of the
  former. It is the unit of **economics**.
- The probe is still **3,125 USD**; the laboratory brute is still
  **25,000 USD**. **25M is not our order size nor the gross of the
  laboratorio.**
- If what you want is a door with a capacity at **25 M position**, this
  proposal is useless: the $3,125 probe cannot test 25 M without a model
  of different impact. That would be another charter.

## 3. What does not change compared to v1.0

v1.0 is still the frozen version. The proposed v2.0 inherits, without
touch them, except for the venue decision that the pre-flight blocks:

- venue: **pending decision**. v1.0 fixes Bybit USDT perpetual, but the
  pre-flight (§1.1) only finds events on Binance; Bybit and OKX have zero
  at 10 M in the sample. “Bybit” cannot be frozen without resolving it;
- 12 month window, without holdout;
- trigger of 1 min ≥5 M, 5 min ≥10 M, ≥5 records and 30 min separation;
- probe of 4 post-only orders of 3,125 USD at 0/2.5/5/10 bp, cancellation at 60 s;
- conservative fills model from §4.2 of v1.0;
- G0 (alcance), G1 (procedencia), G2 (liquidaciones), G3 (libro), G5 (fills),
  G7 (fuga) y G8 (presupuesto ≤250 EUR y ≤40 h);
- the cheap clearance-only checkpoint before buying L2.

The only thing that changes is the separation of **G4** and **G6** into **G4-F** and **G6-E**,
and the removal of the conditional pass: v2.0 only supports GO or NO GO. I don't know
relax no other gate. Pre-flight does not change the gates, but blocks the
venue inheritance: 30-day evidence only exists on Binance.

| Pregunta | v1.0 | v2.0 propuesta |
|---|---|---|
| Is there enough sample? | G4, counted at 10 M | **G4-F**, counted at 10 M |
| Does the economy pay? | G6, on the complete sample and with a gross of 25 k | **G6-E**, on the subset ≥25 M |
| Does one door compensate for the other? | Not explicit | **Prohibited**: 2×2 matrix |
| Is a partial pass possible? | CONDITIONAL GO in G4/G6 | **No**: no CONDITIONAL GO; each door passes or not |

## 4. G4-F — Puerta de frecuencia (10 M)

**Question:** Are there enough independent clusters at 10M to measure?

**Cluster definition:** that of v1.0 §3.1. A 10M cluster is an event with
5 min ≥10 M, ≥5 records, minimum separation of 30 min from the previous one and
deduplication per week and direction. 25M events are **not** counted elsewhere
time as 10M clusters: they are the same cluster with a larger label.

**Pass criteria (unchanged from G4 v1.0):**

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
It can be evaluated "in general": it is evaluated on the venue that freezes.

**What authorizes:** only the passage to the next data section (L2 of the windows
of event) and the economic evaluation. **Does not authorize GO.**
**What it doesn't do:** It doesn't measure capacity, cost, markout or P&L; does not say that
estrategia sea buena; no autoriza L2 si falla.

## 5. G6-E — Economy Gate (25 M)

**Question:** in large cascades, does the passive probe win after costs
y aguanta el escenario adverso?

**Definition of 25M event:** subset of the 10M clusters whose
notional liquidated in 5 min is ≥25 M. The same 30 min separation applies
and the same deduplication; a 25M event is not counted twice. They are used
**all** 25M window events, not the best.

**M25 pre-flight** The only event in the sample is Binance ETH
2026-07-15 12:53: 26.78 M gross, **21.61-25.41 M** adjusted for the bias of the
manifold. At 20 M there is 1 event, at 25 M 1, at 30 M 0. The observed rate is 1/30
days; the simulation of the gates is in §1.1 and in `docs/H12-CHECKS-GRATIS.md`.

### 5.1 Minimum evidence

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

- **≥2 fills per event on average**, that is, ≥20 fills with 10 events. It is the
  same 50% rate with which v1.0 reaches 100 fills with 200 orders.
- **≥1 fill in at least half of the events**, so that the total does not depend
  de una sola cascada.
- **No hay tramo de 5-9 eventos ni GO CONDICIONAL.** Menos de 10 eventos o
  less than 20 fills is **NOT EVALUABLE → NO GO**, not a partial pass.

**Risk of false negative (pre-flight).** With the observed rate and fill of the
50%, the joint probability of passing 10 events and 20 fills is **0.686**; with
40% fill, 0.468. 20 is the median of Binomial(40; 0.5), not a percentile
conservative; the 5th percentile is **15**. Maintaining 20 requires declaring that risk.

The 100 fills of G5 are still measured on the full 10 M sample.

### 5.2 Economic criteria

They are evaluated **only** on the 25 M subset, with the probe of 3,125 USD and the
conservative v1.0 model:

| Criterio | Umbral |
|---|---:|
| Profundidad a 10 pb en el lado pasivo | p25 ≥2× 25 k; mediana ≥5× 25 k |
| Aggressor volume of the event | p25 ≥1× 25 k |
| Coste all-in | ≤25 % del movimiento absoluto mediano a 5 min y ≤0,25 R |
| Medium net markout at 1 min | >0 after costs |
| Markout adverso p95 a 1/5/30 min | ≤1 R |
| Fills model | calibrated according to §4.3; latency ×2 and tail ×2 do not turn the median negative; zero overfills |

Capacity is still measured against lab gross (25k), not against
the 25 M of the event. The 25 M select the large waterfalls; they don't change the
probe size.

**The markout that decides is 1 minute**, which is the real life of the probe
(§4.1 of v1.0). The markouts at 5/30/60 min are diagnostic and do not rescue the
puerta: un evento con 146,7 pb a 60 min y −3,3 pb a 1 min no pasa G6-E.

**What authorizes:** only the judgment that the economy of events ≥25 M is
viable with the conservative model. **Does not authorize GO on its own.**
**What it doesn't do:** Does not count 25M events as additional frequency; does not lower the
suelo de 10 M; no usa el mejor evento; no autoriza capital.

## 6. Decision matrix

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

## 7. How to measure it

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

## 8. What this proposal does not do

- Does not edit v1.0: `docs/AUDIT-H12-DATOS.md` is still frozen and with its hash.
- It does not pre-register H12, it does not assign a test number and it does not modify `TRIALS.md`.
- No compra datos, no usa L2 y no calcula P&L.
- Does not use the holdout 2026-12-01/2027-05-31.
- It does not decide entry, exit, stop, size or schedule of a strategy.
- It does not convert a GO from the audit into a pre-registration: that would be a document
  separado y posterior.

## 9. Points to close before freezing

This is a proposal, not a frozen v2.0. Before creating the v2.0 file
definitely must be confirmed:

1. **What does 25 M.** mean? The proposal assumes notional settled at 5 min. If
   you want 25 M position, you have to change the probe and the impact model; No
   is this proposal. **Robustness:** the only event in the sample is in
   21.61-25.41 M after adjustment; a third source is needed by 2026-07-15.
   Without confirmation, the 25M count **is not 0: it is indeterminate between 0 and
   1**. It is only 0 if the daily ETH correction is applied (0.807 → 21.61M);
   with the total ratio (0.855 → 22.90 M) or that of the window (0.949 → 25.41 M)
   is still 1. That's why it is not used as an anchor until the third source
   set the value.
2. **G6-E minimums.** 10 events, ≥20 fills (2 per event on average) and ≥2
   events by address. There is no section of 5-9 events or CONDITIONAL GO.
   **Pre-flight:** with the observed rate and fill of 50%, P(joint)=0.686;
   with 40%, 0.468; 20 is the median and the 5th percentile is 15. Decide if
   maintains 20 (declaring the risk) or drops to 15 / coverage per event.
3. **Calibration.** If G6-E uses the model calibrated on the 10 M sample or
   requires its own calibration in 25 M events. The conservative option
   is to use the 10 M model and declare the extrapolation.
4. **Venue.** Binance (only with events in the sample) or Bybit (v1.0, zero
   events in 30 days). Binance signal + Bybit execution is another hypothesis.
5. **Budget and scope.** €500 for BTC+ETH 12m is the minimum viable;
   250 € solo cubre BTC 12 m o BTC+ETH 6 m, y ambos probablemente fallan.
6. **Confirmation of the 25 M event.** Third source for 2026-07-15; without
   her, the 26.78 M is not used as a calibration anchor.

**Closed in this review:** the absolute minimum of 30 fills and the range of 5-9
events. With 4 orders per event, 5 events produce at most 20 orders
(30 fills is impossible) and 9 produce 36 (30 fills would require 83% fill,
compared to 50% conservative). The floor goes to ≥20 fills with 10 events and G6-E does not
concede pase condicional.

## 10. Freezing procedure

Si la propuesta se aprueba:

1. The pre-flight and its decisions are frozen: venue, budget and
   confirmation of 25 M. The final file cites the SHA-256 of
   `docs/H12-CHECKS-GRATIS.md` y de `scripts/h12_free_checks.py`.
2. A separate file, `docs/AUDIT-H12-DATOS-v2.md`, is created with the text
   completo de la v2.0.
3. Its SHA-256 is calculated and published in the commit, the same as v1.0.
4. v1.0 **is not edited**. It remains like the frozen historical version.
5. Only after the audit passes G4-F and G6-E is a pre-record written
   separate. That pre-registration would touch `TRIALS.md`; This proposal does not.

## 11. Referencias

- `docs/AUDIT-H12-DATOS.md` — charter v1.0 congelado.
- `docs/H12-ESTUDIO-REVERSION.md` — 5 clusters at 10 M, 1 at 25 M; reversion
  descriptiva.
- `docs/H12-CROSSCHECK-TARDIS.md` — collector cross-check; 10M yes, 25M no
  on the sneaky day.
- `docs/H12-CHECKS-GRATIS.md` — venue parity, 25M adjusted and simulation
  the gates 10/20; pre-flight of 2026-11-29.
- `docs/PLAN-2027.md` — regla 10 y presupuesto.
- `docs/TRIALS.md` — registro de ensayos; no se modifica.
