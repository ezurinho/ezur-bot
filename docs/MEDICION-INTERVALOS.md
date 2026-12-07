# The funding interval: how much explains the dispersion and how much is an artifact

Measurement on the extended panel 2020-2026 (`data/h10ext/`), with the field
`funding_interval_hours` that the frozen H10 panel ruled out. Respond to a
Specific question: of the 2026 funding dispersion, how much comes from what
many symbols have passed at 4 hour intervals and how much real bonus?

## What was done

`scripts/extend_panel_2020.py` reuses the H10 downloader to download only the
funding from 2020-01 to 2022-12 and reconstruct the entire panel by reading the months
2023-2026 from existing cache. Write to `data/h10ext/`, **without touching the panel
congelado de H10 ni sus hashes**.

| | |
|---|---:|
| Symbols | 899 |
| Filas diarias | 601.450 |
| Eventos de funding | 2.702.024 |
| Checksums fallidos | 0 |
| Errores de descarga | 0 |
| `funding_sha256` | `dac6ad41…c0afbb4` |

Events per year: 28,849 (2020), 102,454 (2021), 134,503 (2022), 205,558 (2023),
418,029 (2024), 860,486 (2025), 956,145 (2026). The explosion is real: more
symbols and more events per symbol.

## Las tres medidas

- **`rate` (cash)**: sum of the day's rates. It is the real cost in fraction of the
  notional—each event charges its own, no matter how many there are—and is the measure
  which uses the H10 panel.
- **`rate8h`**: sum of `tasa × 8 / intervalo`. It is the H5 convention. With
  4 hour interval multiplies each event by 2 **and in addition** there are twice as many
  events, so double the funding; With 1 hour it increases sixfold.
- **`interval_h`**: median of the day's intervals.

## Dispersion per year (bp of notional per day)

Cross-sectional standard deviation of the weekly mean by symbol, weeks with at
least 3 days of data.

| Year | Symbols | % with interval < 8 h | Average Cash | Disp. cash | Disp. 8h-eq | Disp. only 8 hours | Disp. short group |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2020 | 62 | 0,0 % | +3,75 | 16,41 | 16,41 | — | — |
| 2021 | 116 | 0,0 % | +9,52 | 18,94 | 23,34 | — | — |
| 2022 | 142 | 0,0 % | −1,41 | 12,42 | 28,79 | — | — |
| 2023 | 233 | 5,2 % | +1,03 | 17,76 | 29,31 | 13,31 | 53,35 |
| 2024 | 362 | 37,8 % | +3,29 | 12,29 | 22,26 | 8,02 | 17,13 |
| 2025 | 591 | 67,5 % | −2,87 | 32,60 | 202,99 | 9,06 | 39,10 |
| 2026 | 806 | 70,0 % | −2,26 | 30,25 | 189,49 | 9,49 | 35,57 |

## La respuesta

**1. As a level, the interval explains nothing.** The variance between the two groups
(average of the short group vs. average of the 8-h group) is **0.3%** of the total
in 2026: −3.28 bp/day in the short group versus +0.10 bp/day in the 8-h group, two
means that do not separate anything when the transversal deviation is 30 bp. He
intervalo no crea prima.

**2. As a location, it explains almost everything.** **96.8% of the variance
cross section of 2026 lives in the short interval group**, which is 70% of
symbols: 35.57 bp/day deviation versus 9.49 bp/day within the group of
8 h, un factor 3,75. En 2025 era el 97,1 %.

**3. The increase in dispersion is all from that group.** Between 2023-2025 and 2026 the
dispersion within the 8 h group did not move (10.54 → 9.49 bp/day), while the
total went from 25.31 to 30.25. What changed was how many symbols are in 4h and
how much they move there.

**4. But it is not an artifact of arithmetic.** The cash is what the position
pays: if a symbol in 4h had the same rate for 8h equivalent as one in
8 h, your daily cash would be identical. What the data shows is the opposite of
an artifact: when the exchange shortens the interval, it does so **because** that
symbol is in tension, and there the premium really moves. The test within
same symbol: the 37 symbols that alternate interval in 2026 go from −0.67
bp/day in its 8-h weeks to −12.79 bp/day in its short weeks. The interval
It is a stress marker, not a lie multiplier.

**5. The artifact is in the 8 o'clock convention, and it is huge.** Measure it
dispersion of 2026 with `rate8h` gives **189.49 bp/day versus 30.25 reais: 6.3
times**. Almost all of that excess is multiplying by 8/interval symbols that already
They have double or quadruple the number of events. If the laboratory had looked at the
dispersion with the H5 convention would have seen a six times greater opportunity
que la que existe.

## What it means for the laboratory

- **The correct measurement is the daily cash** (sum of rates). It is the one used by
  H10 panel and the one to use in all carry families. Is left over
  noted in the plan as a convention.
- **H10 screening is not reviewed**: its 80.51 bp median dispersion is already
  estaban en cash. El veredicto (falla frente a 240) se mantiene.
- **H5 used the 8 h convention, but its panel does not suffer from it**: out of 141,980 events,
  141,879 are at 8 hours, 99 at 2 hours and 2 at 4 hours. The 856.80 USD of funding is cash in the
  practice. The risk of convention is latent and only bites in universes
  widths like that of H10, which already measured cash. I corrected a previous statement here
  My opinion was that this component was inflated: it is not.
- **For future families**: if a signal is defined above the funding level,
  It is defined on annualized cash, not on the rate per event. The rate for
  event only serves to compare symbols in the same interval.

## Boundaries

- 2020-2022 has **only funding**, without klines: it serves to characterize the premium
  and dispersion, not for a backtest that needs prices. The klines of
  frozen panel continue starting in 2023-01.
- The extended panel does not replace the frozen H10 panel: it is another piece, with its
  own hash, and was not used to re-measure any family.
- 2020 and 2021 have 62 and 116 symbols: the comparison between years mixes size
  of universe with regime. The figures for 2025-2026, with 591 and 806 symbols, are
  those that support the answer.

## Reproducir

```
python scripts/extend_panel_2020.py --workers 32
python scripts/funding_interval_analysis.py
```

Salidas: `data/h10ext/funding_daily.csv`, `data/h10ext/freeze.json` (commiteado)
y `data/h10ext/dispersion.json`.
