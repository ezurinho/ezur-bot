---
id: ui-capa-terminal
title: "Terminal type flat interface: no glow, no glass, no hero"
category: decision
status: active
tags: [frontend, diseno, css]
created: "2026-11-27T16:08:22"
updated: "2026-11-27T16:08:22"
---

<!-- compiled_truth -->
The interface is flattened with a layer at the end of `frontend/src/styles.css`; no components were rewritten.

Rules: a panel is a rectangle with a 1 px hairline and a 2 px radius, without shadows or `backdrop-filter`; a single dull accent for the interactive and green/red reserved for the result; figures in tabular monospace; no radial washes, background grids, animated glow borders, or decorative orbs; the status panel is a phrase, not a landing headline; cards are not numbered 02/01/03.

The new palette is bounded to `:root:is([data-theme="wraith"], :not([data-theme]))`. Without that limitation, the final `:root` steps on the `[data-theme]` blocks and the theme selector shows samples that are no longer applicable.


## Timeline

- time: 2026-11-27T16:08:22
  kind: decision
  summary: "Created this page: Flat terminal-type interface: no glow, no glass, no hero"
  source: created via brain create-page
  affects: [ui-capa-terminal]

- time: 2026-11-27T16:08:22
  kind: decision
  summary: Fix visual rules that removed the generated skin
  source: brain update-truth
  affects: [ui-capa-terminal]
