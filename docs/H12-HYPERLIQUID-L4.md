#H12 — Hyperliquid L4: access, size, coverage and minimum sample

**Fecha:** 2026-11-29
**Status:** data verification and proposal. **Nothing was purchased, nothing was used
L2 nor P&L was calculated.**
**Object:** check if Hyperliquid's free L4 and its settlements
They serve to calibrate the H12 fill model, and propose the minimum sample.

---

## 0. Veredicto corto

- **Access:** yes. The L4 release of Zenodo (DOI `10.5281/zenodo.18184441`) is
  open, CC BY 4.0, without API key, with HTTP 200 and download by ranges (206).
- **Size:** **195.32 GB** in 15 files. The BTC+ETH L4 core (orders
  accepted + book diffs) are **80.94 GB**; the rest are rejections, SOL and trades.
- **Coverage:** orders and book diffs from **December 2025**, 744 files
  schedules per file, **no gaps**, BTC/ETH/SOL. Trades from October 2025 to
  January 2026 with some gaps; December is complete.
- **Liquidations:** **there is no explicit stream**. They are identified by
  `tifId=5` (`LiquidationMarket`) y `statusId=16` (`liquidatedCanceled`) en las
  orders, and join the trades by `oid`. In the first hour of BTC there is
  **2,081 `tifId=5` records**, with **621 at minute 4**.
- **Hard problem:** Zenodo's L4 are **pure diffs, without initial snapshot**.
  It does not allow validating the absolute queue of a fill model from scratch. The
  minimum sample must separate a cheap pre-test (mechanical, bounded queue) from
  a clean validation with your own node.

## 1. Acceso verificado

### 1.1 Zenodo (L4 gratuito)

- Registro: `https://zenodo.org/api/records/18184441`.
- Licencia CC BY 4.0; `access_right: open`; 15 ficheros.
- `curl` returns 200 and `content-length` correct; `Range` requests
  They return 206 and allow you to read headers and first lines without downloading 50 GB.
- Descargados y verificados: `README.md`, `SCHEMA.md`, `read_data.py`,
  `mapdir.tar.xz`, the first hour of BTC (`btc_00.data.gz`, 7,882,598
  records, full gzip) and the first 4 MB of the book diffs tar.
- The official `read_data.py` reader decodes the 54-byte binary; he
  first hour record is parsed without errors.

### 1.2 S3 oficial de Hyperliquid

- `s3://hyperliquid-archive` contiene **solo L2** (`market_data/.../l2Book`) y
  `asset_ctxs`; **no hay L4 ni liquidaciones**.
- `s3://hl-mainnet-node-data` contiene `node_fills_by_block`, `node_fills`,
  `node_trades`, `replica_cmds`, `explorer_blocks` y `misc_events_by_block`;
  **no contiene raw book diffs ni order statuses**.
- Both buckets are **requester-pays**. Without AWS credentials, the request
  anonymous returns **403**: `Anonymous users cannot invoke requests against
  Requester Pays buckets. Please authenticate.`
- There is no AWS CLI or credentials on this machine, so **not listed or
  downloaded nothing from the official S3**. The fill sizes quoted below are
  the inventory published by Dwellir, not its own measurement.

### 1.3 Alternativas

- **Dwellir** tiene `node_raw_book_diffs_by_block` y
  `node_order_statuses_by_block` since 2026-01-22, more snapshots since
  2026-04-14, but it is a **paid** file and was not used.
- **Hydromancer Reservoir** es requester-pays y ofrece fills y L2, no L4.
- **Hyperliquid API**: only gives current books and fills per wallet (maximum
  10,000 recent). It is not a historical L4 source.

## 2. Size

| Fichero | GB |
|---|---:|
| `btc_orders_202512.tar.xz` (BTC orders accepted) | 19.27 |
| `eth_orders_202512.tar.xz` (ETH orders accepted) | 12.12 |
| `book_diffs_202512.tar` (diffs BTC/ETH/SOL) | 49,56 |
| `btc_rejected_202512.tar.xz` | 46,04 |
| `eth_rejected_202512.tar.xz` | 24,09 |
| `sol_orders_202512.tar.xz` | 6,27 |
| `sol_rejected_202512.tar.xz` | 8,53 |
| `trades_2025_10.tar` | 10,05 |
| `trades_2025_11.tar` | 8,85 |
| `trades_2025_12.tar` | 6,69 |
| `trades_2026_01.tar` | 3,85 |
| `mapdir.tar.xz` + docs | 0,01 |
| **Total** | **195,32** |

