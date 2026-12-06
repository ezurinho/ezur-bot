---
id: repo-attribution
title: "Commits sin atribución a Codebuff"
category: decision
status: active
tags: [git, github, attribution]
created: "2026-11-27T17:18:50"
updated: "2026-11-30T19:47:30"
---

<!-- compiled_truth -->
# Regla

Ningún commit de este proyecto lleva `Co-Authored-By: Codebuff` ni la línea
«Generated with Codebuff». El usuario pidió que ningún repo liste a la
herramienta como contributor y la única vía es que no quede ningún commit suyo
en la rama por defecto. En GitHub tiene que aparecer solo el autor del
repositorio.

# Lo que se hizo (2026-11-27)

- Se reescribió el mensaje de todos los commits en cinco repos: `ezur-bot`,
  `combat-wraith`, `discord-quest-completer`, `motor-ia-estrategias-btc` y
  `ezuryseth-releases`. En los tres restantes (`ezurinho`, `chess-wraith`,
  `nitro-wraith`) no había rastro, así que no se tocaron.
- Los árboles de contenido no cambiaron (mismo hash de tree en la rama por
  defecto antes y después); sólo cambiaron los SHA de commit.
- La protección de `master` en `ezur-bot` (force-push prohibido, admins
  incluidos) se quitó, se hizo el push y se restauró tal cual.
- Backups del historial anterior: `%TEMP%\ezur-rewrite-backups\*.bundle`.

# Alcance historico (2026-12-01)

En esa fecha quedaron limpios la rama por defecto de los 12 repos que existían
entonces, los tags y la API de contributors, que ya no lista la cuenta eliminada.
En `ezur-bot` quedan dos identidades anónimas de máquinas propias, sin cuenta de
GitHub asociada.

# Alcance (2026-12-06)

Se eliminaron los repositorios `ezurinho` y `ezuryseth-releases`; la cuenta
queda con 10 repos. Este documento se conserva como historial de la limpieza de
atribución, no como lista de repositorios activos.

Quedan dos residuos que sólo se quitan reescribiendo historial o con soporte de
GitHub:

- Los commits anteriores al 2026-12-01 conservan la versión vieja de este
  fichero con el nombre de la cuenta.
- `refs/pull/15/head` de `ezur-bot` apunta al árbol anterior. El PR está cerrado
  y fusionado, la rama ya no existe, y el ref no cuenta para el gráfico de
  contributors ni para ninguna rama activa.

# Consecuencias

- Cualquier clon anterior diverge: hay que `fetch` y `reset --hard`.
- Reabrir o fusionar esos PRs reintroduciría la atribución en la rama por
  defecto.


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

- time: 2026-11-30T19:43:59
  kind: decision
  summary: "Corrige la verificación: el ref del PR 15 y los commits anteriores conservan el árbol viejo; el resto de superficies está limpio"
  source: "Auditoría 2026-12-01 (pasada 2)"
  affects: [repo-attribution]

- time: 2026-11-30T19:47:30
  kind: decision
  summary: "Precisa la API de contributors: la cuenta eliminada no aparece, aunque ezur-bot conserva identidades anónimas de máquinas propias"
  source: "Auditoría 2026-12-01 (pasada 3)"
  affects: [repo-attribution]
