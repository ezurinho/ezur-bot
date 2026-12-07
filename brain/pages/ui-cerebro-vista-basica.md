---
id: ui-cerebro-vista-basica
title: "The decision brain returns to basic view"
category: decision
status: active
tags: [frontend, basico, brain, decision]
created: "2026-11-28T20:51:07"
updated: "2026-11-30T20:49:07"
---

<!-- compiled_truth -->
- The basic view remounts `DecisionNetwork` after the three cards and before "Last Closings". It had been removed during streamlining and was claimed by the user.
- The brain uses the same deterministic trace as the advanced view (`buildReasoning`): it does not add new data, metrics or calculations.
- The component imports `neural-graph.css` and uses `public/brain-lateral.svg`, so it does not depend on the other CSS layers that remain unversioned.
- Do not remove the brain from the basic view again without an explicit request: it is a piece that the user wants to see.


## Timeline

- time: 2026-11-28T20:51:07
  kind: decision
  summary: "Created this page: The decision brain returns to the basic view"
  source: "User request: I missed the brain in simple mode"
  affects: [ui-cerebro-vista-basica]

- time: 2026-11-28T20:51:07
  kind: decision
  summary: Rewrote compiled_truth to the new best understanding
  source: "User request: I missed the brain in simple mode"
  affects: [ui-cerebro-vista-basica]

- time: 2026-11-30T20:49:07
  kind: decision
  summary: "The ready state was removed from the decision network: StepStatus does not define it and the engine never outputs it, so the TypeScript build was broken."
  source: Frontend job notice in CI
  affects: [ui-cerebro-vista-basica]
