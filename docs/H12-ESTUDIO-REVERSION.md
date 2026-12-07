#H12 — Size-vs-reversal study (step 1)

**Fecha:** 2026-11-29
**Status:** descriptive result. **It is not a backtest, it is not a pre-registration
y no mide P&L.**
**Data:** Binance BTC/ETH settlements from checkpoint A
(`data/h12/audit/liquidations_full_20260807.csv`, SHA-256
`c07351b498ea8cbe6e3255cff25f9d5bafd1b48c54019bd67ddeda7d2dc853c8`) y klines
1m de Binance USDⓈ-M (`data.binance.vision`).
**Script:** `scripts/h12_size_reversion.py`.
**Salida local:** `data/h12/size_reversion/size_reversion.json` (gitignored).

---

## 1. What is measured

For each cascade, the trigger minute (`t0`) is taken and calculated, with
klines de 1 minuto:

- **Adverse excursion:** from the `t0` open to the worst price of the
  first 60 minutes, in the direction of forced flow.
- **Reversal to h minutes:** from the worst price of the bars
  `[t0, t0+h)` until the closure of `t0+h`. For liquidation of longs the side
  passive is purchase; for shorts, sale.
- **Upper bound:** perfect fill is assumed at the worst price. There is no queue,
  latency, fees or partial fills. If this level does not exceed the bar, none
  actual execution will do it.

The bar is **100 bp**. The **1 minute** horizon is added because the probe
of the charter (§4.1) cancels after 60 seconds; 5/30/60 min are markout, not the
order life time.

## 2. Conteo: 8 minutos-disparo, 5 clusters

Checkpoint A reported 8 Binance events at 10M, but that number was
**shot-minutes**, no clusters after 30 min separation from the charter.
The charter rule leaves **5 clusters**; the other 3 are second waves
within the same cluster:

| Cluster | Eventos | Segunda oleada |
|---|---|---|
| 2026-07-15 12:53 ETH | 2 | 13:02 |
| 2026-07-16 08:10 ETH | 2 | 08:14 |
| 2026-07-20 18:12 BTC | 1 | — |
| 2026-07-31 14:06 BTC | 1 | — |
| 2026-08-01 18:30 ETH | 2 | 18:31 |

Counting sensitivity (same window): 8/1/0 minute-shot and 5/1/0
clusters para suelos de 10/25/50 M.

## 3. Results by event

`P` = primario del cluster; `n` = segunda oleada. `rev` en pb.

| t0 UTC | Symbol | | Passive side | 5m USD | Adv | rev1 | rev5 | rev30 | rev60 |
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

The 25 M event (26.78 M at 5 min) is the best at 60 min (146.7 bp), but its
reversal at 1 min is **−3.3 bp** and at 5 min 19.4 bp. The one from 07-20 is the one that
It touches the bar at 60 min with 99.99 bp, not 100.0.

### 8 minutos-disparo (incluye anidadas)

| Horizonte | Mediana | ≥100 pb |
|---|---:|---:|
| 1 min | 7,1 | 0/8 |
| 5 min | 34,8 | 0/8 |
| 30 min | 67,7 | 1/8 |
| 60 min | 89,2 | 2/8 |

### Size vs rollback

- Clusters primarios: Spearman 5m-USD vs rev60 = **0,30** (n=5).
- The 8 minutes: **0.17** (n=8).
- With 5 observations there is no inference possible; the sign is descriptive and
  the 25 M event is a single observation.

## 5. Veredicto

**The reversal does not cover the 100 bp bar on the probe horizon.**

- At 1 minute—the real life time of the order—the perfect upper bound
  es **1,1 pb de mediana** y **0/5** eventos llegan a 100 pb.
- A 5 minutos: 19,4 pb, 0/5.
- A 30 minutos: 58,3 pb, 1/5.
- Only at 60 minutes the median touches **99.99 bp** and **2/5** events exceed
  100 bp. That is 60 times the probe horizon and depends on drift
  after the event, not capturing the impact.

The practical conclusion is that the economic premise of H12 **does not hold
for a 60 second passive probe** in this sample. Does not authorize to buy
L2. If the 12-month count confirmed this regime, H12 could only
rethink with an exit horizon of tens of minutes, which changes
strategy, risk and pre-registration; It is not the H12 of the charter.

## 6. Limits

- 30 days of a calm regime; does not include 10-Oct-2025 or 12 months.
- 5 primary clusters; zero statistical power.
- 1 minute Klines: the end and the close have minute resolution.
- The reversal from the extreme is an **upper bound**; the actual fill would be
  worse for queue, latency and size.
- Without L2, without fills model, without fees, without P&L and without trial number.
- Source of settlements from a third party collector. As an alignment check,
  all 142 window clearance prints fall within the range
  high/low of your 1 minute kline (0 off by more than 5 bp).
- No se toca el holdout 2026-12-01/2027-05-31 ni `TRIALS.md`.

## 7. Reproducir

```bash
python scripts/h12_size_reversion.py \
  --liquidations data/h12/audit/liquidations_full_20260807.csv \
  --outdir data/h12/size_reversion
```

Descarga las klines diarias a `data/h12/size_reversion/klines/` y escribe
`size_reversion.json`.
