# Pre-registration — actual execution cost model

**Fecha:** 2026-11-27.
**Status:** frozen and committed **before** calculating any spread or adjusting
no model.
**What it is not:** It is not a strategy family. Does not produce P&L, does not add tests to
`docs/TRIALS.md` (still at 53) and cannot promote anything. It is the measurement of a
input that today is assumed in the ten verdicts of the laboratory.

## 1. El problema

All families were judged with a declared cost by eye: **6 bp per side** in
H5, **10 sc per side** in H8, H9 and H10. It is the only input that appears in the ten
verdicts and the only one that no one measured. If the real cost of the long tranche is 25 bp
On the other hand, the conclusion "lose little" of H9 becomes "lose three times as much"; Yeah
is 5 bp, some conclusion changes the other way around. And without real cost there is no **capacity**:
It is unknown how much capital the edge supports before the impact eats it up.

## 2. Unidad de medida (declarada antes de mirar)

**Cost per side, in bp of notional**, for an order of size `S` USD:

```
coste_lado_bp(S) = (VWAP_compra(S) − VWAP_venta(S)) / (2 · mid) · 10.000
```

where `VWAP_compra(S)` is the average price of going through the sales book until
complete `S` USD and `VWAP_venta(S)` to go through the purchase. The cost of round trip
return is `2 × coste_lado_bp`. Everything is published in pb; the equivalent in R is
It calculates with the notional of each family, never the other way around.

## 3. Fuentes, cobertura y el bloqueo declarado

`fapi.binance.com` (futures) **responds with geoblocking from this
machine** (“Service unavailable from a restricted location”), so the workbook
Binance perpetuals cannot be sampled directly. It is stated here, before
de medir, lo que se usa en su lugar:

| Source | What it contributes | Paper |
|---|---|---|
| **OKX SWAP** (`/api/v5/market/books`, 400 niveles) | libro real de perpetuos | **primaria** para impacto y spread directo |
| **Binance spot** (`data-api.binance.vision/api/v3/depth`) | libro real de spot, misma casa | contraste de spread |
| **Frozen Daily Bars** (`data/h10/perp_daily.csv`) | OHLC of the 886 symbols | **offline estimator** with full coverage |

Pre-stated limitations: OKX does not list most of the long leg, so
that the direct sample will be biased toward big names; the small section only
It is characterized with the offline estimator. And an OKX book is not a Binance book: it
used as an order of magnitude and as a calibration of the *shape* of the impact, not as the
exact book in which it would be executed.

## 4. Stratification and sample

Cuvettes per **ADV** = 30-day median frozen panel `quote_volume`,
measured at the end of the panel, five fixed sections:

| Cubeta | ADV (USD) |
|---|---:|
| C1 | < 1 M |
| C2 | 1 M – 5 M |
| C3 | 5 M – 20 M |
| C4 | 20 M – 100 M |
| C5 | > 100 M |

**Direct sample:** up to **25 symbols per bucket**, taken in order
alphabetical of those that OKX lists (deterministic and reproducible, without choice
discretionary), with a minimum of **8 per bucket** for the bucket to count.

**Order sizes:** `S ∈ {500, 1.562, 3.125, 12.500}` USD. They cover the notional
of the quintile of H10 (278-1,389 USD), that of H5/H9 (3,125) and double, to see the
curvatura.

## 5. Estimadores

**Direct spread (book):** `(ask₁ − bid₁) / mid × 10.000` bp, with a minimum of 20
levels per side; If the book does not cover `S`, the symbol does not provide that size.

**Estimador offline (Corwin-Schultz, 2012),** sobre barras diarias congeladas:

```
β = [ln(H_t/L_t)]² + [ln(H_{t+1}/L_{t+1})]²
γ = [ln(max(H_t,H_{t+1}) / min(L_t,L_{t+1}))]²
α = (√(2β) − √β) / (3 − 2√2) − √(γ / (3 − 2√2))
S_cs = 2(e^α − 1) / (1 + e^α)
```

The **median of 21 days** is taken per symbol, negative values ​​are set to 0
(paper convention) and the result is read as a round-trip spread: the cost
on each side is `S_cs / 2`.

**Modelo declarado:**

```
coste_lado_bp(S, ADV) = α + β · sqrt(S / ADV)
```

adjusted by OLS on the matched sample (symbol, size) of the direct book,
with `ADV` in USD. α, β, R² and the median absolute error are published.

## 6. Puertas, declaradas antes de medir

| # | Puerta | Umbral |
|---|---|---:|
| G1 | Symbols with valid book (≥ 20 levels) | ≥ 60 |
| G2 | R² del ajuste | ≥ 0,50 |
| G3 | Median absolute model error | ≤ 8 bp |
| G4 | Monotony: median cost (12,500) > cost (500) in each bucket with sample | in all |
| G5 | Book Coherence vs Corwin-Schultz (Spearman, Common Symbols) | ≥ 0.50 |

**If G1-G4 fails:** the model is declared **unusable** and the sensitivity is made
with the declared *fallback*—the empirical median cost per bucket and size, without
adjusted curve—and all the measurement conclusions lose strength and become
etiquetan como tales.

**If G5 fails:** the offline estimator is not used for the non-book segment; those
cubetas se reportan como «no medidas» en vez de rellenadas.

## 7. Techo de capacidad

**Capacity** of a bucket = greater `S` of the fine grid (100 USD to 2 M USD, steps
logarithmic values ​​of 0.1 decades) such that `coste_lado_bp(S) ≤ umbral`, for the two
thresholds that the laboratory already uses:

- **6 bp per side** — the declared cost of H5.
- **10 bp per side** — the declared cost of H8, H9 and H10.

It is published per bucket as range (median and p25-p75 of bucket symbols).
The global ceiling is that of the bucket in which each family operates, not the best in the world.
tabla.

## 8. Application to archived families

Without re-running any simulator, without touching panels, rules, thresholds or the
holdout. Only the cost is re-expressed, which is linear in the notional:

```
neto' = precio + funding − operaciones · nocional · coste_lado_bp / 10.000
esperanza' = neto' / (operaciones · 250)
```

With the published components of each file (price, funding, cost, number of
operations and notional) is published, by family: net and expectation with the cost
declared, with the cost measured in the median of its bucket and with the p75 of its
tray. Each family's bucket is assigned by the ADV of its symbols, not by its
resultado.

**What is declared in advance:** if with the measured cost any family crosses a
door, **is not unarchived**. The window is worn out and this exercise only measures
how much their numbers were wrong, not whether they were dropdowns.

## 9. What is not done

- The holdout 2026-12-01/2027-05-31 and the frozen panel of H10 are not touched.
- No se modifican reglas, umbrales ni veredictos congelados.
- No tests are added: `TRIALS.md` remains at 53.
- The sample is not chosen after seeing any spread: the rule is alphabetical.
- A model is not reported if G1-G4 fails: the fallback is reported and it is said.

## 10. Artefactos previstos

- `scripts/measure_execution_cost.py` — muestreo, ajuste y puertas.
- `data/cost/books.json`, `data/cost/model.json`.
- `docs/MEDICION-COSTE.md` — results and sensitivity of families.