Sizes per hour verified in the tar:

- BTC orders: **71.7 MB** compressed per hour.
- ETH orders: **47.2 MB** per hour.
- Book diffs: **76.1 MB** the first file; **94.7 MB** the second.
- Trades: **19.4 MB** the first hour.

There is no need to download the 195 GB: for the fills model, the commands are enough
accepted and the BTC/ETH book diffs (80.94 GB), and from there only the windows.

## 3. Cobertura

| Stream | Cobertura | Huecos |
|---|---|---|
| Order statuses | 2025-12-01/2025-12-31, BTC/ETH/SOL, 744 files/schedules per file | None |
| Book diffs | 2025-12-01/2025-12-31, BTC/ETH/SOL, 744 ficheros/horarios | Ninguno |
| Trades | 2025-10-01/2026-01-31, 250+ perpetuos | Oct 2 h, Nov 10 h, Dic 0, Ene 1 |

Consequence: **10-Oct-2025 does not have L4** in this release; just trades. He
L4 available is December 2025. The pilot must abandon the idea of
rebuild 10-Oct with L4 and choose a December waterfall.

## 4. Liquidaciones

### 4.1 What's there and what's not

- There is no `liquidations` file. The release does not include the fill stream.
- Liquidation orders are marked:
  - `tifId = 5` → `LiquidationMarket` (motor market order)
    liquidación).
  - `statusId = 16` → `liquidatedCanceled` (order canceled due to liquidation).
- The explicit fill of a settlement is only in the fill format of the
  API: `liquidation` field with `liquidatedUser`, `markPx` and `method`
  (`market`/`backstop`). That format is `node_fills_by_block`.
- For the free release, the way is: locate `tifId=5` by `oid`, join with
  `trades.side_info[].oid` and get executed price/size.

### 4.2 Verification in the first hour of BTC

Fichero `20251201/btc_00.data.gz`:

- 7.882.598 registros, de 2025-11-30 23:59:59.867 a 2025-12-01 00:59:59.775.
- **2,081 records with `tifId=5`**; 0 with `statusId=16`.
- Distribution per minute: **621 in minute 4**, 159 in minute 33, 139 in minute 6, 125
  in 8, 106 in 32, 50 in 51.
- That is: the first hour already contains a clear settlement cluster and a
  second independent pulse at 47 minutes (00:04 and 00:51), enough to
  Start selecting events without scanning the entire month.

## 5. The snapshot problem

The release is **diffs**, not an initial book:

- In the first 4 MB of the first book diffs file there are 124,201 `new`,
  124.516 `remove` y 4.482 `update`: es un diff, no un snapshot.
- Book diff records **do not have timestamp**: only `user`, `oid`,
  `coin`, `side`, `px` and `raw_book_diff`. Time must be recovered
  crossing `oid` with orders and trades.
- The first file on the tar is `20251201/ex22.gz` and the second `ex4.gz`:
  tar **is not in time order**. To extract a specific time you need
  a ranged header index (the tar is not compressed, so it is
  posible sin bajar 50 GB).
- The order stream starts with events, not with a photo of the book. A
  `oid` of the first book diff (`254938217710`, BTC) **does not appear** at time 0
  of BTC orders, which confirms that the first file is not time 0.

Without snapshot, the queue that was in front of an order at the beginning of the window is
unknown. Rebuilding from scratch and using the first few hours introduces a
bias: the tail is underestimated and the fill rate is overestimated. The project
`KimSoo7261/hyperliquid_microstructure` reconstructs the entire month from
same streams, recover timestamps and reset the book in gaps >5 s, but not
publishes the initial snapshot; serves as an implementation reference, not as
solution to the missing data.

**Conclusion:** The free L4 is used for a mechanics pre-test and for a
tail **bounded**, not to certify the absolute probability of fill.

