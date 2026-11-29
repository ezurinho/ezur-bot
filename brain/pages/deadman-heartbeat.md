---
id: deadman-heartbeat
title: Latido dead-man externo desde el watchdog
category: decision
status: active
tags: [alertas, deadman, watchdog, monitor]
created: "2026-11-28T22:43:51"
updated: "2026-11-28T22:43:52"
---

<!-- compiled_truth -->
- El latido lo envía **el watchdog**, no el servidor: si se cae el equipo, la red o el propio vigilante, dejan de llegar pings y el servicio externo alerta. Una caída solo del servidor sigue cubierta por `/api/ready` y las alertas del watchdog; el dead-man cubre el silencio total.
- Configuración: `alerts.deadman_url` en el perfil que opera, `alerts.deadman_interval_s` (60 s por defecto, mínimo 5 s). `EZUR_DEADMAN_URL` y `EZUR_DEADMAN_INTERVAL_S` tienen prioridad para pruebas manuales. Sin URL no hay tráfico; es independiente de `alerts.enabled`.
- La URL lleva un token: no se registra en logs ni se publica en el snapshot (`server/snapshot.py` la enmascara). El error de una petición se registra sin URL.
- Implementación en `server/deadman.py`: hilo daemon, primer GET inmediato, uno por intervalo, cualquier `2xx` válido; un fallo no se reintenta en bucle y no bloquea al watchdog. El primer fallo y la recuperación quedan en `data/watchdog.log`.
- El keepalive del watchdog corre cada 5 min: la gracia del dead-man debe ser mayor, 10 min recomendado, para no alertar mientras se relanza el vigilante. Cambiar la configuración exige reiniciar el watchdog.
- Verificación 2026-11-29: tests focalizados de dead-man, watchdog, configuración y snapshot en verde; `ruff` de los archivos tocados limpio. La suite completa tiene un fallo y un aviso de lint ajenos (perfil vivo y `test_replay_barrier.py`). La URL real queda pendiente de configurar; no se inventó una cuenta externa.


## Timeline

- time: 2026-11-28T22:43:51
  kind: decision
  summary: "Created this page: Latido dead-man externo desde el watchdog"
  source: "sesión 2026-11-29"
  affects: [deadman-heartbeat]

- time: 2026-11-28T22:43:52
  kind: decision
  summary: "El watchdog envía un GET periódico a una URL dead-man externa, independiente de alerts.enabled y del webhook, para que la caída total del equipo o de la red no quede silenciosa."
  source: "sesión 2026-11-29"
  affects: [deadman-heartbeat]
