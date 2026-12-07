#H5 re-made over frozen H10 panel

*(H5 = price bet with funding bias. Pre-registered as carry; the
label changed when measuring the nullity of the engine, not here: the figures of this
document are the same as those published.)*

**Short answer:** The verdict doesn't change, and the extended panel reinforces it. H5 remains archived. The configuration
that respects its rules on the panel fails the door of hope due to a factor
of 7.6. Correction of survival bias did not hide a result
drop-down, and the only configuration past the simple doors added
fails the top-5 **in each year separately** and depends on five operations. He
extended panel, which the first version considered unreachable, adds PBO, DSR and
CPCV (§3.1): the DSR of k = 4 with 54 trials is 0.08 in 2020-2024 and 0.21 in
2020-2026.

**Fecha:** 2026-11-27. **Ventana:** 2025-01-01 / 2026-10-31.

**Version notice:** The first version of this measurement used its own engine
con episodios semanales forzados. Validado contra `server/funding_xs.py`, ese
engine **undervalued** hope by half (0.0155 R versus 0.0301 R in the
H5 majors). The numbers below are those of the validated engine; §1 documents the
reconciliation and §5 what the first version said wrong.

## 1. Validation against the original simulator

Before accepting the numbers as good, `server/funding_xs.py` was run over 20
H5 majors and the OOS window: play what was published (400 episodes, 800
operations, PF 1.1114, expectation 0.0301 R, price 6,672.63, funding 856.80). He
current panel and code are the correct reference.

Then my engine was taken to the H5 conventions and they went out one by one:

| Cumshot | Episodes | Ops | PF | Hope | Price | Funding | No top-5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Publicado (funding_xs)** | 400 | 800 | 1,1114 | 0,0301 | 6.672,63 | 856,80 | −1.863,63 |
| **A · convenciones de H5** | 400 | 800 | **1,1114** | **0,0301** | **6.672,63** | **856,80** | −1.920,65 |
| B · A con episodio semanal forzado | 656 | 1.312 | 1,0733 | 0,0155 | 6.672,63 | 856,80 | −2.180,85 |
| C · A without `ffill` (delisted at last price) | 400 | 800 | 1.1114 | 0.0301 | 6,672.63 | 856.80 | −1,920.65 |
| D · A with a minimum 60-day deposit | 423 | 846 | 1.1223 | 0.0334 | 7,819.74 | 840.53 | −876.06 |
| E · my original engine (weekly, without ffill, 60 min.) | 696 | 1,392 | 1.0806 | 0.0174 | 7,819.74 | 840.53 | −1,200.01 |

**A reproduce H5 exactamente** en episodios, operaciones, PF, esperanza, coste
(0.0075 R), price and funding P&L. The net difference is USD 57.03 (0.9%) because
`funding_xs` publishes capital composite of daily returns
(`(1+d).prod()−1`) while A adds up the episodes; the top-5 differs in the same
$57.02. It is not a motor discrepancy, it is a unit of account, and it affects
igual a las dos cifras.

**What each convention moves:**

- **Episodio persistente frente a semanal forzado: la diferencia grande.** H5
  keeps the position open as long as the symbol remains in the portfolio; my engine
  He closed it and reopened it every Monday. That doubles the operations (800 → 1,312) and
  the costs (1,500 → 2,460) without gaining P&L, and **splits hope by two**
  (0,0301 → 0,0155) y baja el PF (1,1114 → 1,0733).
- **Signal with 60 minimum days compared to 90 strict:** 23 more episodes and something
  more hope (0.0334), because it enters new symbols sooner.
- **`ffill` vs. close at last price: no effect on the 20 majors.**
  None of them delisted in the window, so the majors do not validate that path. Yeah
  import into the H10 panel, where the unlisted ones are inside; the engine
  validated closes at the last available price and pays exit cost.
