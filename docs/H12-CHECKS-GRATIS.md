# H12 — Checks gratis de pre-flight (2026-11-29)

**Status:** descriptive pre-flight. **It is not a backtest, it is not a pre-registration and
does not buy data.** Does not use L2, does not calculate P&L and does not touch holdout
2026-12-01/2027-05-31.
**Fuente:** `data/h12/audit/liquidations_full_20260807.csv`, cobertura
2026-07-08/2026-08-06, SHA-256
`c07351b498ea8cbe6e3255cff25f9d5bafd1b48c54019bd67ddeda7d2dc853c8`.
**Script:** `scripts/h12_free_checks.py`.
**Salida local:** `data/h12/free_checks/free_checks.json` (gitignored).

---

## 1. What has been executed

Three calculations on the ~30 day CSV that already existed:

1. **Venue parity:** the charter trigger for Binance, Bybit and OKX, with
   BTC/ETH, 1 min ≥5 M, 5 min ≥10 M, ≥5 prints, 30 min separation and
   deduplication per week ISO and address.
2. **25 M adjusted:** the only 25 M event recalculated with the
   Tardis cross-check bias (0.807 ETH; 0.815 BTC; 0.855 total;
   0.949 event window).
3. **Gates simulation:** probability of passing 10 events and 20 fills with the
   observed rate and with sensitivities of 0.5/1/2 events per 30 days, and with
   tasas de fill del 30/40/50 %.

## 2. Paridad de venue

| Venue | Minutes-shot | Raw Clusters | Effective clusters | Events 25 M | Maximum 5 min |
|---|---:|---:|---:|---:|---:|
| **Binance** | **8** | **5** | **4** | **1** | **26,78 M** (ETH, 07-15 12:53) |
| Bybit | 0 | 0 | 0 | 0 | 8,40 M (BTC, 07-14 15:32) |
| OKX | 0 | 0 | 0 | 0 | 4,43 M (BTC, 07-23 15:10) |

**Only Binance crosses the 10M floor.** Bybit's maximum is 8.40M, a
16% below trigger; that of OKX, 4.43 M. In the 30 days, the venue of the
charter v1.0 —Bybit— has **zero** shot-minutes and zero clusters.

Binance's 5 raw clusters are reduced to **4 effective** as the
same week and address. If the rate were maintained for 12 months, the extrapolation
would be ~60.8 gross and ~48.7 effective per year: G4-F (≥50 and ≥30) would pass, but with
an effective margin of 18.7, not loose. The sample is of a calm regime;
It is not a forecast.

**Consequence:** v2.0 cannot freeze «venue Bybit» without explaining that the
The only venue with events in the sample is Binance. Not a source detail:
it changes which book is purchased and which clearances are used.

## 3. The 25 M event and collector bias

The only 25M event is **Binance ETH, 2026-07-15 12:53 UTC**: 26.78M in
5 min, 17.65 M in 1 min, 80 prints, shorts liquidation, passive sell side.
It is the same event as the reversal study.

| Correction | Factor | adjusted notional |
|---|---:|---:|
| ETH, ratio diario del cross-check | 0,807 | **21,61 M** |
| Total for the day, cross-check | 0.855 | 22.90M |
| Event Window (10,983/10,420) | 0.949 | **25.41 M** |

The event **crosses the 25 M threshold**: 21.61 M for the most
aggressive, 25.41 M for the softest. The difference between the two extremes is 15% of the largest, and the event is only 7.1% above 25M raw.

The soil sensitivity confirms it:

| 5 min floor | Minutes-shot | Raw Clusters | Events on the ground |
|---|---:|---:|---:|
| 20 M | 1 | 1 | 1 |
| 25 M | 1 | 1 | 1 |
| 30 M | 0 | 0 | 0 |
| 40 M | 0 | 0 | 0 |

There is no event other than 26.78 M between 20 and 30 M. 25 M is not a threshold with a
distribution around: it is **a single event on the edge**. At 20 M it survives
even with the minimum correction (21.61 M); at 25 M depends on what bias ratio
be the correct one; At 30 M there is nothing.

Sensitivity to single prints does not add events: the event has 80 prints, so
that removing the filter from ≥5 prints leaves the same count (8 shot-minutes, 5
clusters, 1 to 25 M). In this sample, the trigger is not missing a
cascada de un solo print.

## 4. Simulation of the 10/20 gates

The current G6-E gate requires **≥10 25M events** and **≥20 fills** (2 per
media event). With 4 orders per event and a fill of 50%, 10 events
produce 20 expected fills. Distribution is not a point:

- **Events:** 1 event every 30 days → 12.17/year; Poisson(12,17).
  P(≥10 eventos) = **0,772**.
- **Fills:** with 10 events, 40 orders and 50% fill, Binomial(40; 0.5).
  P(≥20 fills) = **0.563**. The median is 20 and the 5th percentile is **15**.
  With 40% fill, P(≥20) = 0.130; with 30%, 0.006.
- **Joint:** P(≥10 events and ≥20 fills) = **0.686** with 50% fill;
  0.468 with 40%; 0.173 with 30%.

