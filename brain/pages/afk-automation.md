---
id: afk-automation
title: "AFK en paper: keepalive, watchdog y research finito"
category: decision
status: active
tags: [afk, automation, watchdog, paper]
created: "2026-11-28T01:10:55"
updated: "2026-11-28T01:11:26"
---

<!-- compiled_truth -->
- AFK means **unattended paper**. `live_enabled` remains at `false`; "no stop" does not authorize LIVE, promotion or skipping a deliberate stop.
- The operation uses three tasks: `ezur-paper` (after login, 30 s), `ezur-watchdog` (60 s), and `ezur-watchdog-keepalive` (every 5 min). The third relaunches the watchman if he died; Its lock exits the simultaneous copies.
- `scripts/tarea_programada.ps1` uses the Task Scheduler cmdlets, not the old `/TR` option: This repo path exceeds the 261 character limit. Don't go back to the old option for these tasks.
- AFK research is finite: `server.research --loop` ends when there are no specs left; three failures in a row stop the loop. There are no variants regenerated or `--force` used to keep it busy, and there is no LLM within the loop.
- Hard stops: LIVE active, `equity_mismatch`, broken ledger, duplicates/phantom position, feed stale >15 min, repeated restarts or disk full. The watchdog restarts the process, it does not fix the provider.
- The tasks are for the current user and require a logged in. Booting without login requires a Windows service with credentials; It is not simulated from the skill.
- Evidence from 2026-11-28: the three tasks were recorded, `/api/ready` responded to `ready: true` and `data/watchdog.log` recorded the start of the watchman.


## Timeline

- time: 2026-11-28T01:10:55
  kind: decision
  summary: "Created this page: AFK en paper: keepalive, watchdog y research finito"
  source: "Session 2026-11-28: full automation/AFK without LIVE"
  affects: [afk-automation]

- time: 2026-11-28T01:11:26
  kind: decision
  summary: "Fixed AFK in paper: three tasks, watchdog keepalive, finite research and hard stops; no LIVE"
  source: "Session 2026-11-28; /api/ready ready and tasks registered"
  affects: [afk-automation]
