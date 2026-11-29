---
id: readiness-primera-vela
title: "Readiness exige la primera vela viva, no el backfill"
category: decision
status: active
tags: [readiness, feed, watchdog, paper]
created: "2026-11-28T22:55:02"
updated: "2026-11-28T22:55:03"
---

<!-- compiled_truth -->
- `/api/ready` solo se declara listo con una **vela viva** posterior al arranque. El backfill inicial alimenta indicadores, pero no prueba que el feed esté entregando datos.
- `OKXFeed` marca el backfill con `Tick.live=false`; el motor guarda `_first_live_bar_ts` solo cuando procesa un tick vivo como vela actual.
- La gracia de arranque es `STARTUP_GRACE_S=120 s`. Mientras corre, `/api/ready` devuelve `503` con `waiting_first_bar`, `startup.in_grace=true` y `startup.remaining_s`; el watchdog no lo cuenta como caída.
- Pasada la gracia sin primera vela, el motivo es `feed_no_data` y el `message` dice cuánto se esperó. El watchdog cuenta el fallo y puede reiniciar tras tres comprobaciones.
- Tras la primera vela vuelve el límite normal de frescura: `feed_stale` si la última vela supera `FEED_MAX_S` (30 min).
- El watchdog espera la gracia completa más 30 s al relanzar (`START_TIMEOUT`), porque `wait_ready` distingue `starting` de `ready`; un `/api/ready` en gracia no es un proceso sano.


## Timeline

- time: 2026-11-28T22:55:02
  kind: decision
  summary: "Created this page: Readiness exige la primera vela viva, no el backfill"
  source: "sesión 2026-11-29"
  affects: [readiness-primera-vela]

- time: 2026-11-28T22:55:03
  kind: decision
  summary: Readiness exige una vela viva posterior al arranque y distingue gracia de arranque de feed sin datos.
  source: "sesión 2026-11-29"
  affects: [readiness-primera-vela]

- time: 2026-11-28T22:55:03
  kind: decision
  summary: "Implementa primera vela viva, gracia de 120 s, feed_no_data y tolerancia del watchdog."
  source: "sesión 2026-11-29"
  affects: [readiness-primera-vela]
