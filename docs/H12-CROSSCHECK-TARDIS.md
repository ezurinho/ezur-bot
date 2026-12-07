# H12 — Cross-check del colector contra Tardis (2026-08-01)

**Fecha:** 2026-11-29
**Status:** data verification. **It is not a backtest, it does not use L2 and it does not measure
P&L.**
**Free source:** Tardis.dev, first day of each month without Data API key.
**Nothing was purchased.** No account, trial or card was used.

---

## 1. What was crossed

The ~30-day settlement dataset
(`data/h12/audit/liquidations_full_20260807.csv`, cobertura 2026-07-08/2026-08-06)
against the free Tardis files from **2026-08-01** for BTC/ETH at:

| Collector | Tardis exchange | Tardis symbol |
|---|---|---|
| binance | `binance-futures` | `BTCUSDT`, `ETHUSDT` |
| bybit | `bybit` | `BTCUSDT`, `ETHUSDT` |
| okx | `okex-swap` | `BTC-USDT-SWAP`, `ETH-USDT-SWAP` |

URLs: `https://datasets.tardis.dev/v1/{exchange}/liquidations/2026/08/01/{symbol}.csv.gz`.
200 respond without `Authorization`. The files remain in
`data/h12/crosscheck_tardis/` (gitignored).

OKX amounts are converted from contracts to base with multipliers
of the instrument: BTC 0.01 and ETH 0.1. Without that conversion, the OKX notional
sale 100× inflado.

## 2. Totals for the day

| Venue | Symbol | Collector rows | USD collector | Tardis Rows | USD Tardis | Tardis/collector |
|---|---|---:|---:|---:|---:|---:|
| Binance | BTC | 368 | 13,501 M | 363 | 11,004 M | 0,815 |
| Binance | ETH | 441 | 32,787 M | 434 | 26,472 M | 0,807 |
| Bybit | BTC | 482 | 6,375 M | 482 | 6,375 M | 1,000 |
| Bybit | ETH | 538 | 5,277 M | 538 | 5,277 M | 1,000 |
| OKX | BTC | 130 | 1,332 M | 130 | 1,332 M | 1,000 |
| OKX | ETH | 245 | 1,460 M | 245 | 1,460 M | 1,000 |
| **Total** | | **2.204** | **60,733 M** | **2.192** | **51,920 M** | **0,855** |

Bybit and OKX match **to the penny** in rows and notional. Not Binance: the
colector captura **+23,5 %** de notional.

## 3. Does the collector lose Tardis ranks?

Cross row by row on Binance by symbol, side, exact amount and timestamp
±3 s (price is not used for matching because both sources publish
different prices for the same settlement).

| Metric | Value |
|---|---:|
| Filas Tardis | 797 |
| Filas Tardis emparejadas en el colector | **797 (100 %)** |
| Filas solo en Tardis | **0** |
| Rows only in the collector | 12 |
| Notional only on collector | 8,645M |
| Notional emparejado, colector vs Tardis | 37,643 M vs 37,476 M (+0,45 %) |
| Claves duplicadas exactas en el colector | 0 |

The 12 extra rows are not duplicates: their amount does not exist in Tardis at all
the day. They are concentrated in the ETH waterfall from 18:30–18:31 and are
sell orders (liquidation of longs), with amounts such as 1,075.083 ETH,
1.011,721 ETH, 517,975 ETH o 27,2 BTC.

The explanation fits with Tardis' own documentation: the stream
Binance's `forceOrder` publishes at most one snapshot per second. Several
Settlement orders of the same second are lost in Tardis. The collector
conserva.

## 4. Events of the day

Same charter trigger (1m ≥5 M, 5m ≥10 M, ≥5 prints, 30 min separation):

| Fuente | Eventos 10 M | Evento | 5m USD | Prints 5m |
|---|---:|---|---:|---:|
| Colector | 1 | 2026-08-01 18:30 Binance ETH | 10,983 M | 17 |
| Tardis | 1 | 2026-08-01 18:30 Binance ETH | 10,420 M | 16 |

At 25 M and 50 M: **0/0 in both sources**. The maximum 5m of the day is 19.90 M in the
colector y 13,76 M en Tardis, a las 18:34; ninguno llega a 25 M.

There is no 5-minute bucket in which Tardis outperforms the collector by more
of 5%. The collector not only does not miss the event: he sees it with **5.4% more**
notional in the trigger window.

## 5. Veredicto

**1/14/0 is not undercounted due to loss of settlements on the single day
solapado.** En 2026-08-01:

- the collector contains **100%** of the Tardis rows;
- adds 12 prints and 8,645 M that Tardis does not have;
- both detect the same event at 10 M and neither at 25/50 M;
- Bybit and OKX are identical to the cent.

If the rest of the 30 days behave like this, the count is not
underrated; If anything, a count done with Tardis would be lower. The
hypothesis that the collector loses waterfalls is ruled out **for this day**,
which is precisely a waterfall day and the only possible overlap with the
muestra.

This **does not validate the other 29 days** nor does it convert 14 into a number of
clusters: the 30-minute separation of the charter continues to reduce the 8
Binance's minute-shot to 5. But that possible overcounting is a problem
distinto del subconteo que se preguntaba.

## 6. Limits

- A single day free; It is not a random sample of the 30 days.
- 2026-08-01 had a waterfall, so it's the demanding case, not the average.
- Tardis is not a gold standard for Binance: its `forceOrder` is limited to a
  snapshot per second. Comparison measures collector recall, not quality
  absoluta de Tardis.
- No L2, no fills, no fees and no P&L.
- No se toca el holdout 2026-12-01/2027-05-31 ni `TRIALS.md`.

## 7. Integridad de los ficheros

| Venue | Symbol | Bytes | SHA-256 |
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
