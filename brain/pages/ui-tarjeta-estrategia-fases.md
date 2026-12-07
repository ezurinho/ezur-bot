---
id: ui-card-strategy-phases
title: "Strategy card: published phases and metrics only"
category: decision
status: active
tags: [ui, strategy, card, phases]
created: "2026-11-28T15:19:00"
updated: "2026-11-28T16:09:34"
---

<!-- compiled_truth -->
The `StrategyStatusCard` card is powered by `snapshot.strategy` for the phases and metrics, and by `promotion`/`risk.edge` only for the validation chip.

- **Phases:** one row for each `strategy.phases`, in the published order. Use `phase.label` as the title, `phase.detail` as the text, and `phase.status` for the icon/tone. There are no fixed steps, fixed phase keys or hardcoded titles.
- **Missing:** `phase.missing` is an optional string that writes the strategy: the missing condition for that phase to advance. The card shows it as `Falta: …` below the detail and does not deduct it from indicators, metrics or status. If the field is missing or empty, it is not rendered. The plugin decides the text and can include its own parameters (the reference publishes `cruce SMA7/SMA21` with the live profile, not a fixed value from the frontend).
- **Age:** `phase.age_bars` are the candles of the signal timeframe since the last state change; `phase.changes` is the total number of transitions. The card shows them under the detail (`N velas en espera · sin cambios`, `cumplido hace N velas · 1 cambio`). They are not calculated in React: the backend looks at them on every evaluation, because `phase.ts` is the current candle and subtracting it on the frontend would give zero. `phase.since` is published but not rendered.
- **History:** the last 3 `phase.history` transitions (the backend saves up to 5) as a state sequence; It only appears if there is more than one event. `changes` and `history` are additive and optional in the contract: an old snapshot continues rendering without them.
- **Time:** a single `<time>` mark on the header, taken from the most recent `phase.ts`. The time is not repeated in each row.
- **Badge:** the tone comes from `status` of the motor and the state of the phases: `error` → red, `paused` → amber, phase failed or `strategy.rejection` → amber, all fulfilled or `strategy.signal` → green, rest → neutral. Text continues to come out of `status`/`strategy.state_label`.
- **Indicators:** in the advanced view shows all `strategy.metrics` entries with `label`, `value`, `format`, `unit` and `tone`. The backend `tone` colors the value (`tone-good`, `tone-warn`, `tone-bad`); It is not filtered or trimmed.
- **Validation:** compact chip summarizing `promotion` and `risk.edge` (edge ​​below cost, promotion rejected/reduced, approved or unmeasured). If the promotion is eligible, link to `#promotion`; It is not a trace step nor does it duplicate the `PromotionCard` breakdown.
- **Notice:** only appears if `strategy.rejection` exists, translated with `plainReason`.
- **Off the card:** the session, data, risk and execution steps. They belong to trace (`buildReasoning` / `Reasoning` / `DecisionNetwork`); the chip only reads `risk.edge` as a gate, it does not repeat the risk step.
- **Lock:** there is no boolean `stuck` nor an invented threshold. The profile does not declare one; Age, changes, history and missingness are the evidence for the operator to distinguish a normal wait from a phase that stopped moving.

The new backend is `server/phase_history.py` (`PhaseTracker`, `PhaseEvent`, `PhaseView`, `MAX_HISTORY=5`). `server/snapshot.py` enriches each phase; `server/engine.py` observes warmup and normal evaluation and restarts the tracker when changing strategy, feed, timeframe, replay or when starting a new task. The tracker is in memory: an engine restart resets age and history; it is not persisted between reboots.

`missing` is additive and optional: `server/strategy/base.py` declares it in `Phase`, `server/schemas.py` in `PhaseModel`, and `server/snapshot.py` copies it. The reference strategy publishes it only in the Firing phase when there is no crossover; With a signal there is no shortage. Other strategies can skip it or post their own condition without touching the frontend.

If the strategy is changed (for example, reference to Donchian), the card must show its real phases (`warmup`, `range`, `trigger`...) without touching the component.

Tests: `tests/test_phase_history.py` covers the tracker; `tests/test_snapshot_contract.py` covers age, history and the optional `missing`; `tests/test_engine.py` covers integration up to snapshot; `tests/test_reference_strategy.py` covers the reference posting the crossover and skipping it when there is a signal; `frontend/src/__tests__/strategy-status.test.ts` covers the model; `frontend/src/__tests__/strategy-status-card.test.tsx` covers age, history, missing, chip, metric tone and a single `<time>`.


## Timeline

- time: 2026-11-28T15:19:00
  kind: decision
  summary: "Created this page: Strategy card - published phases and metrics only"
  source: "user request, 2026-11-28"
  affects: [ui-card-strategy-phases]

- time: 2026-11-28T15:19:00
  kind: decision
  summary: "The card is powered only by strategy.phases and strategy.metrics; no hardcoded steps or indicators"
  source: "user request, 2026-11-28"
  affects: [ui-card-strategy-phases]

- time: 2026-11-28T15:39:46
  kind: decision
  summary: "The card adds validation chip, badge in phases and a single evaluation hour"
  source: "implementation of the first cut, 2026-11-28"
  affects: [ui-card-strategy-phases]

- time: 2026-11-28T15:39:46
  kind: decision
  summary: "Adds validation chip, badge tone/metrics and a single evaluation hour"
  source: "user request, 2026-11-28"
  affects: [ui-card-strategy-phases]

- time: 2026-11-28T15:58:50
  kind: decision
  summary: "The card adds age and phase history measured by the backend, without inventing a latch threshold"
  source: "user request, 2026-11-28"
  affects: [ui-card-strategy-phases]

- time: 2026-11-28T16:09:34
  kind: decision
  summary: "The card shows the missing phase published by the strategy, without deducting it in React"
  source: "user request, 2026-11-28"
  affects: [ui-card-strategy-phases]
