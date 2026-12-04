# H12 — Checks gratis de pre-flight (2026-11-29)

**Estado:** pre-flight descriptivo. **No es un backtest, no es un pre-registro y
no compra datos.** No usa L2, no calcula P&L y no toca el holdout
2026-12-01/2027-05-31.
**Fuente:** `data/h12/audit/liquidations_full_20260807.csv`, cobertura
2026-07-08/2026-08-06, SHA-256
`c07351b498ea8cbe6e3255cff25f9d5bafd1b48c54019bd67ddeda7d2dc853c8`.
**Script:** `scripts/h12_free_checks.py`.
**Salida local:** `data/h12/free_checks/free_checks.json` (gitignored).

---

## 1. Qué se ha ejecutado

Tres cálculos sobre el CSV de ~30 días que ya existía:

1. **Paridad de venue:** el trigger del charter por Binance, Bybit y OKX, con
   BTC/ETH, 1 min ≥5 M, 5 min ≥10 M, ≥5 prints, separación de 30 min y
   deduplicación por semana ISO y dirección.
2. **25 M ajustado:** el único evento de 25 M recalculado con los ratios de
   sesgo del cross-check de Tardis (0,807 ETH; 0,815 BTC; 0,855 total;
   0,949 ventana del evento).
3. **Simulación de gates:** probabilidad de pasar 10 eventos y 20 fills con la
   tasa observada y con sensibilidades de 0,5/1/2 eventos por 30 días, y con
   tasas de fill del 30/40/50 %.

## 2. Paridad de venue

| Venue | Minutos-disparo | Clusters brutos | Clusters efectivos | Eventos 25 M | Máximo 5 min |
|---|---:|---:|---:|---:|---:|
| **Binance** | **8** | **5** | **4** | **1** | **26,78 M** (ETH, 07-15 12:53) |
| Bybit | 0 | 0 | 0 | 0 | 8,40 M (BTC, 07-14 15:32) |
| OKX | 0 | 0 | 0 | 0 | 4,43 M (BTC, 07-23 15:10) |

**Solo Binance cruza el suelo de 10 M.** El máximo de Bybit son 8,40 M, un
16 % por debajo del trigger; el de OKX, 4,43 M. En los 30 días, el venue del
charter v1.0 —Bybit— tiene **cero** minutos-disparo y cero clusters.

Los 5 clusters brutos de Binance se reducen a **4 efectivos** al colapsar la
misma semana y dirección. Si la tasa se mantuviera 12 meses, la extrapolación
sería ~60,8 brutos y ~48,7 efectivos al año: G4-F (≥50 y ≥30) pasaría, pero con
un margen efectivo de 18,7, no holgado. La muestra es de un régimen tranquilo;
no es una previsión.

**Consecuencia:** la v2.0 no puede congelar «venue Bybit» sin explicar que el
único venue con eventos en la muestra es Binance. No es un detalle de fuente:
cambia qué libro se compra y qué liquidaciones se usan.

## 3. El evento de 25 M y el sesgo del colector

El único evento de 25 M es **Binance ETH, 2026-07-15 12:53 UTC**: 26,78 M en
5 min, 17,65 M en 1 min, 80 prints, liquidación de shorts, lado pasivo venta.
Es el mismo evento del estudio de reversión.

| Corrección | Factor | Notional ajustado |
|---|---:|---:|
| ETH, ratio diario del cross-check | 0,807 | **21,61 M** |
| Total del día, cross-check | 0,855 | 22,90 M |
| Ventana del evento (10,983/10,420) | 0,949 | **25,41 M** |

El evento **atraviesa el umbral de 25 M**: 21,61 M por la corrección más
agresiva, 25,41 M por la más suave. La diferencia entre los dos extremos es el 15 % del mayor, y el evento está solo un 7,1 % por encima de 25 M en bruto.

La sensibilidad por suelo lo confirma:

| Suelo de 5 min | Minutos-disparo | Clusters brutos | Eventos al suelo |
|---|---:|---:|---:|
| 20 M | 1 | 1 | 1 |
| 25 M | 1 | 1 | 1 |
| 30 M | 0 | 0 | 0 |
| 40 M | 0 | 0 | 0 |

No hay ningún otro evento distinto del de 26,78 M entre 20 y 30 M. El 25 M no es un umbral con una
distribución alrededor: es **un solo evento en el borde**. A 20 M sobrevive
incluso con la corrección mínima (21,61 M); a 25 M depende de qué ratio de sesgo
sea el correcto; a 30 M no hay nada.

La sensibilidad a prints únicos no añade eventos: el evento tiene 80 prints, así
que quitar el filtro de ≥5 prints deja el mismo conteo (8 minutos-disparo, 5
clusters, 1 a 25 M). En esta muestra, el trigger no se está perdiendo una
cascada de un solo print.

## 4. Simulación de los gates 10/20

El gate actual de G6-E exige **≥10 eventos de 25 M** y **≥20 fills** (2 por
evento de media). Con 4 órdenes por evento y un fill del 50 %, 10 eventos
producen 20 fills esperados. La distribución no es un punto:

- **Eventos:** 1 evento cada 30 días → 12,17/año; Poisson(12,17).
  P(≥10 eventos) = **0,772**.
- **Fills:** con 10 eventos, 40 órdenes y 50 % de fill, Binomial(40; 0,5).
  P(≥20 fills) = **0,563**. La mediana es 20 y el percentil 5 es **15**.
  Con fill del 40 %, P(≥20) = 0,130; con 30 %, 0,006.
- **Conjunta:** P(≥10 eventos y ≥20 fills) = **0,686** con fill del 50 %;
  0,468 con 40 %; 0,173 con 30 %.

