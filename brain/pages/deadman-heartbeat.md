---
id: deadman-heartbeat
title: External dead-man beat from the watchdog
category: decision
status: active
tags: [alertas, deadman, watchdog, monitor]
created: "2026-11-28T22:43:51"
updated: "2026-11-28T22:43:52"
---

<!-- compiled_truth -->
- The heartbeat is sent by **the watchdog**, not the server: if the equipment, the network or the watchdog itself goes down, pings stop arriving and the external service alerts. A server-only outage is still covered by `/api/ready` and watchdog alerts; the dead-man covers the total silence.
- Configuration: `alerts.deadman_url` in the operating profile, `alerts.deadman_interval_s` (60 s by default, minimum 5 s). `EZUR_DEADMAN_URL` and `EZUR_DEADMAN_INTERVAL_S` have priority for manual testing. Without URL there is no traffic; It is independent of `alerts.enabled`.
- The URL carries a token: it is not recorded in logs or published in the snapshot (`server/snapshot.py` masks it). A request error is logged without a URL.
- Implementation in `server/deadman.py`: daemon thread, first immediate GET, one per interval, any valid `2xx`; A failure is not retried in a loop and does not block the watchdog. The first failure and recovery remain in `data/watchdog.log`.
- The watchdog's keepalive runs every 5 min: the dead-man's grace must be greater, 10 min recommended, so as not to alert while the watchdog is relaunched. Changing the configuration requires restarting the watchdog.
- Verification 2026-11-29: focused dead-man, watchdog, configuration and green snapshot tests; `ruff` of the files touched clean. The entire suite has a bug and a foreign lint warning (live profile and `test_replay_barrier.py`). The actual URL remains to be configured; An external account was not invented.


## Timeline

- time: 2026-11-28T22:43:51
  kind: decision
  summary: "Created this page: External dead-man heartbeat from watchdog"
  source: "session 2026-11-29"
  affects: [deadman-heartbeat]

- time: 2026-11-28T22:43:52
  kind: decision
  summary: "The watchdog sends a periodic GET to an external dead-man URL, independent of alerts.enabled and the webhook, so that the total failure of the computer or network does not remain silent."
  source: "session 2026-11-29"
  affects: [deadman-heartbeat]
