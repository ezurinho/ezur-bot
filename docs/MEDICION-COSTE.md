# Measurement of the real cost of execution

**Verdict:** the adjusted model **is not usable** —two of its five doors fail
pre-registered—and the declared *fallback* is applied (empirical medians per bucket
and size). What was measured does work, and corrects an assumption that was in the ten
laboratory verdicts: **the declared cost was conservative in the majors and
It is below reality in the small section**.

**Date:** 2026-11-27, a single photo of the book. **Pre-registration:**
`docs/PRE-REGISTRO-COSTE.md`, committed before measuring.

## 1. Puertas

| # | Puerta | Umbral | Resultado | |
|---|---|---:|---:|---|
| G1 | Symbols with valid book | ≥ 60 | 125 | happens |
| G2 | R² del ajuste | ≥ 0,50 | **0,1872** | **falla** |
| G3 | Error absoluto mediano | ≤ 8 pb | 3,29 pb | pasa |
| G4 | Monotony cost(12,500) > cost(500) | in all | 5/5 buckets | happens |
| G5 | Spearman Corwin-Schultz vs libro | ≥ 0,50 | **0,2312** | **falla** |

El ajuste `a + b·sqrt(S/ADV)` da `a = −2,37` y `b = 673,1`: un intercepto negativo
which predicts negative cost on small orders. The reason is that the dispersion of
spread **between symbols of the same bucket** dominates over the size effect; he
added model does not collect it. By rule §6 of pre-registration, **the model is
discarded and not used for anything**, not even for capacity.

## 2. Measured cost (pb per side), medians per bucket

125 symbols, 25 per bucket, OKX SWAP books with at least 20 levels per side.

| Cubeta | Spread | 500 USD | 1.562 USD | **3.125 USD** | 12.500 USD |
|---|---:|---:|---:|---:|---:|
| C1 < 1 M | 15,41 | 14,10 | 21,23 | **31,25** | 98,97 |
| C2 1-5 M | 6,50 | 8,27 | 12,14 | **17,82** | 47,98 |
| C3 5-20 M | 3,68 | 5,13 | 7,31 | **10,40** | 22,91 |
| C4 20-100 M | 2,00 | 2,37 | 3,51 | **5,23** | 8,64 |
| C5 > 100 M | 1,20 | 0,74 | 0,99 | **1,33** | 2,17 |

**Contrary to what the laboratory assumed:**

- **H5 declared 6 bp per side in majors: the reality is 1.33-5.23 bp.** Your numbers
  They were on the conservative side.
- **H8, H9 and H10 declared 10 bp:** correct or conservative in names with more than
  5M ADV (1.33-10.4 bps), but **2-3 times short below 5M** (17.8-31.25
  bp). The liquidity filter from H10 to 5 M turns out to be, without having looked for it, the
  border where the real cost goes beyond what was declared.
- **In the small section the spread alone already costs more than the entire budget:**
  15.4 bp in C1 compared to the 10 bp declared for a full round trip.

## 3. Techo de capacidad (interpolando las medianas medidas)

Largest position size at which the measured cost does not exceed the declared one:

| Cubeta | ≤ 6 pb/lado | ≤ 10 pb/lado |
|---|---|---|
| C1 < 1 M | < 500 USD | < 500 USD |
| C2 1-5 M | < 500 USD | 500 – 3.125 USD |
| C3 5-20 M | 500 – 3.125 USD | 500 – 3.125 USD |
| C4 20-100 M | 3.125 – 12.500 USD | ≥ 12.500 USD |
| C5 > 100 M | ≥ 12.500 USD | ≥ 12.500 USD |

Reading: **Lab's $3,125 positions are right on the edge of
capacity of C4 and above that of C3.** Scaling to $25,000 per position requires
C5, and therefore abandon the long section. The $25,000 gross portfolio is not
the problem - the notional per position is - but there is no longer any margin: at 12,500
USD per position in C3 the cost eats 23 bp per side.

## 4. The two contrasts that failed, and why it matters

**Corwin-Schultz on daily bars does not work here.** Gives 35-103 bp spread
—20 to 30 times the actual book—and its rank correlation with the book is 0.23. He
estimator assumes a continuous pricing process with microstructure noise; in
crypto daily range is dominated by volatility, not spread. by the rule
§6, **cubes without a book are not filled**: C1 and C2 are measured only by the
symbols that OKX lists (92 of 167 and 164 of 332), which skews those buckets toward
the biggest names in each section. The actual cost of the end of the panel is, if
acaso, **peor** que lo reportado.

**Binance spot book is 2.0× wider than OKX perpetual** (5.65 bps
compared to 2.83 in the 7 comparable symbols). Confirm that using the perpetual as
reference is correct and that the spot does not serve as a substitute.

## 5. Sensibilidad de las familias archivadas

Cost re-expressed on published components; nor a re-run simulator.

**The net amounts in this table are the sum of legs** (price + funding − costs), not the
compound curve: the exercise changes the cost without rerunning the engine, so no
you can recalculate the composition. With the laboratory criterion —net = curve
diaria compuesta— H5 candidata cierra en **6.086,46 USD** y H5 raw en **9.063,13**;
The difference with the 6,029 and 8,343 in the table is just composition (57.03 and 720.63
USD).

