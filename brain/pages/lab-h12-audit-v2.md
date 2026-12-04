---
id: lab-h12-audit-v2
title: "H12: charter v2.0 congelado"
category: decision
status: active
tags: [h12, auditoria, datos]
created: "2026-11-29T15:00:23"
updated: "2026-11-29T15:00:23"
---

<!-- compiled_truth -->
El charter H12 v2.0 quedó congelado el 2026-11-29 en `docs/AUDIT-H12-DATOS-v2.md`, SHA-256 `116a7140786a5a3260c48d8afe4a09d08cdfd2cb8cd7b20f98c02aedaaec4473`.
Fija Binance USDⓈ-M perpetual como venue primario, BTCUSDT y ETHUSDT, ventana 2025-11-01/2026-10-31, presupuesto máximo de 500 EUR y 40 h.
G4-F exige ≥50 clusters brutos y ≥30 efectivos a 10 M; G6-E exige ≥10 eventos y ≥20 fills a 25 M; no hay GO CONDICIONAL ni compensación entre puertas.
El evento de 25 M de 2026-07-15 sigue sin confirmar: su conteo en la muestra de 30 días es indeterminado entre 0 y 1 y no se usa como ancla de calibración.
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
