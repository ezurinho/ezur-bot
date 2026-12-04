---
id: paper-gate
title: "Puerta paper: muestra, coste y exposición"
category: decision
status: active
tags: [paper, okx, gate, evidencia]
created: "2026-11-28T21:19:04"
updated: "2026-11-28T21:19:04"
---

<!-- compiled_truth -->
- La puerta paper es distinta de la promoción G5: mide si la muestra del paper ya permite juzgar; no cambia el riesgo ni autoriza LIVE.
- Umbrales: 100 operaciones cerradas o 12 semanas, factor de beneficio > 1,10, esperanza > 0,05 R, drawdown máximo <= 2,5 % del capital inicial y peor día >= -1 %.
- Si a las 12 semanas hay menos de 100 operaciones, el estado es `muestra_insuficiente`; no se aprueba por haber esperado.
- `python -m server.paper --profile profiles/okx --gate` evalúa la puerta y sale con código 1 mientras no sea `pasa`; `--json` publica `paper_gate`, `costs` y `open_position`.
- El coste se mide en R con `fees / abs(pnl_net / r_multiple)` y se compara con `risk.max_cost_r`; el informe marca `SUPERADO` si el máximo excede el límite.
- `contract_size` se deriva de `tick_value / tick_size` cuando el perfil lo deja en `null`, igual que `ExecutionEngine`; en `okx` son 0,001 BTC por unidad.
- Evidencia del 2026-11-29: 0 operaciones cerradas, puerta `pendiente`, BTC long 256 u, nocional 15.200,34 USD (0,61x capital), límite de coste 0,25 R y salida 1 de `--gate`.


## Timeline

- time: 2026-11-28T21:19:04
  kind: decision
  summary: "Created this page: Puerta paper: muestra, coste y exposición"
  source: "sesión 2026-11-29"
  affects: [paper-gate]

- time: 2026-11-28T21:19:04
  kind: decision
  summary: "La puerta paper separa la muestra suficiente de la promoción; añade coste en R y posición viva al informe."
  source: "sesión 2026-11-29"
  affects: [paper-gate]

- time: 2026-11-28T21:19:04
  kind: decision
  summary: "Añade la puerta paper, el coste en R y la exposición de la posición viva; el perfil okx sigue pendiente y sin LIVE."
  source: "sesión 2026-11-29"
  affects: [paper-gate]
