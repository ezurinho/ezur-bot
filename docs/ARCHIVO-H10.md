# File H10 — cross-sectional carry on the long stretch

**Verdict:** archived on 2026-11-27, the same day of the screening and **without
backtest**. The median funding dispersion was **80.51 bp per position and
episode** compared to the **240 bp** that rule 10 requires with geometry
employee; 120 bp is the bar with 4 positions per side, not the screening one. I don't know
ran the simulator, there is no P&L to discuss and the holdout did not open.

## What was built

Frozen panel of USD-M perpetuals outside the top 20 of H5, with the
deslistados dentro y filtro de liquidez punto en tiempo.

| Dato | Valor |
|---|---:|
| Symbols on the panel | 887 |
| De ellos con velas diarias | 886 |
| Ventana | 2023-01-01 / 2026-10-31 |
| Filas de funding | 512.801 |
| Filas de velas | 552.628 |
| ZIP descargados y verificados | 35.790 |
| Checksums que no cuadran | 0 |
| Months without file (not listed or already removed) | 46,918 |

- **Universe:** 904 perpetuals with settlement in USDT outside the 20 largest;
  899 after discarding five names outside of `[A-Z0-9]`; 887 with data in the
  ventana.
- **Listed within:** ICXUSDT until 2026-08 and SXPUSDT until 2025-12, between
  others. The survival bias that H5 declared as a limit is corrected
  here, and was not the cause of the failure.
- **Point-in-time liquidity:** 30-day median of `quote_volume`, with data
  up to t-1 and threshold of 5 M USD. The volume that the symbol had then is used.
- **Hash:** `data/h10/freeze.json` with SHA-256 from the funding
  (`1b18cb96…`) and candlesticks (`ae0db754…`), coverage by symbol and statistics
  download. The panel was closed before looking at any scatters.
- **Fuente:** Binance Vision, `futures/um/monthly/fundingRate` y
  `futures/um/monthly/klines/1d`, cada ZIP contra su `.CHECKSUM` mensual.

## El cribado (regla 10)

Non-overlapping 7-day windows starting every Monday, with the same eligibility as
the portfolio, the 8 highest funding names minus the 8 lowest (see limit
of the cap below), only funding and without prices.

| Metric | Value | Bar |
|---|---:|---:|
| Ventanas medidas | 187 | — |
| **Mediana** | **80,51 pb** | ≥ 240 pb (k = 8) |
| Media | 149,30 pb | — |
| p25 | 21,01 pb | — |
| p75 | 187,61 pb | — |
| Margen mediano | −159,49 pb | — |
| Ventanas ≥ su barra | 20,3 % | — |
| Elegibles (mediana) | 183 | ≥ 20 |

| Year | Windows | Medium | ≥ bar | Medium margin |
|---|---:|---:|---:|---:|
| 2023 | 39 | 32,11 pb | 7,7 % | −207,89 pb |
| 2024 | 53 | 29,43 pb | 1,9 % | −210,57 pb |
| 2025 | 52 | 114,82 pb | 19,2 % | −125,18 pb |
| 2026 | 43 | 309,42 pb | 55,8 % | +69,42 pb |

## Screening limit: maximum of 8 positions per side

The screening found the portfolio at **8 positions per side**. With 183 eligible from
median, the pre-registration formula (`k = max(2, round(n/5))`) gives **37**, and the
rules table declares **4** positions per side of 3,125 USD. The three figures are not
coincide: the pre-registration is inconsistent and the screening resolved in favor of the
tope de 8.

That measures **the extreme tail**—8 out of 183, the top and bottom 4.3%—and not the
quintile. The consequence is numerical:

| Geometry | Positions by side | Notional per position | Captured median | Rule 10 Bar |
|---|---:|---:|---:|---:|
| Pre-registration rules | 4 | $3,125 | 82.75 bp | 120 bp |
| **Cribado ejecutado (tope)** | **8** | **1.562,50 USD** | **80,51 pb** | **240 pb** |
| Quintile of the formula | 37 | $337.84 | 28.86 bp | 1,110 bp |

Dos efectos, y **los dos favorecen a H10**:

1. **The extreme tail pays more than the quintile.** Going from 8 to 37 names lowers the
   median from 80.51 to 28.86 bp: the cap inflates the measured dispersion by about 2.8
   times. That is, the screening was not more demanding than the quintile, it was more
   generoso.
2. **The bar in bp depends on the position size.** The $37.50 per position
   They are 120 bp over 3,125, 240 over 1,562.50 and 1,110 over 337.84. screening
   compared the widest dispersion against the lowest bar.

Corrected in any direction the gap widens: with the pure quintile the
median is 28.86 bp compared to 1,110, and with 8 positions 80.51 compared to 240. **The
failure does not depend on the stop**; the cap only made it harder to see. If he
had been applied with its own bar (240 bp), H10 would have failed by the
triple.

**Pre-registration defect, for the next family.** `k` cannot depend on
`n` and living with a fixed notional per position: if `k` grows, the notional falls
and the bar in pb rises. Either `k` and the notional are set, or the threshold is declared in
dollars per position and is recalculated by geometry. Here it was on the generous side,
which is the wrong side to fail.

## Lectura

- **The median fails and the mean passes.** This is exactly the case for which
  chose the median: a few weeks in 2026 (median 309 bp) support a
  average of 149 while half of the windows do not reach 81. With the average,
  H10 would have seemed viable and would have been measured with a 60 bp deficit.
