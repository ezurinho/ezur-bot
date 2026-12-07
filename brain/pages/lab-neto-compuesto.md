---
id: lab-neto-compuesto
title: "Neto del laboratorio: curva diaria compuesta, no suma de patas"
category: decision
status: active
tags: [laboratorio, metricas, funding]
created: "2026-11-27T16:08:22"
updated: "2026-11-27T16:08:22"
---

<!-- compiled_truth -->
The net of a family is the compound daily capital curve: `(1 + daily).prod() - 1`, multiplied by 25,000 USD. The sum of legs (price + funding - costs) serves to attribute where the result comes from, never to account for it.

Figures that set the rule (OOS window 2025-01/2026-11): H5 6,086.46 composite versus 6,029.43 legs; H8 80.17 vs. 80.10; H9 -51.73 vs -51.74; H10 quintile with filter 20,259.96 versus 15,594.43, and k=4 24,589.97 versus 38,870.12.

The difference does not always go in the same direction: in the H10 quintile the composite exceeds the legs and in k=4 it remains far below. Neither figure is "the conservative one"; the composite is the only one that represents what the account would see.


## Timeline

- time: 2026-11-27T16:08:22
  kind: decision
  summary: "Created this page: Neto del laboratorio: curva diaria compuesta, no suma de patas"
  source: created via brain create-page
  affects: [lab-neto-compuesto]

- time: 2026-11-27T16:08:22
  kind: decision
  summary: "Set the laboratory accounting convention"
  source: brain update-truth
  affects: [lab-neto-compuesto]
