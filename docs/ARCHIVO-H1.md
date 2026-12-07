# Archivo H1 — tendencia BTC spot 1 h

**Verdict:** archived 2026-11-27. OOS validation loses in all five
pre-registered variants; The holdout is not opened or the rule is readjusted.

## What was tested

Breakout of the high of `N` 1h candles with SMA(200) filter, long-only, stop
initial `k` ATR(14), trailing `k_trail` ATR on the high from the
entry, target 100 R (off) and run to the next aperture.
Five variants frozen before measuring: N=10/15/20 with k=3, N=15 with k=4 and
N=15 con trailing 2,5. Candidata a priori: N=15, k=3.

The framework was fixed from 4h to 1h **before deploying** because 4h falls short of
100 OOS trades in a single pair: with N=55 and SMA200 filter there are 31 signals
spaced 24 hours apart in 2025; with N=10, 55. At 1 hour there are 121-150, enough for the
plan minimum.

## Implementation

- `server/strategy/spec_driven.py`: `DonchianTrendStrategy`, long-only, filtro
  SMA200 y stop inicial ATR.
- `server/engine.py`: trailing at the close of the candle (`_update_trailing_stop`) and a
  single evaluation per signal candle. Before, with 5 m execution, the same sail
  of 1 h was evaluated twelve times and the entry was repeated.
- `tests/test_donchian_trend.py`: long-only signal, absence of signal without
  break, trailing that goes up and not down, and absence of trailing without parameter.
- Specs in `data/specs_h1/`, pre-registration in `docs/PRE-REGISTRO-H1.md`.

## OOS Validation (2025-01-01 / 2026-11-01, OKX profile)

Capital 25,000 USD, risk 0.25% per operation, commission and profile spread,
without shorts or pyramid. 22 months, one position at a time.

| Variante | Ops | PF | Esperanza | Acierto | DD USD | PnL USD |
|---|---:|---:|---:|---:|---:|---:|
| 1h_10_3_t3 | 215 | 0,5984 | -0,1428 R | 30,7 % | 949,64 | -830,52 |
| 1h_15_3_t25 | 247 | 0,7536 | -0,0382 R | 34,8 % | 847,07 | -548,63 |
| 1h_15_4_t4 | 182 | 0,9097 | +0,0313 R | 35,7 % | 699,45 | -290,06 |
| **1h_15_3_t3** | **227** | **0,7529** | **-0,0436 R** | **34,8 %** | **871,29** | **-545,21** |
| 1h_20_3_t3 | 209 | 0,7384 | -0,0664 R | 34,0 % | 839,34 | -599,89 |

Candidata: 227 operaciones, PF 0,7529, esperanza -0,0436 R, PnL -545,21 USD
(-2.2%), DD $871.29 (3.5%), no 5-trade caps: -$1,022.89.
Cost: 388.76 USD fees, 0.0274 R per operation.

## Puertas

| Puerta | Umbral | Resultado | Estado |
|---|---:|---:|---|
| Operaciones OOS | ≥ 100 | 227 | pasa |
| PF OOS | > 1,10 | 0,7529 | **falla** |
| Esperanza OOS | > 0,05 R | -0,0436 R | **falla** |
| Coste ponderado | < 0,25 R | 0,0274 R | pasa |
| P&L sin top-5 | > 0 | -1.022,89 | **falla** |
| PBO | ≤ 0,20 | no ejecutado | puerta anterior fallida |
| DSR | ≥ 0,95 | no ejecutado | puerta anterior fallida |
| Stress 2× | PF > 1.00 | not executed | previous door failed |
| CPCV positivos | > 50 % | no ejecutado | puerta anterior fallida |
| Entradas aleatorias | p < 0,05 | no ejecutado | puerta anterior fallida |

The protocol archives upon failure of a hard gate; PBO/DSR/CPCV were not calculated
because the PF OOS is already below 1 and the hope is negative. I don't know
the holdout ran.

**Measurement correction (2026-11-27):** `r_multiple` was calculated against
stop already trailed, not against the initial stop; trailing shrank the denominator
and amplified the R. It was corrected in `server/execution.py` and added
`tests/test_r_multiple.py`. The table uses the corrected R. The PF, the PnL and the
cost does not change; the candidate's hope went from -0.6034 R (inflated) to
-0.0436 A. The conclusion is the same: the PF is below 1 and the tail of
winners is too short. The fix does not affect the SMA 15m file,
porque aquella familia no usaba trailing.

## Lectura

- **Cost is not the cause.** R0.0274 per operation is well below the
  threshold of 0.25 R. The gross also loses (-156.45 USD): the signal and the exit
  They do not generate premium, it is not that friction eats it up.
- **Trailing cuts the tail.** The distribution of R has a median -0.086 and
  maximum 2.51; without 5-10 R trades, the system does not pay losses. A
  trailing 3 ATR on 1h candles returns profit in each range.
- **The SMA200 filter does not save the sample.** At 1 h there are enough operations,
  but most trend-aligned breakouts fail; the success
  34.8% with average earnings ~1 R is not worth it.
- **The trend-following BTC-only family is closed.** First the SMA 15 m
  (604 ops, PF 0.9763) and now the Donchian 1 h (227 ops, PF 0.7529). Two
  implementations, two frameworks, and two decades of data show no net advantage.

## Disclosure

Validation was observed during the implementation diagnosis (batch
fractional and candle evaluation), before the formal bullfight. It was not a
single shot: it was repeated with the corrected engine and the negative result was
remained in the five variants. The bias of having looked before would have been
optimistic, not pessimistic; Even so, H1 does not pass.

## Artefactos

- Pre-registration: `docs/PRE-REGISTRO-H1.md` (commits `d709e59` and earlier).
- Specs: `data/specs_h1/`.
- Implementation: `server/strategy/spec_driven.py`, `server/engine.py`,
  `server/strategy/registry.py`, `tests/test_donchian_trend.py`.
- Validation count: `data/h1_validation_counts.txt`.
