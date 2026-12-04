---
id: ui-tarjeta-estrategia-fases
title: "Tarjeta de estrategia: solo fases y métricas publicadas"
category: decision
status: active
tags: [ui, estrategia, tarjeta, fases]
created: "2026-11-28T15:19:00"
updated: "2026-11-28T16:09:34"
---

<!-- compiled_truth -->
La tarjeta `StrategyStatusCard` se alimenta de `snapshot.strategy` para las fases y métricas, y de `promotion`/`risk.edge` solo para el chip de validación.

- **Fases:** una fila por cada `strategy.phases`, en el orden publicado. Usa `phase.label` como título, `phase.detail` como texto y `phase.status` para el icono/tono. No hay pasos fijos, claves de fase fijas ni títulos hardcodeados.
- **Faltante:** `phase.missing` es un string opcional que redacta la estrategia: la condición que falta para que esa fase avance. La tarjeta lo muestra como `Falta: …` debajo del detalle y no lo deduce de indicadores, métricas ni del estado. Si el campo falta o está vacío, no se renderiza. El plugin decide el texto y puede incluir sus propios parámetros (la referencia publica `cruce SMA7/SMA21` con el perfil vivo, no un valor fijo del frontend).
- **Edad:** `phase.age_bars` son las velas del timeframe de señal desde el último cambio de estado; `phase.changes` es el total de transiciones. La tarjeta las muestra bajo el detalle (`N velas en espera · sin cambios`, `cumplido hace N velas · 1 cambio`). No se calculan en React: el backend las observa en cada evaluación, porque `phase.ts` es la vela actual y restarla en el frontend daría cero. `phase.since` se publica pero no se renderiza.
- **Historial:** las últimas 3 transiciones de `phase.history` (el backend guarda hasta 5) como secuencia de estados; solo aparece si hay más de un evento. `changes` y `history` son aditivos y opcionales en el contrato: un snapshot viejo sigue renderizando sin ellos.
- **Hora:** una sola marca `<time>` en la cabecera, tomada de la `phase.ts` más reciente. No se repite la hora en cada fila.
- **Badge:** el tono sale de `status` del motor y del estado de las fases: `error` → rojo, `paused` → ámbar, fase fallida o `strategy.rejection` → ámbar, todas cumplidas o `strategy.signal` → verde, resto → neutro. El texto sigue saliendo de `status`/`strategy.state_label`.
- **Indicadores:** en la vista avanzada muestra todas las entradas de `strategy.metrics` con `label`, `value`, `format`, `unit` y `tone`. El `tone` del backend colorea el valor (`tone-good`, `tone-warn`, `tone-bad`); no se filtra ni se recorta.
- **Validación:** chip compacto que resume `promotion` y `risk.edge` (edge por debajo del coste, promoción rechazada/reducida, aprobada o sin medir). Si la promoción es exigible, enlaza a `#promotion`; no es un paso de la traza ni duplica el desglose de `PromotionCard`.
- **Aviso:** solo aparece si existe `strategy.rejection`, traducido con `plainReason`.
- **Fuera de la tarjeta:** los pasos de sesión, datos, riesgo y ejecución. Pertenecen a la traza (`buildReasoning` / `Reasoning` / `DecisionNetwork`); el chip solo lee `risk.edge` como puerta, no repite el paso de riesgo.
- **Trabazón:** no hay un booleano `stuck` ni un umbral inventado. El perfil no declara uno; edad, cambios, historial y faltante son la evidencia para que el operador distinga una espera normal de una fase que dejó de moverse.

El backend nuevo es `server/phase_history.py` (`PhaseTracker`, `PhaseEvent`, `PhaseView`, `MAX_HISTORY=5`). `server/snapshot.py` enriquece cada fase; `server/engine.py` observa en warmup y evaluación normal y reinicia el tracker al cambiar estrategia, feed, timeframe, replay o al arrancar una tarea nueva. El tracker es en memoria: un reinicio del motor reinicia edad e historial; no se persiste entre reinicios.

`missing` es aditivo y opcional: `server/strategy/base.py` lo declara en `Phase`, `server/schemas.py` en `PhaseModel` y `server/snapshot.py` lo copia. La estrategia de referencia lo publica solo en la fase Disparo cuando no hay cruce; con señal no hay faltante. Otras estrategias pueden omitirlo o publicar su propia condición sin tocar el frontend.

Si se cambia de estrategia (por ejemplo de referencia a Donchian), la tarjeta debe mostrar sus fases reales (`warmup`, `range`, `trigger`…) sin tocar el componente.

Tests: `tests/test_phase_history.py` cubre el tracker; `tests/test_snapshot_contract.py` cubre edad, historial y el `missing` opcional; `tests/test_engine.py` cubre la integración hasta el snapshot; `tests/test_reference_strategy.py` cubre que la referencia publique el cruce y lo omita cuando hay señal; `frontend/src/__tests__/strategy-status.test.ts` cubre el modelo; `frontend/src/__tests__/strategy-status-card.test.tsx` cubre edad, historial, faltante, chip, tono de métrica y una sola `<time>`.


## Timeline

- time: 2026-11-28T15:19:00
  kind: decision
  summary: "Created this page: Tarjeta de estrategia: solo fases y métricas publicadas"
  source: "pedido del usuario, 2026-11-28"
  affects: [ui-tarjeta-estrategia-fases]

- time: 2026-11-28T15:19:00
  kind: decision
  summary: "La tarjeta se alimenta solo de strategy.phases y strategy.metrics; sin pasos ni indicadores hardcodeados"
  source: "pedido del usuario, 2026-11-28"
  affects: [ui-tarjeta-estrategia-fases]

- time: 2026-11-28T15:39:46
  kind: decision
  summary: "La tarjeta añade chip de validación, badge por fases y una sola hora de evaluación"
  source: "implementación del primer corte, 2026-11-28"
  affects: [ui-tarjeta-estrategia-fases]

- time: 2026-11-28T15:39:46
  kind: decision
  summary: "Añade chip de validación, tono de badge/métricas y una sola hora de evaluación"
  source: "pedido del usuario, 2026-11-28"
  affects: [ui-tarjeta-estrategia-fases]

- time: 2026-11-28T15:58:50
  kind: decision
  summary: "La tarjeta suma edad e historial de fase medidos por el backend, sin inventar un umbral de trabazón"
  source: "pedido del usuario, 2026-11-28"
  affects: [ui-tarjeta-estrategia-fases]

- time: 2026-11-28T16:09:34
  kind: decision
  summary: "La tarjeta muestra el faltante de fase publicado por la estrategia, sin deducirlo en React"
  source: "pedido del usuario, 2026-11-28"
  affects: [ui-tarjeta-estrategia-fases]
