# Historical dataset manifest (ADR 0.2)

This document establishes the `data` contract and the `manifest.json` scheme that
accompanies the CSV built from Binance Vision. The engine and the live feed do not
change: `data.provider=simulated` is still the full path by default.

## Configuration

```json
{
  "data": {
    "provider": "vision",
    "market": "spot",
    "symbol": "BTCUSDT",
    "interval": "1m",
    "history_start": "2020-01",
    "history_end": "2026-10",
    "manifest": "data/vision/BTC-USDT.spot.1m.manifest.json"
  }
}
```

| Field | Values | Rule |
|---|---|---|
| `provider` | `simulated` (default), `vision` | `vision` only enables the constructor; does not change the feed. |
| `market` | `spot`, `um`, `quarterly` | `um` and `quarterly` read from `futures/um`. |
| `symbol` | `BTCUSDT`, `BTCUSDT_240329` | The exact symbol of the vendor. `quarterly` requires `_YYMMDD`. |
| `interval` | `1m` | It is the base; 15 m, 1 h, 4 h and 1 D come out of resampling. |
| `history_start` | `YYYY-MM` | First month included. |
| `history_end` | `YYYY-MM` or `null` | Last month included; if missing, the last month closed in UTC. |
| `manifest` | non-empty path | Manifest path; it should be specific to the dataset. |

The CSV uses the normalized symbol `BTC-USDT` (or the quote currency derived from the symbol), not
the name of the contract. Thus the engine does not learn routes or exchange names.

## Command

```bash
python -m server.market.vision_builder \
    --config data/config.json \
    --out data/vision/BTC-USDT.spot.1m.csv \
    --cache data/vision
```

The builder **always** revalidates the cached ZIP against `.CHECKSUM`
published. If the checksum does not exist, cannot be read, or does not match, abort the
month; it does not reuse a file without a checksum. It also writes a daily CSV by
default; `--no-resample` disables it.

## Manifest schema

Shortened example (one month):

```json
{
  "manifest_version": 1,
  "vendor": "binance_vision",
  "market": "spot",
  "symbol": "BTCUSDT",
  "bot_symbol": "BTC-USDT",
  "interval": "1m",
  "dataset_id": "<sha256 of the 1 m CSV>",
  "range": {
    "start": "2020-01",
    "end": "2020-01",
    "first": "2020-01-01T00:00Z",
    "last": "2020-01-31T23:59Z"
  },
  "rows": 44640,
  "days": 31,
  "expected_days": 31,
  "missing_days": 0,
  "gaps": {"count": 0, "missing_bars": 0, "max_gap_minutes": 0},
  "months": [
    {
      "month": "2020-01",
      "rows": 44640,
      "file": "BTCUSDT-1m-2020-01.zip",
      "url": "https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1m/BTCUSDT-1m-2020-01.zip",
      "sha256": "<sha256 of the ZIP>"
    }
  ],
  "checksums": {"BTCUSDT-1m-2020-01.zip": "<sha256 of the ZIP>"},
  "checksum_coverage": 1.0,
  "rolls": [],
  "continuous": false,
  "funding": {"status": "not_applicable"},
  "derived": {
    "rule": "1D",
    "rows": 31,
    "first": "2020-01-01T00:00:00+00:00",
    "last": "2020-01-31T00:00:00+00:00",
    "dataset_id": "<sha256 of the daily CSV>"
  },
  "built_at": "2026-11-28T00:00:00+00:00",
  "code_version": "0.1.0",
  "manifest_sha256": "<canonical sha256 of this object without this field>"
}
```

### Fields

| Field | Meaning |
|---|---|
| `manifest_version` | Schema version; today `1`. |
| `vendor` | `binance_vision`. |
| `market` / `symbol` | Bot market and exact vendor symbol. |
| `bot_symbol` | Standard symbol that appears in the CSV (`BTC-USDT`). |
| `interval` | `1m`; the base is not resampled in the main CSV. |
| `dataset_id` | SHA-256 of the main CSV; it is the identifier used by the ledger. |
| `range` | Requested month and first/last effective bar. |
| `rows` | Written bars, after the quarterly cut if applicable. |
| `days` | Different UTC days with at least one bar. |
| `expected_days` / `missing_days` | Calendar days between the first and last bar, and those without any. |
| `gaps` | Gaps between consecutive bars: number, missing minutes and maximum gap in minutes. They are not filled. |
| `months` | One record per month: rows, URL, ZIP and checksum. |
| `checksums` | ZIP map → SHA-256 to check the cache. |
| `checksum_coverage` | `1.0` only if all included months have checksum; the constructor does not support anything else. |
| `rolls` | `[]` in Phase 1. Continuous rolls are Phase 4. |
| `continuous` | `false`; this constructor does not create a continuous series of futures. |
| `funding` | Explicit state; in Phase 1, funding is not included in the CSV. |
| `derived` | Resampled CSV (default `1D`) with its own hash; `null` with `--no-resample`. |
| `built_at` / `code_version` | UTC build date and code version. |
| `manifest_sha256` | SHA-256 of the manifest canonical serialization without this field. |

`manifest_sha256` is computed with `json.dumps(..., sort_keys=True,
separators=(",", ":"))` over the object **without** `manifest_sha256`. The file is
written later with indentation; the hash does not depend on the file format.

## Invariants

- The ZIP checksum is checked against Binance's `.CHECKSUM`; there is no
  "no checksum" mode.
- Timestamps must be strictly increasing. A duplicate or a jump
  backwards rejects the dataset.
- It validates `low <= open, close <= high` and `volume >= 0`.
- A gap of more than one day rejects the dataset; minor gaps are declared
  in `gaps` and they are not filled.
- The months are ordered complete. A month that Binance does not publish becomes
  an explicit error; it is not confused with an empty month.
- In quarterly it is cut in the last bar with volume. The flat bars
  with volume 0 that Binance publishes after expiration are not part of the
  contract. `contract.expiry` documents last Friday at 08:00 UTC.
- The main CSV uses compact minute UTC timestamps (`...T00:00Z`), which
  `datetime.fromisoformat` interprets as UTC, and numbers without decimal zeros
  leftovers; the value is not rounded.

## Limits of this phase

This manifest **does not** construct the continuous series of quarterlies, it does not calculate
rolls and does not download funding or mark price. For a quarterly contract it validates an
individual and leaves `rolls: []`; continuous sewing is implemented in Phase 4. The
`funding` field declares it instead of pretending coverage.