---
id: app-scripts
title: Mapa de scripts npm y que hace cada uno
category: reference
status: active
tags: [electron, npm, scripts, build]
created: "2026-11-27T16:19:27"
updated: "2026-11-27T16:19:28"
---

<!-- compiled_truth -->
- `start`: `electron .`. `smoke`: `electron . --smoke-test`, which loads the window and exits with code 0 after 1.5 s of `did-finish-load`.
- `test`: `node --test` over 16 `test/` files. `lint`: `eslint .`. `check`: both.
- `icon`: `scripts/make-icon.js` genera `assets/icon.png` e `icon.ico`.
- `pack`: `npm run icon`, then `electron-builder --dir`, then `scripts/publish-local.js`. The reason for the refresh to Downloads is in [[app-pack-local]].
- `dist`, `dist:nsis`, `dist:portable`: builds de Windows. `predist*` corre `npm test` y `postdist*` corre `publish-local`.
- `dist:release`: `scripts/release.js` (with `predist:release` = tests). `release:check`, `verify:signature` and `verify:release` inspect unpublished.
- `test:e2e`: `test/e2e-packaged.test.js` contra el paquete. `release:local` = `dist` + e2e.
- `serve-updates`: `scripts/serve-updates.js` levanta un feed local para probar `electron-updater`.

`electron-builder` writes to `dist/`, with `asar: true` and `npmRebuild: false`. `build.files` is an explicit list (main.js, preload.js, src, renderer, icons, LICENSE, SECURITY.md, PRIVACY.md, package.json): what is not there does not travel in the package.


## Timeline

- time: 2026-11-27T16:19:27
  kind: decision
  summary: "Created this page: Mapa de scripts npm y que hace cada uno"
  source: created via brain create-page
  affects: [app-scripts]

- time: 2026-11-27T16:19:28
  kind: decision
  summary: Collect script map and package whitelist
  source: brain update-truth
  affects: [app-scripts]