| Tasa de 25 M por 30 días | λ 12 meses | P(≥10 eventos) | P(≥20 fills \| 10) | P(conjunta), fill 50 % | fill 40 % | fill 30 % |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0,0 | 0,000 | 0,563 | 0,000 | 0,000 | 0,000 |
| 0,5 | 6,08 | 0,090 | 0,563 | 0,064 | 0,025 | 0,003 |
| **1,0** | **12,17** | **0,772** | **0,563** | **0,686** | **0,468** | **0,173** |
| 2,0 | 24,33 | 0,9997 | 0,563 | 0,999 | 0,990 | 0,911 |

**Lectura:** incluso si la premisa es cierta —1 evento de 25 M cada 30 días y
50 % de fill— el audit falla los gates de muestra el **31,4 %** de las veces.
Con fill del 40 %, falla el 53,2 %. Y si el evento de 25 M no sobrevive al
ajuste de sesgo (0/30 días), la probabilidad conjunta es **0**.

El gate de **20 fills es la mediana del modelo, no un suelo conservador**: un
modelo correcto con 50 % de fill lo falla el 43,7 % de las veces. El percentil 5
es 15. Si se quiere un suelo de evaluabilidad, 15 es más coherente que 20; si se
quiere conservar 20, hay que declarar el riesgo de falso negativo, no presentarlo
como una puerta neutra.

## 5. Presupuesto y alcance

CryptoStruct cobra **1 €/instrument-day** y el crédito incluye L2, trades y
liquidaciones. El pack de 250 € da 375 días-instrumento; el de 500 € (2 × 250)
da 750.

| Compra | Días-instrumento | Coste | Clusters 10 M/año | Eventos 25 M/año | ¿Viable? |
|---|---:|---:|---:|---:|---|
| BTC 12 m | 365 | 250 € | ~24 | ~0 | **No**: falla G4-F y no tiene prior de 25 M |
| BTC + ETH 12 m | 730 | 500 € | ~61 brutos / ~49 efectivos | ~12 | **Sí, justo** |
| BTC + ETH 6 m | 365 | 250 € | ~30 | ~6 | **No**: falla G6-E |

El único evento de 25 M observado es **ETH**. Un audit BTC-only de 12 meses
tendría que encontrar sus propios eventos de 25 M en BTC, donde la muestra de 30
días no vio ninguno. Es una apuesta, no un plan.

**La conclusión incómoda:** el tope de 250 € y el diseño v2.0 (10 eventos, 20
fills, BTC+ETH) no son compatibles con la tasa observada. El mínimo viable son
**500 €** para 12 meses de ambos símbolos. Las alternativas para quedarse en 250
€ son BTC-only (probablemente falla G4-F y no tiene prior de 25 M), 6 meses
(probablemente falla G6-E), o bajar los gates después de ver los datos, que es
exactamente lo que el charter prohíbe.

## 6. Decisiones antes de congelar

### 6.1 Venue (bloqueante)

- **A. Binance primario (recomendado).** Es el único venue con eventos en la
  muestra; el único evento de 25 M es Binance; el cross-check ya cuantifica su
  sesgo. La auditoría puede usar el ajuste como sensibilidad, no como verdad.
- **B. Bybit primario.** Es el venue del v1.0, pero la muestra de 30 días tiene
  cero minutos-disparo y cero clusters a 10 M. El conteo de 12 meses podría
  encontrar eventos en un régimen de estrés, pero el prior es cero y el gate de
  25 M es casi imposible. No recomendado.
- **C. Binance señal + Bybit ejecución.** Es otra hipótesis (H13), con riesgo de
  lead-lag y basis. No se mezcla con H12 sin un estudio propio.

### 6.2 Presupuesto y alcance (bloqueante)

- **500 €:** BTC+ETH 12 meses, el mínimo viable para el gate de 10 eventos.
- **250 €:** BTC-only 12 meses o BTC+ETH 6 meses; ambos probablemente fallan.
- **Tardis Academic 958 €:** si el hueco de CryptoStruct (Bybit/OKX, ago-sep 2026) toca
  el venue elegido. Para Binance, verificar cobertura antes de pagar.

### 6.3 El evento de 25 M (confirmación)

Antes de usar el 26,78 M como ancla de G6-E, hace falta una tercera fuente para
2026-07-15. Tardis solo da gratis el primer día de cada mes; no cubre ese día.
Si no se puede confirmar y la corrección diaria es la correcta (21,61 M), el
conteo de 25 M de la muestra es **0**, no 1. Eso no invalida la hipótesis, pero
sí impide calibrar el gate con esta muestra.

### 6.4 El suelo de fills (decisión de charter)

Mantener 20 fills es defendible si se declara que es la mediana y que el riesgo
de falso negativo es del 43,7 % con el modelo del 50 %. Bajarlo a 15 (percentil
5) o exigir ≥1 fill en 8/10 eventos es más coherente con un suelo de
evaluabilidad. No lo cambio en el pre-flight: es una decisión que se firma antes
de mirar la ventana de 12 meses.

## 7. Qué no demuestra

- 30 días de un régimen tranquilo no son 12 meses ni un régimen de estrés.
- Los ratios de sesgo vienen de **un solo día** (2026-08-01) y pueden no aplicar
  al 2026-07-15.
- El evento de 25 M es **una observación**; no hay inferencia.
- La simulación de gates es un cálculo de diseño, no evidencia de edge.
- Sin L2, sin fills reales, sin fees y sin P&L.
- No se toca el holdout ni `TRIALS.md`.

## 8. Reproducir

```bash
python scripts/h12_free_checks.py \
    --liquidations data/h12/audit/liquidations_full_20260807.csv \
    --outdir data/h12/free_checks
```

El JSON incluye el detalle por venue, la sensibilidad 20/25/30/40 M, la
sensibilidad a prints únicos y la tabla completa de gates.
