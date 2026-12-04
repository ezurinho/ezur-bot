---
id: alerts-canal-local
title: "Alertas locales: archivo JSONL y aviso de Windows"
category: decision
status: active
tags: [alertas, notifier, paper, okx]
created: "2026-11-28T20:43:24"
updated: "2026-11-28T23:18:19"
---

<!-- compiled_truth -->
- Con alertas activas, el archivo local `data/alerts.jsonl` recibe siempre una línea JSON y, en Windows, un globo lanzado con PowerShell. No usa servicio externo ni credenciales.
- Si hay `alerts.webhook_url` (o `EZUR_ALERT_WEBHOOK_URL`) y el canal es `auto` o `webhook`, la misma alerta se POSTea además. `channel=file` suprime solo el webhook; el archivo local sigue.
- La entrega dual es independiente: un webhook caído no impide escribir el archivo y un archivo que falla no impide el webhook. `/api/alerts` expone `channel=dual`, `local_configured`, `url_configured`, `sent` (una vez si llegó al menos a un canal) y `local_failed`/`webhook_failed` para distinguir entregas parciales.
- El globo es best-effort: si Windows lo bloquea, la línea JSONL es la entrega válida.
- El perfil `okx` quedó con `alerts.enabled=true`, `channel=auto`, sin URL; el archivo es `data/alerts.jsonl`.
- Un backfill que cruza la medianoche puede procesar una vela vieja después de una nueva. El resumen diario solo se envía si la sesión anterior cerró antes de que abra la nueva; sin esa guarda, cada reinicio resumía la sesión en curso y la marcaba como enviada.
- El resumen se marca en `kv` como `daily_summary:<session_id>`; si se borra esa clave, el próximo cambio de sesión puede reenviarlo.
- Si el motor estaba detenido en el cambio de sesión, `last_session` conserva la ventana completa de la última sesión y `_catch_up_daily_summary` envía su resumen al arrancar. La marca `daily_summary:<id>` lo hace idempotente; `_summaries_from` evita que el backfill resuma sesiones anteriores al arranque. Las bases viejas se migran desde `session_id`.
- El watchdog construye el mismo notifier desde `profiles/okx/config.json` y resuelve `alerts.file_path` relativo a la raíz del proyecto. Avisa con categoría `system` y `force=True` en el primer fallo de `/api/ready`, el reinicio, la recuperación, el fallo tras el reinicio y el posible crash loop.
- El motor avisa las transiciones del feed con categoría `feed`: `degraded` y `stale` una vez por cambio, y la vuelta a `ok` solo si antes se avisó del problema. `_last_feed_quality` evita repetir el mismo estado y `_feed_alerted_quality` impide que una línea base degradada al arrancar genere un falso aviso de recuperación.
- Los avisos de feed y watchdog no dependen de `min_level`; el archivo local sigue siendo la entrega durable aunque el globo o el webhook fallen.
- La deduplicación por `dedupe_window_s` sigue para el resto de categorías, pero `system` y `feed` están exentos: una transición con el mismo texto tras una recuperación es un evento nuevo y no se silencia.
- En el arranque, un rechazo `stale_data` de una vela anterior a `_run_started_at` se registra como `info` con `startup_backfill=true` y `notify=False`; el bloqueo y el contador se mantienen. Un `stale_data` con una vela posterior al arranque sí avisa como `warn`. Las alertas de feed y watchdog no cambian.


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

- time: 2026-11-28T21:00:46
  kind: decision
  summary: "El resumen diario pendiente se envía al arrancar aunque el motor estuviera detenido en el cambio de sesión."
  source: "sesión 2026-11-29"
  affects: [alerts-canal-local]

- time: 2026-11-28T21:00:46
  kind: decision
  summary: "Agregado el envío del resumen pendiente al arrancar, con marca persistente y corte para el backfill."
  source: "sesión 2026-11-29"
  affects: [alerts-canal-local]

- time: 2026-11-28T21:19:12
  kind: decision
  summary: "Añade avisos del watchdog y transiciones del feed al mismo canal local."
  source: "sesión 2026-11-29"
  affects: [alerts-canal-local]

- time: 2026-11-28T21:19:12
  kind: decision
  summary: "El watchdog y las transiciones del feed avisan por el canal local; el watchdog usa categoría system y el feed, feed."
  source: "sesión 2026-11-29"
  affects: [alerts-canal-local]

- time: 2026-11-28T21:38:56
  kind: decision
  summary: "La recuperación del feed solo se anuncia si antes se avisó del problema; una línea base degradada al arrancar no genera un falso aviso."
  source: "sesión 2026-11-29"
  affects: [alerts-canal-local]

- time: 2026-11-28T21:38:56
  kind: decision
  summary: "Una línea base degradada al arrancar ya no produce un falso aviso de recuperación; solo se anuncia la vuelta a ok si antes se avisó del problema."
  source: "sesión 2026-11-29"
  affects: [alerts-canal-local]

- time: 2026-11-28T22:03:08
  kind: decision
  summary: "El rechazo stale del backfill de arranque se registra como info y no se envía; el bloqueo y el contador se mantienen, y un stale vivo posterior sí avisa."
  source: "sesión 2026-11-29"
  affects: [alerts-canal-local]

- time: 2026-11-28T23:18:19
  kind: decision
  summary: "El archivo local es la entrega base y el webhook es adicional; system/feed no se deduplican."
  source: "sesión 2026-11-29"
  affects: [alerts-canal-local]

- time: 2026-11-28T23:18:19
  kind: decision
  summary: "La entrega dual escribe siempre el archivo local y añade el webhook cuando está configurado; system/feed quedan exentos de deduplicación para no perder transiciones."
  source: "sesión 2026-11-29"
  affects: [alerts-canal-local]
