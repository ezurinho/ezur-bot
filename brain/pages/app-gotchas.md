---
id: app-gotchas
title: "App gotchas: locked folder, smoke, grill and updates feed"
category: reference
status: active
tags: [electron, gotchas, pack, updates]
created: "2026-11-27T16:19:28"
updated: "2026-11-27T16:19:28"
---

<!-- compiled_truth -->
- If Ezuryseth is open, `publish-local.js` cannot replace `Downloads/ezuryseth`: retry the rename and, if it is still blocked, fail with "Close Ezuryseth if it is running" and leave the previous copy intact. There is no need to delete the folder by hand.
- `FPSBOOSTER_SKIP_LOCAL_SMOKE=1` skips the package smoke test. It is an emergency exit, not a way to cover a failing smoke.
- `--smoke-test` skips the single instance lock on purpose: during smoke two processes can coexist.
- `src/device-guard.vbs` is in `asarUnpack`: if it is moved or renamed, it is no longer left out of the grid and the packaged app cannot find it.
- The update feed requires HTTPS (HTTP only on localhost, 127.0.0.1 or ::1), no query or hash, and must point to a directory, never `latest.yml`.
- The root of the workspace is not a git repo: only `AGENTS.md` and `CLAUDE.md` are whitelisted there, so the app code has no history. See also [[brain-installer-gotcha]].


## Timeline

- time: 2026-11-27T16:19:28
  kind: decision
  summary: "Created this page: App gotchas: locked folder, smoke, grill and updates feed"
  source: created via brain create-page
  affects: [app-gotchas]

- time: 2026-11-27T16:19:28
  kind: decision
  summary: Gather bugs that are not obvious by reading the code
  source: brain update-truth
  affects: [app-gotchas]
