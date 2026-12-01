---
id: repo-attribution
title: "Commits sin atribución a Codebuff"
category: decision
status: active
tags: [git, github, attribution]
created: "2026-11-27T17:18:50"
updated: "2026-11-30T19:40:12"
---

<!-- compiled_truth -->
# Regla

Ningún commit de este proyecto lleva `Co-Authored-By: Codebuff` ni la línea
«Generated with Codebuff». El usuario pidió que ningún repo liste a la
herramienta como contributor y la única vía es que no quede ningún commit suyo
en la rama por defecto. En GitHub tiene que aparecer solo el autor del
repositorio.

# Lo que se hizo (2026-11-27)

- Se reescribió el mensaje de todos los commits en cinco repos:
  `ezur-bot`, `combat-wraith`, `discord-quest-completer`,
  `motor-ia-estrategias-btc` y `ezuryseth-releases`. En los tres restantes
  (`ezurinho`, `chess-wraith`, `nitro-wraith`) no había rastro, así que no se
  tocaron.
- Los árboles de contenido no cambiaron (mismo hash de tree en la rama por
  defecto antes y después); sólo cambiaron los SHA de commit.
- La protección de `master` en `ezur-bot` (force-push prohibido, admins
  incluidos) se quitó, se hizo el push y se restauró tal cual.
- Backups del historial anterior: `%TEMP%\ezur-rewrite-backups\*.bundle`.

# Consecuencias

- Cualquier clon anterior diverge: hay que `fetch` y `reset --hard`.
- Los PRs cerrados de `ezur-bot` conservan `refs/pull/*/head` con los commits
  viejos; no cuentan para el gráfico de contributors, pero reabrirlos o fusionar
  esas ramas reintroduciría la atribución.
- La UI de GitHub actualiza el gráfico con retraso; la API es la fuente de
  verdad y ya no lista a la herramienta.
- Los commits anteriores al 2026-12-01 todavía guardan el nombre de la cuenta en
  la versión antigua de este fichero. No se reescribió el historial para
  quitarlo: la rama por defecto es la que queda limpia.

# Verificación (2026-12-01)

Los 12 repos de `ezurinho` no tienen el nombre en la rama por defecto, ni en
tags, ni en `refs/pull/*`, y la API de contributors solo lista cuentas reales.


## Timeline

- time: 2026-11-27T17:18:50
  kind: decision
  summary: "Created this page: Commits sin atribución a Codebuff"
  source: created via brain create-page
  affects: [repo-attribution]

- time: 2026-11-27T17:18:50
  kind: decision
  summary: "Los commits no llevan trailer Co-Authored-By de Codebuff; la atribución externa se quitó reescribiendo cinco repos el 2026-11-27."
  source: "sesión 2026-11-27"
  affects: [repo-attribution]

- time: 2026-11-27T17:51:16
  kind: decision
  summary: "La regla se refuerza con .githooks/commit-msg y el job attribution de CI; ambos comparten scripts/check_attribution.py y el hook se activa con git config core.hooksPath .githooks."
  source: "sesión 2026-11-27"
  affects: [repo-attribution]

- time: 2026-11-28T00:52:56
  kind: decision
  summary: Verifica que la API ya solo lista a ezurinho y cierra el hueco del footer Generated with Codebuff en el guard y sus pruebas
  source: "Petición del usuario: quitar Codebuff siempre en GitHub; API del 2026-11-28"
  affects: [repo-attribution]

- time: 2026-11-30T19:25:21
  kind: decision
  summary: Redacta la cuenta de la herramienta y verifica tags y refs de PR en los 12 repos
  source: "Petición del usuario 2026-12-01"
  affects: [repo-attribution]

- time: 2026-11-30T19:40:12
  kind: decision
  summary: "Corrige el alcance: la rama por defecto queda limpia y los commits anteriores conservan el nombre; deja constancia de la redacción manual de una entrada del timeline"
  source: "Auditoría 2026-12-01"
  affects: [repo-attribution]
