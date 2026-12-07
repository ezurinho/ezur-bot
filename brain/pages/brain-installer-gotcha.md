---
id: brain-installer-gotcha
title: "El instalador de brain.md sobrescribe package.json, LICENSE y README"
category: reference
status: active
tags: [brain, instalacion, gotcha]
created: "2026-11-27T16:08:22"
updated: "2026-11-27T16:08:23"
---

<!-- compiled_truth -->
`brain-install.js` writes its MANIFEST to the project root, and includes its own `package.json`, `LICENSE`, and `README.md`. Running it directly on an existing repo replaces them.

Safe procedure: run it in a temporary directory and copy only `BRAIN.md`, `bin/`, `brain/` and `skills/`. Then check that the `build.files` of the project does not include those routes.


## Timeline

- time: 2026-11-27T16:08:22
  kind: decision
  summary: "Created this page: El instalador de brain.md sobrescribe package.json, LICENSE y README"
  source: created via brain create-page
  affects: [brain-installer-gotcha]

- time: 2026-11-27T16:08:23
  kind: decision
  summary: "Notice about installing the toolkit"
  source: brain update-truth
  affects: [brain-installer-gotcha]
