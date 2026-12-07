---
id: app-electron-estructura
title: "Estructura de Ezuryseth: proceso principal, preload y modulos de sistema"
category: project
status: active
tags: [electron, arquitectura, seguridad]
created: "2026-11-27T16:19:27"
updated: "2026-11-27T16:19:27"
---

<!-- compiled_truth -->
Ezuryseth is an Electron Windows optimization app. `main.js` (1441 lines) is the main process and records the entire IPC; `preload.js` (81 lines) exposes `window.fps` by contextBridge; `renderer/` is static HTML/CSS/JS without bundler; `src/` are about 30 CommonJS modules with the system logic (optimizer, network, DNS, energy, GPU, services, rollback).

The window is created with `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true` and `spellcheck: false`: the renderer does not have Node, only the `window.fps` methods.

The entire request IPC goes through a single `handle()` that first validates the sender with `isTrustedIpcSender` (the URL must be `file:` pointing exactly to `renderer/index.html`, without query or hash, and from the main frame) and then applies the operation lock if the channel is in `EXCLUSIVE_IPC_OPERATIONS`. The window controls (`window:minimize`, `window:toggle-maximize`, `window:close`) use `ipcMain.on` and repeat the check.

Single instance with `requestSingleInstanceLock()`, except in `--smoke-test`; the second launch focuses the existing window. The state lives in `app.getPath('userData')` with `src/store.js` (JSON, maximum history 12) and migrates from the legacy names `FPS Booster Pro` and `fps-booster-pro`.

Tweaks that touch Windows go through `runWithSnapshotGate`, which guarantees a restore point before applying; the rollback is in `src/windows-rollback.js`.


## Timeline

- time: 2026-11-27T16:19:27
  kind: decision
  summary: "Created this page: Estructura de Ezuryseth: proceso principal, preload y modulos de sistema"
  source: created via brain create-page
  affects: [app-electron-estructura]

- time: 2026-11-27T16:19:27
  kind: decision
  summary: Documents the structure and trust model of the app
  source: brain update-truth
  affects: [app-electron-estructura]
