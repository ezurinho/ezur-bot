# H12 — Cross-check del colector contra Tardis (2026-08-01)

**Fecha:** 2026-11-29
**Estado:** verificación de datos. **No es un backtest, no usa L2 y no mide
P&L.**
**Fuente gratuita:** Tardis.dev, primer día de cada mes sin Data API key.
**No se compró nada.** No se usó cuenta, trial ni tarjeta.

---

## 1. Qué se cruzó

El dataset de liquidaciones de ~30 días
(`data/h12/audit/liquidations_full_20260807.csv`, cobertura 2026-07-08/2026-08-06)
contra los ficheros gratuitos de Tardis del **2026-08-01** para BTC/ETH en:

| Colector | Tardis exchange | Símbolo Tardis |
|---|---|---|
| binance | `binance-futures` | `BTCUSDT`, `ETHUSDT` |
| bybit | `bybit` | `BTCUSDT`, `ETHUSDT` |
| okx | `okex-swap` | `BTC-USDT-SWAP`, `ETH-USDT-SWAP` |

URLs: `https://datasets.tardis.dev/v1/{exchange}/liquidations/2026/08/01/{symbol}.csv.gz`.
Responden 200 sin `Authorization`. Los ficheros quedan en
`data/h12/crosscheck_tardis/` (gitignored).

Los importes de OKX se convierten de contratos a base con los multiplicadores
del instrumento: BTC 0,01 y ETH 0,1. Sin esa conversión, el notional de OKX
sale 100× inflado.

## 2. Totales del día

| Venue | Símbolo | Filas colector | USD colector | Filas Tardis | USD Tardis | Tardis/colector |
|---|---|---:|---:|---:|---:|---:|
| Binance | BTC | 368 | 13,501 M | 363 | 11,004 M | 0,815 |
| Binance | ETH | 441 | 32,787 M | 434 | 26,472 M | 0,807 |
| Bybit | BTC | 482 | 6,375 M | 482 | 6,375 M | 1,000 |
| Bybit | ETH | 538 | 5,277 M | 538 | 5,277 M | 1,000 |
| OKX | BTC | 130 | 1,332 M | 130 | 1,332 M | 1,000 |
| OKX | ETH | 245 | 1,460 M | 245 | 1,460 M | 1,000 |
| **Total** | | **2.204** | **60,733 M** | **2.192** | **51,920 M** | **0,855** |

Bybit y OKX coinciden **al céntimo** en filas y notional. Binance no: el
colector captura **+23,5 %** de notional.

## 3. ¿El colector pierde filas de Tardis?

Cruce fila a fila en Binance por símbolo, lado, importe exacto y timestamp
±3 s (el precio no se usa para emparejar porque las dos fuentes publican
precios distintos para la misma liquidación).

| Métrica | Valor |
|---|---:|
| Filas Tardis | 797 |
| Filas Tardis emparejadas en el colector | **797 (100 %)** |
| Filas solo en Tardis | **0** |
| Filas solo en el colector | 12 |
| Notional solo en el colector | 8,645 M |
| Notional emparejado, colector vs Tardis | 37,643 M vs 37,476 M (+0,45 %) |
| Claves duplicadas exactas en el colector | 0 |

Las 12 filas extra no son duplicados: no existe su importe en Tardis en todo
el día. Están concentradas en la cascada de ETH de las 18:30–18:31 y son
órdenes de venta (liquidación de longs), con importes como 1.075,083 ETH,
1.011,721 ETH, 517,975 ETH o 27,2 BTC.

La explicación encaja con la propia documentación de Tardis: el stream
`forceOrder` de Binance publica como máximo un snapshot por segundo. Varias
órdenes de liquidación del mismo segundo se pierden en Tardis. El colector las
conserva.

## 4. Eventos del día

Mismo trigger del charter (1m ≥5 M, 5m ≥10 M, ≥5 prints, separación 30 min):

| Fuente | Eventos 10 M | Evento | 5m USD | Prints 5m |
|---|---:|---|---:|---:|
| Colector | 1 | 2026-08-01 18:30 Binance ETH | 10,983 M | 17 |
| Tardis | 1 | 2026-08-01 18:30 Binance ETH | 10,420 M | 16 |

A 25 M y 50 M: **0/0 en ambas fuentes**. El máximo 5m del día es 19,90 M en el
colector y 13,76 M en Tardis, a las 18:34; ninguno llega a 25 M.

No hay ningún bucket de 5 minutos en el que Tardis supere al colector por más
del 5 %. El colector no solo no pierde el evento: lo ve con **5,4 % más** de
notional en la ventana del trigger.

## 5. Veredicto

**El 14/1/0 no está subcontado por pérdida de liquidaciones en el único día
solapado.** En 2026-08-01:

- el colector contiene el **100 %** de las filas de Tardis;
- añade 12 prints y 8,645 M que Tardis no tiene;
- ambos detectan el mismo evento a 10 M y ninguno a 25/50 M;
- Bybit y OKX son idénticos al céntimo.

Si el resto de los 30 días se comporta como este, el conteo no está
infravalorado; si acaso, un conteo hecho con Tardis sería más bajo. La
hipótesis de que el colector pierde cascadas queda descartada **para este día**,
que es precisamente un día de cascada y el único solapamiento posible con la
muestra.

Esto **no valida los otros 29 días** ni convierte el 14 en un número de
clusters: la separación de 30 min del charter sigue reduciendo los 8
minutos-disparo de Binance a 5. Pero ese posible sobreconteo es un problema
distinto del subconteo que se preguntaba.

## 6. Límites

- Un solo día gratuito; no es una muestra aleatoria de los 30 días.
- 2026-08-01 tuvo una cascada, así que es el caso exigente, no el promedio.
- Tardis no es un patrón oro para Binance: su `forceOrder` está limitado a un
  snapshot por segundo. La comparación mide recall del colector, no calidad
  absoluta de Tardis.
- Sin L2, sin fills, sin fees y sin P&L.
- No se toca el holdout 2026-12-01/2027-05-31 ni `TRIALS.md`.

## 7. Integridad de los ficheros

| Venue | Símbolo | Bytes | SHA-256 |
|---|---|---:|---|
| binance | BTCUSDT | 6.201 | `6d2d4066440177d6dba4d1ca05cdaf2a5932141695f7266284788f626455df38` |
| binance | ETHUSDT | 7.513 | `e3d5a6febaffeb5f4ffa941093fb74285b7e6851d439a8e9dfeb207536df38fc` |
| bybit | BTCUSDT | 5.407 | `e9f05ee6d1b9f6a3b699002e0106747fd1b8e85f31fdfbe3d6e54688486115c2` |
| bybit | ETHUSDT | 6.238 | `a89600bdcf33180b77c80b47818af869435eff7550bf98f4147f8bf8e6ee971c` |
| okx | BTC-USDT-SWAP | 2.253 | `2f443e7ed1e7d115e57b60e0f98cbf2bd82c9f9a64d6f8ba519e8b8552fa9b74` |
| okx | ETH-USDT-SWAP | 4.090 | `77b8e45b52db6f35bb854e0dd689d07b587052fa7e3fb7b05b8fcfec2f4fcff8` |

## 8. Reproducir

```bash
python scripts/h12_tardis_crosscheck.py \
  --liquidations data/h12/audit/liquidations_full_20260807.csv \
  --outdir data/h12/crosscheck_tardis
```

Descarga los seis ficheros gratuitos, escribe
`crosscheck_20260801.json` y no requiere API key.