- **Funding:** the H5 panel comes with `rate` and `interval_h` and its motor normalizes to
  8h (`rate × 8 / interval`); The H10 panel shows the daily funding already added.
  With intervals of 8, 4 and 2 hours, this normalization is not harmless, but the funding of
  The candidate weighs little (856 out of 6,086) and does not change any conclusions. The net of
  H5 is $6,086.46 (composite daily curve, what the account would see); 6,029.43 is
  the arithmetic sum of its legs —price 6,672.63 + funding 856.80 − costs 1,500—,
  which serves to attribute, not to count.

## 2. What was changed and what was not

| Se cambia | Se mantiene intacto |
|---|---|
| The universe: 20 majors → the frozen panel | Signal: 7-day funding average, z-score of 90 |
| | Cartera: quintil inferior largo, superior corto, dollar-neutral |
| | Exposure: USD 25,000 gross, same notional per position |
| | Rebalancing: Monday at UTC close, weekly, **persistent position** |
| | Cost: 6 bp per position per side |
| | A: 250 USD; doors in R and in dollars, not in pb |

H10 frozen panel starts on 2023-01-01, but `data/h10ext` rebuilds
the same panel since 2020-01 with the same construction and own hashes. With the
the development block (2020-2024) **does** reproduce, and PBO, DSR and CPCV are
calculated in §3.1; The previous version of this document said that it could not be done.
The window 2025-01/2026-10 has already been spent by H5: **nothing here can confirm a
hypothesis**; only the ruling is informative.

## 3. Results, with the engine validated

| Settings | By side | Notional | Ops | Net (legs) | Composite | PF | Hope | Cost | No top-5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Quintil sin filtro de liquidez | 127 | 98 USD | 19.946 | +12.781 | +16.130 | 1,1427 | 0,0026 R | 0,0003 R | +9.388 |
| **Quintile with panel filter** | **9** | **1,389 USD** | **9,404** | **+15,594** | **+20,260** | **1.1575** | **0.0066 R** | 0.0006 R | +9,378 |
| k = 4 on the filtered panel | 4 | $3,125 | 1,168 | +38,870 | +24,590 | 1.2409 | 0.1331 R | 0.0075 R | +2,077 |

**Net (legs)** is price + funding − costs and serves to attribute where it comes from
the result; **composite** is the daily capitalized curve, the only figure
laboratory accountant. Doors are measured in R per operation, so do not
depend on this column. The difference does not always go in the same direction: in
the quintile the compound exceeds the legs and at k = 4 it remains far below
(24,590 versus 38,870), which is the carryover of a portfolio of 8 positions.

| Door | Threshold | No filter | **Panel Filter** | k = 4 |
|---|---:|---|---|---|
| Operaciones | ≥ 100 | 19.946 ✔ | 9.404 ✔ | 1.168 ✔ |
| PF | > 1,10 | 1,1427 ✔ | 1,1575 ✔ | 1,2409 ✔ |
| Esperanza | > 0,05 R | 0,0026 ✘ | **0,0066 ✘** | 0,1331 ✔ |
| Coste | < 0,25 R | 0,0003 ✔ | 0,0006 ✔ | 0,0075 ✔ |
| No top-5 (total) | > 0 | +9,388 ✔ | +9,378 ✔ | +2,077 ✔ |

**Faithful configuration misses hope by 7.6×** (0.0066 vs. 0.05). The
two others fail by 19× and by none.

## 3.1 PBO, DSR and CPCV with the extended panel

The first version of this document stated that the 2020-2024 block could not be
reproduce and that is why there was no PBO, DSR or CPCV. It was fake: `data/h10ext`
covers 2020-01/2026-10 with the same panel and the validated engine runs on it. He
calculation lives in `scripts/selection_h10ext.py` and its output in
`data/h10ext/selection.json`.