| 25M rate for 30 days | λ 12 months | P(≥10 events) | P(≥20 fills \| 10) | P(joint), fill 50 % | fill 40% | fill 30% |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0,0 | 0,000 | 0,563 | 0,000 | 0,000 | 0,000 |
| 0,5 | 6,08 | 0,090 | 0,563 | 0,064 | 0,025 | 0,003 |
| **1,0** | **12,17** | **0,772** | **0,563** | **0,686** | **0,468** | **0,173** |
| 2,0 | 24,33 | 0,9997 | 0,563 | 0,999 | 0,990 | 0,911 |

**Reading:** even if the premise is true —1 25M event every 30 days and
50% fill—the audit fails the sample gates **31.4%** of the time.
With 40% fill, 53.2% fails. And if the 25M event does not survive the
bias adjustment (0/30 days), the joint probability is **0**.

The gate of **20 fills is the median of the model, not a conservative floor**: a
correct model with 50% fill fails 43.7% of the time. The 5th percentile
is 15. If you want a floor of evaluability, 15 is more coherent than 20; yes
want to keep 20, the risk of false negative must be declared, not presented
like a neutral door.

## 5. Presupuesto y alcance

CryptoStruct charges **€1/instrument-day** and the credit includes L2, trades and
liquidations. The €250 pack gives 375 instrument days; the €500 one (2 × 250)
da 750.

| Buy | Instrument-days | Cost | Clusters 10 M/year | Events 25 M/year | Viable? |
|---|---:|---:|---:|---:|---|
| BTC 12 m | 365 | 250 € | ~24 | ~0 | **No**: falla G4-F y no tiene prior de 25 M |
| BTC + ETH 12m | 730 | €500 | ~61 gross / ~49 effective | ~12 | **Yes, fair** |
| BTC + ETH 6 m | 365 | 250 € | ~30 | ~6 | **No**: falla G6-E |

The only 25M event observed is **ETH**. A 12-month BTC-only audit
you would have to find your own 25M BTC events, where the 30M sample
days he didn't see any. It's a bet, not a plan.

**The uncomfortable conclusion:** the €250 cap and the v2.0 design (10 events, 20
fills, BTC+ETH) are not compatible with the observed rate. The minimum viable is
**€500** for 12 months of both symbols. The alternatives to stay at 250
€ are BTC-only (probably G4-F fails and does not have a 25M prior), 6 months
(probably G6-E fails), or lower the gates after viewing the data, which is
exactly what the charter prohibits.

## 6. Decisiones antes de congelar

### 6.1 Venue (bloqueante)

- **TO. Primary Binance (recommended).** It is the only venue with events in the
  sample; the only 25M event is Binance; cross-check already quantifies your
  bias. The audit can use the fit as sensitivity, not truth.
- **B. Primary Bybit.** It is the site of v1.0, but the 30-day sample has
  zero trip-minutes and zero clusters at 10 M. The 12-month count could
  find events in a stress regime, but the prior is zero and the gate of
  25 M es casi imposible. No recomendado.
- **C. Binance signal + Bybit execution.** It is another hypothesis (H13), with risk of
  lead-lag and basis. It is not mixed with H12 without its own study.

### 6.2 Presupuesto y alcance (bloqueante)

- **€500:** BTC+ETH 12 months, the minimum viable for the 10-event gate.
- **250 €:** BTC-only 12 months or BTC+ETH 6 months; both probably fail.
- **Tardis Academic 958 €:** si el hueco de CryptoStruct (Bybit/OKX, ago-sep 2026) toca
  the chosen venue. For Binance, verify coverage before paying.

### 6.3 The 25M event (confirmation)

Before using the 26.78 M as the G6-E anchor, a third source is needed to
2026-07-15. Tardis only gives free on the first day of each month; does not cover that day.
If it cannot be confirmed and the daily correction is correct (21.61 M), the
25 M count of the sample is **0**, not 1. That does not invalidate the hypothesis, but
It does prevent calibrating the gate with this sample.

### 6.4 The fill floor (charter decision)

Maintaining 20 fills is defensible if you declare that it is the median and that the risk
false negative rate is 43.7% with the 50% model. Lower it to 15 (percentile
5) or requiring ≥1 fill in 8/10 events is more consistent with a floor of
evaluability. I do not change it in the pre-flight: it is a decision that is signed before
to look at the 12 month window.

## 7. What it does not prove

- 30 days of a calm regime is not 12 months or a stress regime.
- Bias ratios come from **a single day** (2026-08-01) and may not apply
  al 2026-07-15.
- The 25 M event is **an observation**; there is no inference.
- Gate simulation is a design calculation, not edge evidence.
- No L2, no real fills, no fees and no P&L.
- No se toca el holdout ni `TRIALS.md`.

## 8. Reproducir

```bash
python scripts/h12_free_checks.py \
    --liquidations data/h12/audit/liquidations_full_20260807.csv \
    --outdir data/h12/free_checks
```

The JSON includes the detail per venue, the 20/25/30/40 M sensitivity, the
sensitivity to single prints and the complete gates table.
