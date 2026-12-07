---
id: data-real-adr-0-2
title: "Fuente de datos reales (ADR 0.2)"
category: decision
status: active
tags: [data, adr]
created: "2026-11-27T18:04:59"
updated: "2026-11-27T18:38:56"
---

<!-- compiled_truth -->
# Decision

ADR 0.2 was closed on 2026-11-27. Historical long leaves **Binance
Vision** (`data.binance.vision`) and the paper is still **OKX**. The decision
complete, with the quality table and the six-phase plan, is in
`docs/DECISIONES.md` (ADR 0.2).

# Because

`api.binance.com` responds 451/403 from this region and OKX does not deliver years of
1 m without tens of thousands of requests. Vision publishes monthly ZIPs with
`.CHECKSUM` for spot, UM and quarterly, as well as funding and mark price. Already
measured: 3,591,915 1 m sails (2020-01 → 2026-10) and 2,496 daily days without
huecos.

# Lo que fija

- Base de 1 m; 15 m, 1 h, 4 h y 1 D por resample determinista.
- Canonical window 2020-01-01 → present; 2017-2019 context only.
- `BTC-USDT` bot symbol; The vendor symbol lives in the manifest.
- `dataset_id` = SHA-256 del CSV; `manifest_sha256` aparte.
- Rolls with real contracts and explicit ledger; the series of signs goes without
  ajustar.
- Quality: checksums, OHLC, gaps, Binance/OKX reconciliation (median ≤ 5 bp,
  p99 ≤ 25 pb) y funding cada 8 h.
- Adapter is not implemented: `data.provider` remains in `simulated`.

# Consecuencia

G1/G3/G14 go from “not measurable” to measurable and the data score should go up from
3 to 8–9. In exchange, monthly download, checksum verification and reconciliation.


## Timeline

- time: 2026-11-27T18:04:59
  kind: decision
  summary: "Created this page: Fuente de datos reales (ADR 0.2)"
  source: "session 2026-11-27"
  affects: [data-real-adr-0-2]

- time: 2026-11-27T18:05:10
  kind: decision
  summary: Rewrote compiled_truth to the new best understanding
  source: brain update-truth
  affects: [data-real-adr-0-2]

- time: 2026-11-27T18:38:56
  kind: evidence
  summary: "ADR 0.2 dry test: spot/UM/funding 2020-01..2026-10 with 82 months and OK checksums; quarterly ones start in 2021-02 (25 contracts) and their ZIPs include flat bars with 0 volume after expiration."
  source: prueba seca local 2026-11-28
  affects: [data-real-adr-0-2]
