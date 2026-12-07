# Holdout test pre-registration

**Fecha:** 2026-11-27
**State:** frozen. Not a single holdout row has been read or measured
nothing to write this document.
**Window:** 2026-12-01 / 2027-05-31 (sealed until the condition of
apertura).

## What opens on 2027-06-01, and what not

That date does **not** release the holdout: it just stops being future. The lock remains
cast and this document sets when and how it is opened.

The holdout **is not anyone's primary window**. H11 has its own
(2027-06-01 / 2028-05-31, `docs/PRE-REGISTRO-H11.md`) precisely to not
touch it. Reading the holdout first would be measuring the oldest sample before the
decision and make it the one that rules; It would also require amending a
frozen pre-registration, which is what the lab does not do.

Its role is that of a **second independent confirmation sample**, and only
It is read when there is already a candidate who has passed its own doors.

## Familia elegible

**H11, and only H11.** It is the only pre-registered and unmeasured family. ten o'clock
archived are not eligible: they have already spent their window, their verdict is closed and
reopening them in the holdout would be the catch that the 54-trial DSR exists to
castigar.

Opening condition, both at the same time:

1. H11 was measured in its primary window with the pre-record frozen.
2. He passed **all** the hard doors of that window, without exception and without
   recalculate none after seeing the result.

If H11 fails either, **the holdout does not open** and is removed unused in this
cycle. A holdout that is opened because the candidate failed is not a holdout, it is a
segunda oportunidad.

## Frozen settings

That of `docs/PRE-REGISTRO-H11.md`, without a single change: universe of the H10 panel
without the 20 majors, 7 d funding signal with z-score of 90, k = 4 per side,
nocional fijo de 3.125 USD, 25.000 de bruto, rebalanceo semanal persistente,
cost 10 bp per position per side, R = 250 USD. No parameters are re-selected
looking at the holdout: if something is changed, it is another family and another trial, and this
documento deja de aplicar.

## Data and lock

| Elemento | Regla |
|---|---|
| Window | 2026-12-01 / 2027-05-31, 26 weeks |
| Source | Binance Vision, the same monthly files as the H10 panel |
| Construction | identical to `docs/PRE-REGISTRO-H10.md` §Universe, point in time |
| Freezing | SHA-256 of each series in `data/holdout/freeze.json` **before** simulating |
| Candado | `scripts/holdout_guard.py` |

The lock is already implemented and is not touched for this read: `guard()` aborts
any frame with rows within the section, and only opens it with
`EZUR_HOLDOUT_UNSEAL=1` **y** un `data/holdout/PREREGISTRO.sha256` que contenga el
SHA-256 de este documento.

That file is written at the time of reading, not before, and in the same
commit than the result. The document is not edited afterwards: any changes
cambia su hash e invalida la apertura.

**A single read.** The result is hashed and not re-executed.
If the process fails halfway, the ruling is published and a decision is made with whatever is available; No
se reintenta hasta que salga bonito.

## Statistically exact

It is calculated on the holdout, with the configuration frozen, **once**:

| Statistician | Definition |
|---|---|
| Operations | `2 × episodios` closed inside the window |
| PF | episode gross profit/gross loss |
| Esperanza | P&L neto / operaciones, en R (250 USD) |
| Cost | total cost / operations, in R |
| Top-5 | P&L neto menos los cinco mejores episodios |
| Breakdown | price, funding and costs separately, and residual beta against BTC |
| Neto | curva diaria compuesta y suma de patas, las dos, etiquetadas |

**Not calculated**: DSR (it was already calculated in primary school with a denominator of 54
trials), PBO (a single configuration has no selection to overfit),
confidence intervals (the threshold is specific and is set here; add them
later it would be another test), nor breakdown by symbol, week or subperiod. There is no
subgroups because any subgroup that is looked at becomes a hypothesis
new without pre-registration.

## Decision rule

**PASS** if and only if all five are met:

| Criterio | Umbral |
|---|---:|
| Operaciones | ≥ 100 |
| PF | > 1,10 |
| Hope | > 0.05 R per operation |
| Weighted cost | < 0.25 R per operation |
| P&L sin top-5 | > 0 |

**And the carry diagnosis**: if the price leg loses more than the
funding wins and the net is only positive because of the funding, the confirmation fails
although the five figures pass. It is the criterion with which H5 was filed and is not
relax here.

**Si pasa**: la familia queda confirmada en dos muestras independientes y pasa a
paper trading with the size set by the measured capacity ceiling. Does not happen to
live: the laboratory is paper-only, and that decision is not made by this document.

**If any of the six fail**: H11 is permanently archived. There is no
third sample, it is not re-measured with another cost, k is not changed to "see if" and not
holdout is used to choose between variants. Any variant that the result
suggest is born as **new trial**, with its pre-registration and with data after the
2028-05-31; this holdout will already be spent.

## Contabilidad de ensayos

This reading **does not add up to an essay**: it does not add a configuration, it is the
pre-declared confirmation of 54. The denominator of the DSR remains 54 in the
primary window, and holdout is judged with fixed thresholds, not with a statistic
It depends on how many tests were done.

What does add up: any different configuration that is derived from the result, which
enters as essay 55 or higher, and any future family who would like to use this
holdout, which will no longer be possible.

## What is not done

- 2027-06-01 is not open to look at "how he behaved": there is no candidate
  still and the look would not be innocuous.
- No se lee si H11 falla su ventana primaria.
- Partial holdout figures are not published before the single reading.
- It is not re-executed with another cost, another k or another permanence.
- It is not used to choose between variants or to adjust the size.
- The panel is not deleted or modified: the padlock prevents accidental use, no
  esconde el dato.

## Firma

When reading, `scripts/holdout_guard.py` will require:

```
EZUR_HOLDOUT_UNSEAL=1
data/holdout/PREREGISTRO.sha256 == sha256(docs/PRE-REGISTRO-HOLDOUT.md)
```

This hash is written in the commit of the read, along with the `freeze.json` of the section
and to the result. Before that, this document lives in `master` with no effect: it is a
promise with a date and a rule, not a key.
