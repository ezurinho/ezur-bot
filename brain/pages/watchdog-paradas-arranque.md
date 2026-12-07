---
id: watchdog-paradas-arranque
title: "Watchdog: alertar paradas de arranque sin reiniciar"
category: decision
status: active
tags: [watchdog, arranque, alertas, paper]
created: "2026-11-28T23:06:48"
updated: "2026-11-28T23:06:49"
---

<!-- compiled_truth -->
- The motor exposes `startup_block` with `code` and `message` when the autostart does not leave it operational. Codes: `config_invalid`, `equity_mismatch`, `promotion_blocked` and `auto_start_failed`.
- `/api/ready` adds `startup_block` and the reason `startup_blocked`; The message has the legible motif.
- The watchdog classifies this payload as `blocked`: it warns once for a reason with “engine stopped without restarting” and leaves the process alive. Do not confuse it with `idle` (manual stop or `auto_start: false`), which continues without alert or reset.
- After a watchdog reset, `wait_ready` returns `blocked` and does not terminate the process either; only an actual timeout is treated as a boot failure.
- If the profile is corrupt, the watchdog notifier drops to the local file `data/alerts.jsonl` with Windows warning, because it cannot depend on the configuration that is broken.
- The first cause is preserved if several coincide; `start()` clears the lock when a manual start does complete.


## Timeline

- time: 2026-11-28T23:06:48
  kind: decision
  summary: "Created this page: Watchdog: alertar paradas de arranque sin reiniciar"
  source: "session 2026-11-29"
  affects: [watchdog-paradas-arranque]

- time: 2026-11-28T23:06:48
  kind: decision
  summary: The watchdog alerts actionable startup stops once and does not restart the process.
  source: "session 2026-11-29"
  affects: [watchdog-paradas-arranque]

- time: 2026-11-28T23:06:49
  kind: decision
  summary: "Implements startup_block and blocked watchdog state: alert without reboot and local emergency channel."
  source: "session 2026-11-29"
  affects: [watchdog-paradas-arranque]
