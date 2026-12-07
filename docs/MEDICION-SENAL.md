# Funding signal diagnosis

**Short answer:** the signal **does predict** the following week's funding in
the three universes, and pass the four pre-registered doors. That means that
**I would not have stopped at either H5 or H10**: both had signals. The money was lost
in economics, not in prediction. That's why **it doesn't enter as a door**—no
discriminates—but as a mandatory diagnosis in each family.

**Date:** 2026-11-27. **Pre-registration:** `docs/PRE-REGISTRO-SENAL.md`, committed
before calculating any CI.

## 1. Resultado

Rank-IC transversal semanal, ventana 2023-01-01 / 2026-10-31.

| Universe | Weeks | IC 1 week | IC 2 wk | IC 4 weeks | IC>0 weeks |
|---|---:|---:|---:|---:|---:|
| U20 majors de H5 | 200 | **+0,1023** | +0,1000 | +0,0797 | 64,3 % |
| WIDTH (886 symbols) | 187 | **+0.1245** | +0.1039 | +0.0755 | 85.5% |
| FILTRADO (ADV ≥ 5 M) | 187 | **+0,1350** | +0,1159 | +0,0827 | 84,9 % |

| Puerta | Umbral | U20 | ANCHO | FILTRADO |
|---|---:|---|---|---|
| F1 IC1 mediano | ≥ 0,05 | +0,102 ✔ | +0,125 ✔ | +0,135 ✔ |
| F2 semanas positivas | ≥ 60 % | 64,3 % ✔ | 85,5 % ✔ | 84,9 % ✔ |
| F3 IC4 mediano | ≥ 0,03 | +0,080 ✔ | +0,076 ✔ | +0,083 ✔ |
| F4 years with IC1 > 0 | ≥ 3 out of 4 | 4/4 ✔ | 4/4 ✔ | 4/4 ✔ |

**The decay is slow:** at four weeks there is still 60-80% of the IC of
the first. That is consistent with what autocorrelation says: the level of
funding has 0.78 autocorrelation at one lag and dispersion 0.45-0.66.

| Universe | Medium dispersion | Autocorr. dispersion (1-4) | Autocorr. level (1-4) |
|---|---:|---|---|
| U20 | 1,7 pb | 0,45 / 0,19 / 0,05 / 0,04 | 0,78 / 0,64 / 0,51 / 0,44 |
| ANCHO | 13,4 pb | 0,66 / 0,55 / 0,52 / 0,45 | 0,76 / 0,60 / 0,45 / 0,35 |
| FILTRADO | 12,9 pb | 0,63 / 0,58 / 0,55 / 0,48 | 0,78 / 0,64 / 0,51 / 0,42 |

## 2. Stability by regime

**Per year (median IC1):**

| Universo | 2023 | 2024 | 2025 | 2026 |
|---|---:|---:|---:|---:|
| U20 | +0,066 | +0,030 | +0,135 | +0,171 |
| ANCHO | +0,154 | +0,126 | +0,140 | +0,092 |
| FILTRADO | +0,138 | +0,101 | +0,154 | +0,124 |

**By dispersion tertile:**

| Universo | Baja | Media | Alta |
|---|---:|---:|---:|
| U20 | **+0,018** | +0,099 | +0,197 |
| ANCHO | +0,145 | +0,111 | +0,123 |
| FILTRADO | +0,135 | +0,130 | +0,129 |

In majors the signal **only works when the dispersion is high** (+0.197
compared to +0.018 in the low tertile). In the wide panel the regime does not matter: there is
always enough names with extreme funding.

## 3. What would you have said about H5 and H10

**From H5: that the signal was worth it.** IC1 +0.102 over his 20 majors, four years
positive, mild decay. The filter would have let it through. Your file says
that the P&L was 89% price and 11% funding: the signal ordered the funding, but it
that was charged was something else—relative momentum—and that is why it failed in the top-5 and DSR.
**The diagnosis would have been correct and would not have avoided the expense.**

**From H10: the same, with more clarity.** IC1 +0.135 in its filtered universe, the most
tallest of the three. The signal predicted the funding that the portfolio needed to collect and
the rule 10 screening knocked it down by magnitude (80.51 bp versus 240). It is the
direct confirmation of what `ARCHIVO-H10.md` already said: **the signal did not fail,
the economy failed**.

## 4. Why a high IC is not evidence of edge

The IC measures organization, not collection. With autocorrelation of level 0.78, a good part of
that +0.13 is **persistence**: the same symbols are always in the same
extreme, and the portfolio cannot collect that difference every week—at
rebalance keeps the same names. That is why a CI of 0.135 coexists with a
expectation of 0.0066 R: the signal hits, but the hit premium is small, and
the cost and concentration eat it up.

This is the reading that was missing in the laboratory and is the most useful in the exercise:
**the question "does it predict?" The answer is yes; The question that decides is "how much
Does it pay per success?»**, and that can only be answered by economic screening.

## 5. Does it fit into the protocol?

**Not as a door.** The four doors are set so that a low IC brakes a
family, and it turned out that no funding family drops below 0.10. A door that
everything passes is not a door: it is a seal. Adding it would give false security ("it happened
door -1») without having filtered anything. The pre-registration condition was “if the
diagnosis is confirmed useful"; is confirmed useful **as a diagnosis**, not as
filtro.

**As a mandatory diagnosis, yes**, and this is how it remains in `docs/PLAN-2027.md`: each
family publishes its rank-IC1, IC4, positive weeks and stability by regimen
**before** any simulator. A null or negative IC is a stop signal
—indicates that the hypothesis does not order what it claims to order—, but a positive CI does not
autoriza nada.

**What I propose for v2, pre-registered separately and not measured here:** CI on
**innovation** (future funding minus current symbol level) or IC after
to remove the fixed effect per symbol. That separates persistence from prediction and
should discriminate between families where it does not discriminate. I haven't calculated it
because the pre-registration fixed the metrics and changing metrics after seeing the
result is exactly what the laboratory does not do.

## 6. Limits

- U20 is measured on the H5 panel (2020-2026) cut to 2023-2026; he
  2020-2024 development of H5 does not compare here.
- The H10 panel excludes the 20 majors by construction, so the two
  universes are not nested.
- Horizon 2 and 4 with overlapping windows: median and proportion of weeks
  positives are the criterion, not the t statistic.
- Without costs or prices: measures funding prediction, not profitability.

## 7. Contabilidad y artefactos

Does not add trials: `TRIALS.md` remains at **53**. It is a diagnosis, not a variant.

- Pre-registration: `docs/PRE-REGISTRO-SENAL.md`.
- Measurement: `scripts/signal_diagnostics.py` → `data/signal/diagnostics.json`.