**Re-executed composite nets (2026-11-27).** About the frozen panels and the
misma ventana: H5 **6.086,46 USD** (patas 6.029,43), H8 **80,17** (80,10), H9
**−51.73** (−51.74) and, on the H10 panel with the validated engine, quintile with
filtro **20.259,96** (patas 15.594,43), quintil sin filtro **16.129,71**
(12,781.40) and k = 4 **24,589.97** (38,870.12). In H5, H8 and H9 the composition moves
between 0.01 and 57 USD because the period return is small; in H10 it moves thousands
of dollars and changes sign according to the geometry: the portfolio of ~250 positions
has enough daily volatility for the drag to weigh, and at k = 4 (8
concentrated positions) plays against. Control method: configuration
fiel de H5 da 6.029,43 de patas y 6.086,46 compuesto, exactamente la cifra que
publishes its engine; The H10 engine did not have a daily curve and was added for this
calculation (`scripts/validate_h5_engine.py`, key `neto_compuesto`).

**Why the measured net of H10 quintile only goes up 413 USD.** In that configuration
the cost is charged **for rebalancing on the 25,000 USD gross** —about 60
rebalanceos × 25.000 × 10 pb ≈ 1.500, que es su `costs` publicado (1.502,03)—, no
per operation on the notional of each position as in H5 (800 operations ×
3,125 × 6 bp = 1,500). The sensitivity scales that total by the quotient
measured/declared (`scripts/cost_sensitivity.py`), so the delta is 1,502.03 ×
(1 − 7.25/10) ≈ 413 (the table rounds the measured cost to 7.26 bp). The size of the adjustment does not measure the portfolio but how much
the statement was wrong: H10 declared 10 bp and the reality is 7.26 (reduction of the
27%); H5 declared 6 and reality 1.33 (reduction of 78%), which on the same
1.500 USD de coste da 1.167.

| Familia | Declarado | Medido | Neto declarado (patas) | Neto medido (patas) | Esperanza declarada | Esperanza medida |
|---|---:|---|---:|---|---:|---|
| H5 candidata | 6 pb | 1,33-5,23 | +6.029 | +7.196 / +6.221 | 0,0301 R | 0,0360 / 0,0311 R |
| H5 raw | 6 pb | 1,33-5,23 | +8.343 | +9.270 / +8.495 | 0,0525 R | 0,0583 / 0,0534 R |
| H8 spread entre venues | 7 pb | 1,33 | +80 | **+176** | 0,0094 R | **0,0208 R** |
| H9 basis spot-perp | 10 pb | 1,33-5,23 | −52 | **+115 / +40** | −0,0047 R | **+0,0105 / +0,0036 R** |
| H10 quintil (k=9) | 10 pb | 7,26 | +15.594 | +16.007 | 0,0066 R | 0,0068 R |
| H10 k=4 | 10 pb | 5,23-10,40 | +38.870 | +39.914 / +38.782 | 0,1331 R | 0,1367 / 0,1328 R |

**No verdict changes.** H5 continues to fail hope and top-5; H8 still without
sample (34 operations versus 100); H9 still without sample (44), with hope
0,0036-0,0105 R frente a 0,05 y PF 0,1356; H10 sigue fallando el cribado.

**But H9 changes sign**, and that is worth saying: with the real cost its net becomes
from −52 to +40/+115 USD. The stated cost was the majority of his loss, not the
sign. It is not unarchived—the family fails for sample, PF and hope, and the window
is worn out—but if the basis is ever revisited, cost is not the problem.

## 6. What goes into the plan

1. **The 10 bp per side is valid for symbols with more than 5 M ADV and not at all
   more.** Any future family that comes down from there must use the cost of their bucket
   or the capacity ceiling, not the generic 10 bp.
2. **Rule 10 with measured cost:** the `B ≥ 0,1 R + 2C` threshold is still correct,
   but `C` is no longer a constant. With 3,125 USD in C3 it is 10.4 bp per side,
   not 10; with 1,389 USD it is 7.3.
3. **Capacity ceiling goes into the design, not the review.** A portfolio of
   $3,125 per position on the long leg is already at the limit; ask for 25,000
   by position is to ask for another market.

## 7. Declared limits

- **A single photo** (2026-11-27). The spread varies with time and volatility; No
  There is history in books and it cannot be averaged.
- **OKX, not Binance.** Binance futures book is geo-blocked as of this
  machine. OKX is used as order of magnitude and shape calibration; yes Binance
  were narrower, the real cost would go down, not up.
- **25 symbols per bucket**, chosen alphabetically from those that OKX lists: in
  C1 and C2 that skews towards the oldest in each section.
- **Without collateral financing or transfer cost**, which H8 does
  declaraba aparte (1 pb).

## 8. Contabilidad y artefactos

Does not add trials: `TRIALS.md` remains at **53**. It is the measurement of an input, not a
strategy variant, and cannot promote anything.

- Pre-registration: `docs/PRE-REGISTRO-COSTE.md`.
- Measurement: `scripts/measure_execution_cost.py` → `data/cost/model.json`,
  `data/cost/books.json`.
- Sensibilidad: `scripts/cost_sensitivity.py` → `data/cost/sensitivity.json`.