**Search space:** the three geometries of §3, not one more. are not added
variants to have more columns: that would be a new search and another trial.
The daily matrix is ​​1,675 days (2020-2024) and 2,344 (2020-2026); CSCV with 10
bloques y 252 particiones; CPCV con 10 bloques, 2 de test y purga de 1, 45
roads; cost 6 bp, that of measurement.

| Window | Days | PBO (≤ 0.20) | CPCV low median | Medium OOS Range |
|---|---:|---:|---:|---:|
| 2020-04 / 2024-12 | 1.675 | 0,2063 | 4,4 % | 81 % |
| 2020-04 / 2026-10 | 2.344 | 0,1825 | 11,1 % | 81 % |

| 2020-04 / 2024-12 | Ops | Compuesto | PF | Esperanza | Sin top-5 | Sharpe diario | DSR(3) | DSR(54) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Quintil sin filtro | 15.324 | +111.367 | 1,1809 | 0,0117 R | +32.834 | 0,0979 | 0,9974 | **0,9641** |
| Quintil con filtro 5M | 14.104 | +68.108 | 1,1390 | 0,0100 R | +20.591 | 0,0787 | 0,9723 | 0,8284 |
| k = 4 con filtro 5M | 2.794 | +12.944 | 1,0625 | 0,0275 R | **−4.130** | 0,0223 | 0,3210 | **0,0798** |

Over 2020-2026 the DSR(54) are 0.9912, 0.9299 and **0.2080** in the same order.

**DSR(3)** uses the empirical dispersion of the three geometries; **DSR(54)** uses the
threshold of 54 trials under independent nulls (Var(SR) = 1/T), which is the
laboratory multiple. They are not the same number: the second is more demanding and
no se mezclan.

**Lo que dicen.**

- The PBO is on the edge: 0.2063 on the development block—six thousandths per
  above the threshold—and 0.1825 in the entire section. With three configurations that
difference is noise; The honest thing is to say "on the edge", not pass or fail.
- The CPCV is low (4.4% and 11.1% of roads below the median, OOS range
  medium 81%): the geometry chosen in-sample usually stays above the
  median out-of-sample. Space is not an overfitting machine.
- But the chosen geometry **is never k = 4**: it wins 1 of 45 paths in the block
  development and 0 of 45 in the complete. It is the worst in Sharpe in both
  windows and its DSR(54) is 0.0798 and 0.2080, far from 0.95 even before
  deflate for 54 trials. Your 2025-2026 gate pass does not survive the
  extended window, which is what the top-5 for the year already warned.
- The quintile does have a statistically real edge over 2020-2026 (DSR(54)
  0.96/0.99), but your hope is 0.010-0.012 R per trade on the block
  development and 0.0026-0.0066 R in 2025-2026: between 4 and 19 times below the
  umbral de 0,05 R. Significativo no es desplegable.

**Limits.** Three configurations are a poor space: the PBO and the CPCV are
much thicker than with a grid, and that is why they are reported with their number of
partitions. The 2020-2024 block shares the parameters with the development of H5
of the signal (7 days, z of 90) about another universe, so it is not a sample
100% independent. And the DSR(54) is a threshold under nulls, not the dispersion
empirical ledger of 54 trials, which is not saved.

These three metrics are a selection diagnosis on already archived families:
They do not add trials, they do not change verdicts and they do not touch the holdout.

## 4. Why faithful configuration fails

By geometry, not by sign. The expectation of H5 is measured **per operation and in R**,
and R is set at 250 USD while the notional per position is divided by `k`:

- Original H5: 4 per side of 20 → 3,125 USD per position → 0.0301 R per trade.
- H10 panel, quintile: 9 per side of 45 → 1,389 USD per position → 0.0066 R.

To reach 0.05 R with positions of 1,389 USD it would take 0.9% weekly per
position; the quintile differential in 2025-2026 is 44-98 bp per week. **The
door is unreachable as soon as the amplitude drops the notional**, regardless of the
signal quality.