- **The premium is a phenomenon of 2025-2026, not a constant.** 32 bp in 2023, 29
  in 2024, 115 in 2025 and 309 in 2026. The declared criterion is the window
  complete; staying with 2025-2026 now would be choosing the sample after seeing
  the result, which is just what the rule prohibits.
- **The deficit is two-thirds.** With 80.5 bp the portfolio does not cover 0.1 R + 2 ×
  cost per position: with 8 per side it needed 240 bp and it was a third of
  that figure, a median margin of −159 bp. Even 2026, the only year with
  high dispersion, it only exceeds the bar in 55.8% of its windows and its margin
  medium (+69 bp) is the only positive in the sample. Neither the funding nor the filter
  de liquidez estaban mal: la magnitud no llega.
- **There is no P&L to interpret.** Screening uses only funding and eligibility
  on the frozen panel; there is no relative price, cost or return. The result
  It does not depend on an execution model.
- **The panel is the best the laboratory has ever had.** 887 symbols with
  delisted, 1400 days, verified checksums and point-in-time liquidity. That
  Even so, it does not make the ruling more informative than that of H5, not less.

**Scope after the nullity of H5 (2026-11-27).** This screening measures only the leg of
funding. The H5 engine swap showed its realized edge was price and
that his carry leg loses alone, so this ruling discards the carry in the
long stretch, **not** the H5 price bet transferred to 60 names, which is not
measured. This is no reason to reopen: the window is worn out and there is no pre-registration.

## Regime dependence (extended panel 2020-2026)

Note added on 2026-11-27, after archiving, when expanding the panel with the
same downloader and same rules (`docs/PRE-REGISTRO-VENTANA-H10.md` and
`data/h10ext/screen_2020_2026.json`). **No cambia el veredicto**: H10 sigue
archivada.

On 2020-01/2026-10 the median of the screening is **44.66 bp** in 311 windows,
below the 80.51 bp with which it was filed. Year by year:

| Year | Medium | Windows | Over the bar |
|---|---:|---:|---:|
| 2020 (desde abril) | 29,28 pb | 7 | 0,0 % |
| 2021 | 40,81 pb | 52 | 1,9 % |
| 2022 | 29,21 pb | 52 | 1,9 % |
| 2023 | 20,11 pb | 52 | 5,8 % |
| 2024 | 29,43 pb | 53 | 1,9 % |
| 2025 | 114,82 pb | 52 | 19,2 % |
| 2026 (hasta octubre) | **309,42 pb** | 43 | **55,8 %** |

**Only 2026 crosses the 240 bp of its geometry.** During the five years
previous window premium remains between 20 and 41 bp, between six and twelve
times below the bar; 2025 touches it with 115 bp.

Reading is uncomfortable and it is best to leave it written: the file is held by the
full window, not because the premium was stable and somewhat lower than the bar.
2023-2026, the section with which it was measured, was **more generous than the historical one**
(80.51 compared to 44.66 bp), and the only period that pays is the last year and a half
about seven sample. That is regime dependence: a carry that appears
when the market pays for being short alts, not a persistent advantage that
can be deployed with confidence that it will still be there.

**The verdict is not touched**, and not for convenience:

- The door was frozen over the entire window and rule 1 prohibits reopening one
  family filed with the same data. That 2026 isolated pass is not a pass:
  choosing the subperiod that crosses the bar is exactly the bias that the
  pre-registration exists to prevent.
- No threshold is adjusted or geometry changed. The 240 bp is still
  the bar with which it was filed.
- `TRIALS` is still at **53**: it is a different reading from an already archived measurement,
  not a new variant.

What does change is what has to be said in the closing report: the family does not
narrowly failed in a representative market, it failed in a market that already
favored

## What was not done

- No simulator was run: no operations, PF, hope or drawdown
  de H10.
- **Las cinco variantes no se midieron.** `TRIALS.md` sigue en **50**, no en 55:
  the pre-registration said 55 assuming it would be measured, and the rule of record is
  that only the variants that were measured count. Screening does not produce
  strategy statistic, so the denominator of the DSR does not change.
- The holdout was not opened 2026-12-01/2027-05-31.
- The decile was not tested, nor another permanence, nor a lower threshold. He
  Pre-registration prohibited it before seeing the result and it is fulfilled.

## Consequence for the plan

H10 is archived without backtest by rule 10. **H11 is not reserved**: it is not
family in the allowed space —on-chain is filter, macro is beta, options are not
are executable, waterfalls live in minutes and any new grid of
price/funding in the majors is prohibited by the post-mortem. The hard door
of 2027-02-26 is resolved with the closing report, not with another measure.

## Artefactos

- Pre-registration: `docs/PRE-REGISTRO-H10.md`.
- Design review: `docs/REVISION-DISENO-H10.md` (§7.1, rule 10).
- Descarga: `scripts/fetch_h10_data.py`.
- Screening: `scripts/screen_h10_dispersion.py`. The bar is derived from the
  geometry (`30 × k` pb), is not a constant, and the JSON publishes the geometry,
  the applied bar and the margin per window.
- Datos: `data/h10/funding_daily.csv`, `perp_daily.csv`, `freeze.json` y
  `screen.json`. CSVs are not tracked; `freeze.json` yes, because of the hashes.
- Sensibilidad del tope: `data/h10/screen_k4.json` y `screen_k37.json`
  (`--max-per-side`).
