---
id: app-pack-local
title: "Empaquetado local: test, lint, pack y refresco de Downloads"
category: reference
status: active
tags: [electron, pack, despliegue]
created: "2026-11-27T16:08:22"
updated: "2026-11-27T16:08:22"
---

<!-- compiled_truth -->
Any changes that affect the application (main.js, preload.js, src/**, renderer/**, assets/**, package.json) end up refreshing the unpacked copy in `%USERPROFILE%\Downloads\ezuryseth`.

Mandatory sequence: `npm test`, `npm run lint`, `npm run pack`. `pack` ends up executing `scripts/publish-local.js`, which copies the build, verifies the hash of the copied executable and runs the package smoke test; If something fails, it keeps the previous copy. `npm run publish:local` only rebuilds without rebuilding.

It is an unsigned local copy. No releases, installers are created, nor are the versions uploaded unless the user requests it.


## Timeline

- time: 2026-11-27T16:08:22
  kind: decision
  summary: "Created this page: Empaquetado local: test, lint, pack y refresco de Downloads"
  source: created via brain create-page
  affects: [app-pack-local]

- time: 2026-11-27T16:08:22
  kind: decision
  summary: Documenta el flujo obligatorio de empaquetado
  source: brain update-truth
  affects: [app-pack-local]
