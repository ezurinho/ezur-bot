---
id: readiness-primera-vela
title: "Readiness requires the first live candle, not the backfill"
category: decision
status: active
tags: [readiness, feed, watchdog, paper]
created: "2026-11-28T22:55:02"
updated: "2026-11-28T22:55:03"
---

<!-- compiled_truth -->
- `/api/ready` is only declared ready with a **live candle** post-boot. The initial backfill feeds indicators, but does not prove that the feed is delivering data.
- `OKXFeed` marks the backfill with `Tick.live=false`; the engine saves `_first_live_bar_ts` only when processing a live tick as the current candle.
- The starting grace is `STARTUP_GRACE_S=120 s`. While running, `/api/ready` returns `503` with `waiting_first_bar`, `startup.in_grace=true` and `startup.remaining_s`; the watchdog does not count it as a fall.
- Once grace has passed without the first candle, the reason is `feed_no_data` and `message` tells how long you waited. The watchdog counts the fault and can restart after three checks.
- After the first candle the normal freshness limit returns: `feed_stale` if the last candle exceeds `FEED_MAX_S` (30 min).
- The watchdog waits for full grace plus 30 s when relaunching (`START_TIMEOUT`), because `wait_ready` distinguishes `starting` from `ready`; a `/api/ready` in grace is not a healthy process.


## Timeline

- time: 2026-11-28T22:55:02
  kind: decision
  summary: "Created this page: Readiness requires the first live candle, not the backfill"
  source: "session 2026-11-29"
  affects: [readiness-primera-vela]

- time: 2026-11-28T22:55:03
  kind: decision
  summary: Readiness requires a live post-boot candle and distinguishes boot grace from dataless feed.
  source: "session 2026-11-29"
  affects: [readiness-primera-vela]

- time: 2026-11-28T22:55:03
  kind: decision
  summary: "Implementa primera vela viva, gracia de 120 s, feed_no_data y tolerancia del watchdog."
  source: "session 2026-11-29"
  affects: [readiness-primera-vela]
