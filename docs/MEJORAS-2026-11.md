# The nine laboratory improvements

Implemented on 2026-11-27, after the closing report. **They do not change any
verdict or unarchive anything**: they change what the laboratory can prove and
which he won't let go next time.

| # | Improve | Where | State |
|---|---|---|---|
| 1 | Power gate at pre-registration | `scripts/power_gate.py`, rule 11 of the plan | made |
| 2 | Canarios de look-ahead | `scripts/validation_suite.py` | hecha y en verde |
| 3 | Denominador honesto del DSR | `scripts/lab_ledger.py`, `docs/QUERIES.md` | hecho |
| 4 | Baseline null by permutation | `scripts/validation_suite.py` | done |
| 5 | Pre-registered regimen monitor | `scripts/regime_monitor.py`, `docs/PRE-REGISTRO-MONITOR-REGIMEN.md` | done |
| 6 | Concentration and carry capacity | `scripts/carry_concentration.py` | done |
| 7 | Reproducible file verification | `scripts/verify_archive.py` | made |
| 8 | Candado del holdout | `scripts/holdout_guard.py` | hecho |
| 9 | Running simulator with 1 m | `scripts/fill_simulator.py` | done, with data limit |

---

## 1. Puerta de potencia

`python scripts/power_gate.py --table` gives the table of necessary episodes. With
σ = 81.3 bp (the weekly dispersion of screening, estimated by the range
interquartile) detecting 40 bp requires **29 episodes**; with σ = 200 bp, 158; with
σ = 400 pb, 621.

What would have been blocked: H2 with 4 episodes and H8 with 17. Now the pre-registration is
reject before measuring, not after.

## 2. Canarios de look-ahead

Three tests on the screening engine:

- **Signal**: a single row on the evaluation day is poisoned and the
  sign of that day. Result: **difference 0.0** on 20 Monday; the one of the day
  next changes (3.48), which shows that the poison acts. The `shift(1)`
  hace su trabajo.
- **Noise**: with a pure noise payment the median captured is **+0.70 bp**.
- **Nulo**: ver punto 4.

The first attempt at the canary failed and it was the test that was poorly written
—poisoned all Mondays at once, so the sign of one Monday changed to
the previous Mondays from his window. It is written because the episode is the
lesson: a canary that fails must be dismantled before believing it.

**Also on the H5 engine** (`scripts/engine_validation.py`): the engine signal
rebalancing day does not change when poisoned (0.0), the next day does (2.33)
and the episodes closed before the poison are identical to the penny. The nullity of
50 permutations leaves the result of H5 at **p = 0.0784** (94th percentile) and, with
constant prices, the funding leg gives **−0.0032 R**: the carry does not cover
the costs and all the net is price. See `docs/ARCHIVO-H5.md`.

## 3. Denominador del DSR

`docs/TRIALS.md` → `data/lab_ledger.jsonl` con **cadena de hash**: 11 familias,
**53 variants**. `--verify` recalculates the chain. `docs/QUERIES.md` declares the
exploratory consultations (8 to date) so that the conservative DSR scenario
sea 53 + 8 y no 53 a secas.

## 4. Baseline nulo

50 permutations shuffling the payout within each symbol, preserving the
marginal and destroying the signal-payment pairing. About the frozen panel:

- null: mean ≈ 0, p95 **9.62 bp**, maximum 9.75;
- observado: **80,51 pb**, **percentil 100**, p = 0,0196.

Screening dispersion is not what produces a no-signal portfolio. It is the
first time the file has a nonparametric test that the statistic
mide algo real.

## 5. Regime monitor

Rule set before calculation: 13-week moving median ≥ 240 bp. State
at cut-off 2026-11-30: **INACTIVE**, median 160.82 bp, last week 119.69 bp.
It was active **31 weeks** since Jan 19, 2026 and was turned off before the outage.

It is the most uncomfortable fact of the day: the regime that justified reopening the carry now
It was going out when the report was written.

## 6. Concentration and ability

95 semanas de 2025-2026: top-1 **24,8 %**, top-3 **47,3 %**, top-5 **61,6 %**,
HHI 0.1175, **9 names** for 80%, no week with one name above
of 50%. Capacity: **2.26 M USD** gross at 1% of median volume.

Conclusion: the carry is distributed; what concentrates the P&L of H5 is the leg of
price, not funding. That reframes the file (see `DEEP-RESEARCH-2026-11.md`
§4).

## 7. File verification

`python scripts/verify_archive.py` checks hashes of the two panels, the
80.51 bp of the screening, the six verdicts of the convention of hope, the
2026 scatter figures and the ledger chain. Failure with code other than
cero si algo deriva.

## 8. Candado del holdout

`holdout_guard.guard(frame)` aborts if a date appears between 2026-12-01 and
2027-05-31, salvo que exista un pre-registro hasheado y `EZUR_HOLDOUT_UNSEAL=1`.
Does not erase data: prevents accidental use and leaves a trace. Tested with `--test`.

## 9. Execution simulator

Over 1 minute candles (BTC, 10h sample): $3,125 executed in 1 minute
at 10% of volume, slippage **−1.13 bp** (favorable by chance of the minute).
It is a **lower bound**: with candles no adverse selection or impact is modeled
permanent, and there is only 1m of BTC. It serves to verify that the declared cost of
the liquid bucket is achievable, not to replace cost measurement.

---

## Lo que estas mejoras no hacen

They do not generate return. None of the nine create an edge, and the lab remains without
nothing deployable. What they do is make the "no" defensible, that the next
"yes" is not an artifact and that the money is not put where the evidence says it is
se pierde.

## Reproducir todo

```
python scripts/power_gate.py --table
python scripts/validation_suite.py --panel-dir data/h10 --permutations 50
python scripts/lab_ledger.py && python scripts/lab_ledger.py --verify
python scripts/regime_monitor.py
python scripts/carry_concentration.py --start 2025-01-01
python scripts/verify_archive.py
python scripts/holdout_guard.py --test
python scripts/fill_simulator.py --size-usd 3125
```
