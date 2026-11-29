# H12 — Estudio tamaño-vs-reversión (paso 1)

**Fecha:** 2026-11-29
**Estado:** resultado descriptivo. **No es un backtest, no es un pre-registro
y no mide P&L.**
**Datos:** liquidaciones Binance BTC/ETH del checkpoint A
(`data/h12/audit/liquidations_full_20260807.csv`, SHA-256
`c07351b498ea8cbe6e3255cff25f9d5bafd1b48c54019bd67ddeda7d2dc853c8`) y klines
1m de Binance USDⓈ-M (`data.binance.vision`).
**Script:** `scripts/h12_size_reversion.py`.
**Salida local:** `data/h12/size_reversion/size_reversion.json` (gitignored).

---

## 1. Qué se mide

Para cada cascada se toma el minuto del trigger (`t0`) y se calcula, con
klines de 1 minuto:

- **Excursión adversa:** desde el open de `t0` hasta el peor precio de los
  primeros 60 minutos, en la dirección del flujo forzado.
- **Reversión a h minutos:** desde el peor precio de las barras
  `[t0, t0+h)` hasta el cierre de `t0+h`. Para liquidación de longs el lado
  pasivo es compra; para shorts, venta.
- **Cota superior:** se asume fill perfecto en el peor precio. No hay cola,
  latencia, fees ni fills parciales. Si esta cota no supera el listón, ninguna
  ejecución real lo hará.

El listón es **100 pb**. Se añade el horizonte de **1 minuto** porque la sonda
del charter (§4.1) cancela a los 60 segundos; 5/30/60 min son markout, no el
tiempo de vida de la orden.

## 2. Conteo: 8 minutos-disparo, 5 clusters

El checkpoint A reportó 8 eventos Binance a 10 M, pero ese número era de
**minutos-disparo**, no de clusters tras la separación de 30 min del charter.
La regla del charter deja **5 clusters**; los otros 3 son segundas oleadas
dentro del mismo cluster:

| Cluster | Eventos | Segunda oleada |
|---|---|---|
| 2026-07-15 12:53 ETH | 2 | 13:02 |
| 2026-07-16 08:10 ETH | 2 | 08:14 |
| 2026-07-20 18:12 BTC | 1 | — |
| 2026-07-31 14:06 BTC | 1 | — |
| 2026-08-01 18:30 ETH | 2 | 18:31 |

Sensibilidad del conteo (misma ventana): 8/1/0 minutos-disparo y 5/1/0
clusters para suelos de 10/25/50 M.

## 3. Resultados por evento

`P` = primario del cluster; `n` = segunda oleada. `rev` en pb.

| t0 UTC | Símbolo | | Lado pasivo | 5m USD | Adv | rev1 | rev5 | rev30 | rev60 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 07-15 12:53 | ETH | P | venta | 26,78 M | 167,9 | −3,3 | 19,4 | 38,9 | **146,7** |
| 07-15 13:02 | ETH | n | venta | 12,92 M | 82,8 | 15,8 | 53,8 | 33,1 | 86,6 |
| 07-16 08:10 | ETH | P | compra | 10,93 M | 169,0 | 49,1 | −16,8 | **108,3** | 66,5 |
| 07-16 08:14 | ETH | n | compra | 16,75 M | 85,4 | −16,8 | 8,4 | 79,8 | 61,8 |
| 07-20 18:12 | BTC | P | venta | 15,63 M | 32,5 | 1,1 | 10,7 | 58,3 | **100,0** |
| 07-31 14:06 | BTC | P | compra | 16,56 M | 76,2 | 13,1 | 58,8 | 55,3 | 36,2 |
| 08-01 18:30 | ETH | P | compra | 10,98 M | 173,7 | −31,1 | 50,2 | 80,6 | **100,2** |
| 08-01 18:31 | ETH | n | compra | 19,88 M | 127,9 | 37,0 | 58,5 | 77,1 | 91,7 |

## 4. Agregado

### 5 clusters primarios

| Horizonte | Mediana | Media | ≥100 pb |
|---|---:|---:|---:|
| 1 min | 1,1 | 5,8 | 0/5 |
| 5 min | 19,4 | 24,5 | 0/5 |
| 30 min | 58,3 | 68,3 | 1/5 |
| 60 min | 99,99 | 89,9 | 2/5 |

El evento de 25 M (26,78 M a 5 min) es el mejor a 60 min (146,7 pb), pero su
reversión a 1 min es **−3,3 pb** y a 5 min 19,4 pb. El de 07-20 es el que
roza el listón a 60 min con 99,99 pb, no 100,0.

### 8 minutos-disparo (incluye anidadas)

| Horizonte | Mediana | ≥100 pb |
|---|---:|---:|
| 1 min | 7,1 | 0/8 |
| 5 min | 34,8 | 0/8 |
| 30 min | 67,7 | 1/8 |
| 60 min | 89,2 | 2/8 |

### Tamaño vs reversión

- Clusters primarios: Spearman 5m-USD vs rev60 = **0,30** (n=5).
- Los 8 minutos: **0,17** (n=8).
- Con 5 observaciones no hay inferencia posible; el signo es descriptivo y
  el evento de 25 M es una sola observación.

## 5. Veredicto

**La reversión no cubre el listón de 100 pb en el horizonte de la sonda.**

- A 1 minuto —el tiempo de vida real de la orden— la cota superior perfecta
  es **1,1 pb de mediana** y **0/5** eventos llegan a 100 pb.
- A 5 minutos: 19,4 pb, 0/5.
- A 30 minutos: 58,3 pb, 1/5.
- Solo a 60 minutos la mediana toca **99,99 pb** y **2/5** eventos superan
  100 pb. Eso es 60 veces el horizonte de la sonda y depende de deriva
  posterior al evento, no de capturar el impacto.

La conclusión práctica es que la premisa económica de H12 **no se sostiene
para una sonda pasiva de 60 segundos** en esta muestra. No autoriza a comprar
L2. Si el conteo de 12 meses confirmara este régimen, H12 solo podría
replantearse con un horizonte de salida de decenas de minutos, lo que cambia
la estrategia, el riesgo y el pre-registro; no es el H12 del charter.

## 6. Límites

- 30 días de un régimen tranquilo; no incluye el 10-oct-2025 ni 12 meses.
- 5 clusters primarios; potencia estadística nula.
- Klines de 1 minuto: el extremo y el cierre tienen resolución de minuto.
- La reversión desde el extremo es una **cota superior**; el fill real sería
  peor por cola, latencia y tamaño.
- Sin L2, sin modelo de fills, sin fees, sin P&L y sin número de ensayo.
- Fuente de liquidaciones de un colector tercero. Como control de alineación,
  los 142 prints de liquidación de las ventanas caen dentro del rango
  high/low de su kline de 1 minuto (0 fuera por más de 5 pb).
- No se toca el holdout 2026-12-01/2027-05-31 ni `TRIALS.md`.

## 7. Reproducir

```bash
python scripts/h12_size_reversion.py \
  --liquidations data/h12/audit/liquidations_full_20260807.csv \
  --outdir data/h12/size_reversion
```

Descarga las klines diarias a `data/h12/size_reversion/klines/` y escribe
`size_reversion.json`.
