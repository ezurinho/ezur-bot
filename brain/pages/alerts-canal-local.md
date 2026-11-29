---
id: alerts-canal-local
title: "Alertas locales: archivo JSONL y aviso de Windows"
category: decision
status: active
tags: [alertas, notifier, paper, okx]
created: "2026-11-28T20:43:24"
updated: "2026-11-28T20:43:24"
---

<!-- compiled_truth -->
- Con `alerts.channel="auto"` y sin webhook, las alertas se entregan en `data/alerts.jsonl` (una línea JSON) y en un globo de Windows lanzado con PowerShell. No hay servicio externo ni credenciales.
- El globo es best-effort: si Windows lo bloquea, la línea JSONL es la entrega válida y `/api/alerts` muestra el canal y los contadores.
- El perfil `okx` quedó con `alerts.enabled=true`, `channel=auto`, sin URL; el archivo es `data/alerts.jsonl`.
- Un backfill que cruza la medianoche puede procesar una vela vieja después de una nueva. El resumen diario solo se envía si la sesión anterior cerró antes de que abra la nueva; sin esa guarda, cada reinicio resumía la sesión en curso y la marcaba como enviada.
- El resumen se marca en `kv` como `daily_summary:<session_id>`; si se borra esa clave, el próximo cambio de sesión puede reenviarlo.


## Timeline

- time: 2026-11-28T20:43:24
  kind: decision
  summary: "Created this page: Alertas locales: archivo JSONL y aviso de Windows"
  source: "sesión 2026-11-29"
  affects: [alerts-canal-local]

- time: 2026-11-28T20:43:24
  kind: decision
  summary: Rewrote compiled_truth to the new best understanding
  source: "sesión 2026-11-29"
  affects: [alerts-canal-local]