## 6. Minimum sample P0 — free pre-test

**Objective:** falsify the mechanics of the model (fill/no-fill, partials,
latency, markout) with the lowest possible data volume. Does not certify tail
absoluta.

**Design:**

- Symbols: BTC and ETH.
- Day: 2025-12-01, first 6 hours UTC.
- Events: 3 settlement clusters ≥30 min apart, chosen by
  `tifId=5` (≥20 records/min) and notional; the first is at 00:04 (621
  records) and the second one at 00:51. If there are not three in 6 hours, extend to
  12 horas (coste lineal).
- Controls: 2 windows of 40 min without `tifId=5` burst, same symbol and
  franja horaria.
- Window per event: −5 to +15 min (20 min); the fills probe is canceled at
  60 s, el markout se mide a 1/5/30 min.
- Files: 6 hour orders (BTC 6×71.7 MB + ETH 6×47.2 MB ≈ 713 MB),
  book diffs of the 5 windows (5×~85 MB ≈ 425 MB) and trades of those hours
  (5×~19 MB ≈ 97 MB). **Total ≈ 1.2 GB compressed**, extracted by range
  tar and streaming from `.tar.xz`.
- Without snapshot: the queue is calculated from the first `new` of each order and is
  publishes a band with 0%, 50%, and 100% of the previous visible queue. I don't know
  reports a point probability without that band.

**Metrics:** fill rate per offset (0/2.5/5/10 bp), time to fill,
partial, notional filling, median price error/p95, markout 1/5/30 min,
sensibilidad a latencia ×2 y cola ×2.

**Decision rule:** if the model does not classify fills or markouts within
charter tolerances (§4.3: rate ≤10 pp, median price ≤1 tick, p95
≤2 ticks, size ≤20%, zero overfills) or with the queue bounded, **stop**.
No tiene sentido gastar infraestructura en P1.

## 7. Muestra limpia P1 — nodo propio, 0 coste de datos

**Goal:** validate the absolute queue and actual settlement. It's the only way
without purchasing data that the snapshot solves.

- Run a non-validating Hyperliquid node with
  `--write-fills --write-order-statuses --write-raw-book-diffs` durante
  **24-48 h** (minimum 24 h; 48 h if 3 clusters do not come out).
- Capture an **L4 snapshot** at startup from the ABCI state and apply the
  diffs posteriores.
- Universe: BTC and ETH; 3 settlement clusters + 2 controls, same
  geometry than P0.
- The node fills bring `liquidation.liquidatedUser`, `markPx` and `method`;
  that is the liquidation label without ambiguity.
- Cost: infrastructure and bandwidth, **no data purchase**. The node
  writes on the order of 70-100 GB/day of logs (estimate from the
  Dwellir inventory: 18.56 TB of order statuses in ~250 days ≈ 74 GB/day,
  plus book diffs and fills); filtered to BTC/ETH and compressed, the pilot fits in
  ~20-30 GB (estimate). Temporary disk ~200 GB.

**Decision rule:** If P1 calibrates the model (same tolerances), the model
can be used in a pre-registration with a calibration plan. If not, it is declared no
calibrado y H12 no se pre-registra.

## 8. Limits of this verification

- The full release was not downloaded; access, sizes, format were verified
  and a full hour of BTC.
- Official S3 could not be listed: requires AWS and is requester-pays. The
  `node_fills_by_block` sizes (~294.58 GB and ~26 GB/month until 2026-09-28)
  They are third party inventory, not self-measurement.
- The L4 release does not have a snapshot or explicit settlement fill; P0 it
  acota, P1 lo resuelve.
- No se toca el holdout 2026-12-01/2027-05-31, no se usa L2 y no se calcula
  P&L.

## 9. Referencias

- Zenodo: `https://zenodo.org/records/18184441` (CC BY 4.0).
- Esquema de nodo: `https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/nodes/l1-data-schemas`.
- Official history: `https://hyperliquid.gitbook.io/hyperliquid-docs/historical-data`.
- Fills with settlement: `https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/websocket/subscriptions`.
- Reference reconstruction: `https://github.com/KimSoo7261/hyperliquid_microstructure`.
