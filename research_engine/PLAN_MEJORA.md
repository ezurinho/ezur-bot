# Research and improvement plan

Objective of the cycle: increase the quality of the evidence, not the number of the verdict. A change that
improve the PF and worsen the reproducibility is a setback.

Starting state: 24 runs (21 rebuildable + 3 with documented defective registration),
3 familias, 12 puertas, gate `runner/verify_all.py` en 5/5. Veredicto: 0 APPROVED.

Working rule: each phase ends with the gate in green and with its finding written in
`INFORME_AUDITORIA.md`. No phase is declared done without command output to support it.

---

## Phase 1 — Multi-active universe · DONE

**Why.** The rejection of the trend line is not due to PF: the 1d has net PF 1.50 with 311
trades. It is by power: t 1.66 compared to the 3.0 threshold, and MinBTL asks for 14.6 years when there are 6.8.
With a single asset, the only way to raise the t-stat is to wait a decade. With five assets
correlated but not identical, the same number of years produces more observations
independientes.

**Resultado.** 5 activos descargados y validados (`research/load_multi.py`): BTC, ETH, BNB, XRP,
SUN. 0 gaps and 0 duplicates in the five; XRP and SOL month-end gaps filled since
the daily file (7 days each). Common window of 4 assets: 2020-02-10 → 2026-10-31, 6.72
years. Manifest with hash per file in `research/cache/multi_manifest.json`.

---

## Phase 2 — Multi-active engine · DONE

`runner/run_universe.py`: runs the same spec per asset with the same engine, aggregates by date
exit and divides the risk between the assets that operate. Report metrics by asset, aggregate,
stress 2×, and three different correlations with the t-stat adjusted for the most conservative one.

---

## Phase 3 — Is the trend edge transversal?  · DONE, potential negative result

**Hypothesis.** If momentum is a market phenomenon and not BTC, the Donchian must have PF > 1
in most assets.

**Resultado.** Se confirma el edge transversal (BTC 1,50 · ETH 1,78 · BNB 1,64 · XRP 1,00) y se
refutes the usefulness of the extension: with a market correlation of 0.644 between the four, the t
aggregate of 2.85 remains at 1.67 when discounting the dependency, practically 1.66 of BTC alone.
Detalle en E21 del informe.

**Consequence.** The way to gain power with more assets is closed with evidence. I don't know
Repeat with more symbols: the correlation does not decrease by adding BTC cousins.

---

## Phase 4 — Cost model with microstructure · DONE, with one error corrected

`research/spread_study.py`: effective spread from `aggTrades` with the Roll estimator, in four
days chosen by regime.

**Result.** The assumption of 0.07 bp of medium spread is correct in calm (measured 0.09-0.16) and is
remains 10 to 19 times short on settlement days (up to 1.30 bp on 2025-10-10). The impact
The verdict is limited to ~0.25 R over 146 R and does not move any doors, but the
Costs do not have a crisis term and 2× stress does not represent it.

**My own error.** The first implementation measured flow imbalance and returned 808 bp. HE
corrected Roll's estimator and added a plausibility bound so that a broken estimator
falle en voz alta.

---

## Phase 5 — Missing Metrics DONE

`time_in_market`, `trades_per_year` and `r_per_year` on the device and on the run sheet.
Justification: the PF does not distinguish a strategy that operates 3 days a year from one that operates always,
and that difference decides whether the capital is idle.

The first version of `time_in_market` added the bars retained by each component of the ensemble
and returned 1.0 for construction; corrected to the union of occupied bars (0.798 real). They remained
fuera Sortino, Calmar y turnover.

---

## Phase 6 — Interface and documentation · PARTIAL

`universeCard()` in Runner view: table by asset with PF, Sharpe, t and MDD, plus all three
correlations and adjusted t. `/api/results` serves `universe` from `runner/out-universe/`.
The run tab cross-references the log with the artifact to display the new metrics without the
registration loses priority.

**Two own defects found here.** (a) The verifier's defective rows have no
`diffs` and `verifyCard` did `r.diffs.join(...)`: the entire Runner view crashed after 23 runs.
Fixed with `(r.diffs || [])` and `omite` status for `ok === null`. (b) `.cc-row` used tags
96 px with `nowrap` and the long ones were painted over the value; `.cc-box.wide` variant added.

**Not done:** comparison of v1.0.0→v1.4.0 variants and curve against buy & hold in the UI.

---

## Estado del plan

| Fase | Estado | Resultado |
|---|---|---|
| 1 · Multi-active universe | made | 5 assets, 0 gaps, window 6.72 a |
| 2 · Multi-active engine | made | `run_universe.py`, shared risk |
| 3 · Transverse edge? | made | yes (3 of 4), but **does not buy power**: t 2.85 → 1.67 |
| 4 · Costes / microestructura | hecha | spread correcto en calma, ×19 en crisis; impacto 0,25 R |
| 5 · Missing metrics | made | exposure 79.8% · 45.9 trades/year · 3.01 R/year |
| 6 · UI | partial | universe card; comparison of variants missing |

**Gate:** 5 de 5 · 77 tests · 12 scripts · 23/23 corridas reproducen · 8 artefactos · 96 puertas.

**Verdict unchanged:** 0 APPROVED / 7 INCONCLUSIVE / 13 REJECTED. The four new phases
They measured something real and none of them turned a rejected strategy into an approved one. That is the result,
not a failure of the process.

---

## Lo que este plan no hace

- No sube umbrales ni relaja puertas para que algo apruebe.
- Does not choose the validation method that gives the favorable number.
- No declara rentabilidad futura.
