---
id: alerts-canal-local
title: "Local Alerts: JSONL File and Windows Notice"
category: decision
status: active
tags: [alertas, notifier, paper, okx]
created: "2026-11-28T20:43:24"
updated: "2026-11-28T23:18:19"
---

<!-- compiled_truth -->
- With active alerts, the local `data/alerts.jsonl` file always receives a JSON line and, on Windows, a balloon launched with PowerShell. Does not use external service or credentials.
- If there is `alerts.webhook_url` (or `EZUR_ALERT_WEBHOOK_URL`) and the channel is `auto` or `webhook`, the same alert is also POSTED. `channel=file` suppresses only the webhook; the local file follows.
- Dual delivery is independent: a failed webhook does not prevent the file from being written, and a failed file does not prevent the webhook. `/api/alerts` exposes `channel=dual`, `local_configured`, `url_configured`, `sent` (once if it reached at least one channel), and `local_failed`/`webhook_failed` to distinguish partial deliveries.
- The balloon is best-effort: if Windows blocks it, the JSONL line is the valid delivery.
- Profile `okx` was left with `alerts.enabled=true`, `channel=auto`, without URL; the file is `data/alerts.jsonl`.
- A backfill that crosses midnight can process an old candle after a new one. The daily summary is only sent if the previous session closed before the new one opens; without that save, each reboot resumed the current session and marked it as sent.
- The summary is marked in `kv` as `daily_summary:<session_id>`; if that key is deleted, the next session change may resend it.
- If the engine was stopped at the session change, `last_session` keeps the entire window of the last session and `_catch_up_daily_summary` sends its summary when starting. The `daily_summary:<id>` marking makes it idempotent; `_summaries_from` prevents the backfill from resuming pre-boot sessions. Old databases are migrated from `session_id`.
- The watchdog builds the same notifier from `profiles/okx/config.json` and resolves `alerts.file_path` relative to the project root. Warns with category `system` and `force=True` on the first failure of `/api/ready`, the restart, the recovery, the failure after the restart and the possible crash loop.
- The engine warns the transitions of the feed with category `feed`: `degraded` and `stale` once per change, and the return to `ok` only if the problem was previously reported. `_last_feed_quality` prevents repeating the same state and `_feed_alerted_quality` prevents a degraded baseline at boot from generating a false recovery warning.
- Feed and watchdog notifications do not depend on `min_level`; The local file remains durable delivery even if the balloon or webhook fails.
- Deduplication by `dedupe_window_s` continues for the rest of the categories, but `system` and `feed` are exempt: a transition with the same text after a recovery is a new event and is not silenced.
- At startup, a `stale_data` rejection of a candle prior to `_run_started_at` is recorded as `info` with `startup_backfill=true` and `notify=False`; The lock and counter are maintained. A `stale_data` with a post-start candle does warn as `warn`. Feed and watchdog alerts do not change.


## Timeline

- time: 2026-11-28T20:43:24
  kind: decision
  summary: "Created this page: Local Alerts: JSONL File and Windows Notice"
  source: "session 2026-11-29"
  affects: [alerts-canal-local]

- time: 2026-11-28T20:43:24
  kind: decision
  summary: Rewrote compiled_truth to the new best understanding
  source: "session 2026-11-29"
  affects: [alerts-canal-local]

- time: 2026-11-28T21:00:46
  kind: decision
  summary: "The pending daily summary is sent at startup even if the engine was stopped at the session change."
  source: "session 2026-11-29"
  affects: [alerts-canal-local]

- time: 2026-11-28T21:00:46
  kind: decision
  summary: "Added sending of the pending summary at startup, with persistent marking and cutoff for backfill."
  source: "session 2026-11-29"
  affects: [alerts-canal-local]

- time: 2026-11-28T21:19:12
  kind: decision
  summary: "Adds watchdog notices and feed transitions to the same local channel."
  source: "session 2026-11-29"
  affects: [alerts-canal-local]

- time: 2026-11-28T21:19:12
  kind: decision
  summary: "The watchdog and feed transitions report on the local channel; the watchdog uses system category and the feed, feed."
  source: "session 2026-11-29"
  affects: [alerts-canal-local]

- time: 2026-11-28T21:38:56
  kind: decision
  summary: "Feed recovery is only announced if the problem was previously reported; a degraded baseline at startup does not generate a false warning."
  source: "session 2026-11-29"
  affects: [alerts-canal-local]

- time: 2026-11-28T21:38:56
  kind: decision
  summary: "A degraded baseline at boot no longer produces a false recovery warning; a return to ok is only announced if the problem was previously reported."
  source: "session 2026-11-29"
  affects: [alerts-canal-local]

- time: 2026-11-28T22:03:08
  kind: decision
  summary: "The stale rejection of the boot backfill is logged as info and is not sent; the lock and counter are held, and a subsequent live stale does warn."
  source: "session 2026-11-29"
  affects: [alerts-canal-local]

- time: 2026-11-28T23:18:19
  kind: decision
  summary: "The local file is the base feed and the webhook is additional; system/feed are not deduplicated."
  source: "session 2026-11-29"
  affects: [alerts-canal-local]

- time: 2026-11-28T23:18:19
  kind: decision
  summary: "Dual feed always writes the local file and adds the webhook when configured; system/feed are exempt from deduplication to avoid losing transitions."
  source: "session 2026-11-29"
  affects: [alerts-canal-local]
