---
id: lab-h12-audit-v2
title: "H12: charter v2.0 congelado"
category: decision
status: active
tags: [h12, audit, data]
created: "2026-11-29T15:00:23"
updated: "2026-11-29T15:00:23"
---

<!-- compiled_truth -->
The H12 v2.0 charter was frozen on 2026-11-29 at `docs/AUDIT-H12-DATOS-v2.md`, SHA-256 `116a7140786a5a3260c48d8afe4a09d08cdfd2cb8cd7b20f98c02aedaaec4473`.
Set Binance USDⓈ-M perpetual as primary venue, BTCUSDT and ETHUSDT, window 2025-11-01/2026-10-31, maximum budget of 500 EUR and 40 hours.
G4-F requires ≥50 raw and ≥30 effective clusters at 10 M; G6-E requires ≥10 events and ≥20 fills at 25 M; there is no CONDITIONAL GO or offset between gates.
The 2026-07-15 25M event remains unconfirmed: its count in the 30-day sample is indeterminate between 0 and 1 and is not used as a calibration anchor.
El holdout 2026-12-01/2027-05-31 sigue sellado y `docs/TRIALS.md` no se toca. Ver [[lab-holdout-y-ensayos]].


## Timeline

- time: 2026-11-29T15:00:23
  kind: decision
  summary: "Created this page: H12: charter v2.0 congelado"
  source: docs/AUDIT-H12-DATOS-v2.md
  affects: [lab-h12-audit-v2]

- time: 2026-11-29T15:00:23
  kind: decision
  summary: "Congela H12 v2.0 con Binance, 500 EUR y G4-F/G6-E"
  source: "docs/AUDIT-H12-DATOS-v2.md, commit c8aee72"
  affects: [lab-h12-audit-v2]