This is not fixed by bias correction: the 20 majors were not just a
skewed sample, were also the geometry that made the H5 gate measurable.

## 5. The configuration that happens and why it is not valid

With 4 positions per side of $3,125 on the filtered panel, H5 passes PF
(1,2409), esperanza (0,1331 R), coste y **el top-5 agregado** (+2.077). Mi primera
version said that it failed top-5 with −7.161: that was the weekly engine, and it was
wrong. With the engine validated the aggregate passes, but when broken down by year:

| Year | Net (legs) | No top-5 | Price | Funding |
|---|---:|---:|---:|---:|
| 2025 | +30.074 | **−2.463** | +22.015 | +9.165 |
| 2026 | +8.796 | **−9.237** | −14.849 | +24.729 |

**Fails the top-5 in each year separately**, which is the standard with which
archived the raw variant of H5 (“negative top-5 in each subperiod”). In 2026 the
positive net depends on five operations that are worth more than the entire year, with
the relative price losing 14,849 USD and the funding saving the account.

And it's not the geometry of H5: 4 of 45 eligible is 9% of each queue, not the
20% quintile. It's a bet at the end of the panel with position size
of H5 — a different hypothesis, chosen **after** seeing that the quintile does not
It arrived, on an already worn window.

## 6. What does change with the panel

- **Survival bias was not the cause of the bug.** Corrected, the quintile
  broad earns more dollars in total: **20,260 composite** compared to H5's 6,086
  on its OOS (or 15,594 legs vs. 6,029), a lead of $14,174 with the
  laboratory accounting criteria. The previous version of this phrase remained
  15.594 de patas a 6.086 compuesto y publicaba 9.508: eran unidades distintas.
  With either measure, you still don't reach the door per operation.
- **In the long stretch the funding rules.** In the concentrated configuration the
  funding contributes 33,894 USD and the price 7,166 (83% of the gross), when in H5 the
  price was 89%. In **that** configuration the diagnosis "is not carry, it is
  disguised momentum" does not play. But it is not H5: 4 of 45 eligible is the
  9% of each tail, not their quintile, and it is a different portfolio. In **H5** the
  Engine permutation confirmed the opposite of what this section suggests:
  con precios constantes su pata de funding pierde sola (ver
  `docs/ARCHIVO-H5.md`). The carry appears concentrated in a few weeks, and there
  falla.
- It's the same as what rule 10 screening said — 80.51 bp captured vs.
  240 required—, now with P&L.

## 7. Is it worth it?

**Like resurrection, no.** The window is worn out, so no results
positive would be admissible; the faithful configuration fails by 7.6×, and the one that passes the
Simple doors fail the top-5 per year and it is not the geometry of H5.

**As information, yes, and it is already paid for.** Close the doubt of the bias of
survival and shows that the problem of the long stretch is of **scale and
concentration**, not lack of funding.

**The only thing it leaves open** is a new family, not H5: the end of the panel
with fixed position size, which passes PF, expectation and cost and fails by
concentration. I would try with data after 2026-10-31 and with pre-registration
own, counting the essay. It is not reserved now or tested on the holdout.

## 8. Contabilidad

Three measured configurations (plus the five validation runs, which are not
strategy variants but the same engine with different conventions).
`docs/TRIALS.md` goes from **50 to 53** trials. None are promotable, but
counting them prevents one day from choosing the configuration that PF passed without saying that it was
probaron tres.

## 9. Artefactos

- Re-measurement engine: `scripts/h5_on_h10_panel.py` (weekly episodes;
  preserved for traceability, **its numbers are replaced** by those below).
- Validation and persistent engine: `scripts/validate_h5_engine.py`.
- Salidas: `data/h10/validation_h5.json` y `.log`; `data/h10/h5_on_h10.json`.
- Original rules: `docs/PRE-REGISTRO-H5.md`; file: `docs/ARCHIVO-H5.md`.
- Panel: `docs/ARCHIVO-H10.md`.
