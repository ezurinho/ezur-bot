---
id: watchdog-paradas-arranque
title: "Watchdog: alertar paradas de arranque sin reiniciar"
category: decision
status: active
tags: [watchdog, arranque, alertas, paper]
created: "2026-11-28T23:06:48"
updated: "2026-11-28T23:06:49"
---

<!-- compiled_truth -->
- El motor expone `startup_block` con `code` y `message` cuando el autoarranque no lo deja operativo. Códigos: `config_invalid`, `equity_mismatch`, `promotion_blocked` y `auto_start_failed`.
- `/api/ready` añade `startup_block` y la razón `startup_blocked`; el mensaje lleva el motivo legible.
- El watchdog clasifica ese payload como `blocked`: avisa una vez por motivo con “motor parado sin reiniciar” y deja el proceso vivo. No lo confunde con `idle` (parada manual o `auto_start: false`), que sigue sin alerta ni reinicio.
- Tras un reinicio del watchdog, `wait_ready` devuelve `blocked` y tampoco termina el proceso; solo un timeout real se trata como fallo de arranque.
- Si el perfil está corrupto, el notifier del watchdog cae al archivo local `data/alerts.jsonl` con aviso de Windows, porque no puede depender de la configuración que está rota.
- La primera causa se conserva si coinciden varias; `start()` limpia el bloqueo cuando un arranque manual sí completa.


## Timeline

- time: 2026-11-28T23:06:48
  kind: decision
  summary: "Created this page: Watchdog: alertar paradas de arranque sin reiniciar"
  source: "sesión 2026-11-29"
  affects: [watchdog-paradas-arranque]

- time: 2026-11-28T23:06:48
  kind: decision
  summary: El watchdog alerta una vez las paradas de arranque accionables y no reinicia el proceso.
  source: "sesión 2026-11-29"
  affects: [watchdog-paradas-arranque]

- time: 2026-11-28T23:06:49
  kind: decision
  summary: "Implementa startup_block y el estado blocked del watchdog: alerta sin reiniciar y canal local de emergencia."
  source: "sesión 2026-11-29"
  affects: [watchdog-paradas-arranque]
