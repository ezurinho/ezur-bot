---
id: ui-cerebro-vista-basica
title: "El cerebro de decisión vuelve a la vista básica"
category: decision
status: active
tags: [frontend, basico, brain, decision]
created: "2026-11-28T20:51:07"
updated: "2026-11-30T20:49:07"
---

<!-- compiled_truth -->
- La vista básica vuelve a montar `DecisionNetwork` después de las tres tarjetas y antes de «Últimos cierres». Se había quitado durante la simplificación y el usuario lo reclamó.
- El cerebro usa la misma traza determinista que la vista avanzada (`buildReasoning`): no añade datos, métricas ni cálculos nuevos.
- El componente importa `neural-graph.css` y usa `public/brain-lateral.svg`, así que no depende de las otras capas CSS que siguen sin versionar.
- No volver a quitar el cerebro de la vista básica sin un pedido explícito: es una pieza que el usuario quiere ver.


## Timeline

- time: 2026-11-28T20:51:07
  kind: decision
  summary: "Created this page: El cerebro de decisión vuelve a la vista básica"
  source: "Petición del usuario: extrañaba el brain en el modo simple"
  affects: [ui-cerebro-vista-basica]

- time: 2026-11-28T20:51:07
  kind: decision
  summary: Rewrote compiled_truth to the new best understanding
  source: "Petición del usuario: extrañaba el brain en el modo simple"
  affects: [ui-cerebro-vista-basica]

- time: 2026-11-30T20:49:07
  kind: decision
  summary: "Se quitó el estado ready de la red de decisión: StepStatus no lo define y el motor nunca lo emite, así que el build de TypeScript llevaba roto."
  source: Aviso del job frontend en CI
  affects: [ui-cerebro-vista-basica]
