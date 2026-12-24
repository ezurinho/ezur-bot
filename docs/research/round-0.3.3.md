# Round 0.3.3: engine and trade notices in the UI

Paper research only. No account, no key, no order. No new backtest: the
strategy, the profile and the 2027 coin list stay as in round 0.3.2.

## What the web says about notices and alerts

- Condition against event (mine.proto.aurum.solutions/patterns/banners-and-toasts):
  a banner reports a condition that is true right now, lives anchored in the
  page and ends when the condition ends; a toast reports an event that just
  happened, floats over the page and ends when its timer expires. "Never
  report the same fact twice. If a banner already states the condition, don't
  also toast it."
- Trading UIs (hedgeui.com/blog/connection-status-loading-states-trading-ui,
  hedgeui.com/blog/notification-system-trading-alerts-react): a transient
  event is a toast; an ongoing problem is a banner, because a disappearing
  "you are disconnected" message is worse than none; a banner across the top
  is right for connection loss or a condition the trader must respond to.
- Toast timing and actions (fluent2.microsoft.design/components/web/react/core/toast/usage,
  developer.chrome.com/docs/modern-web-guidance/guides/ui-components/persistent-toast-notifications):
  timed dismissal around seven seconds when there is no action; pause the
  timer while the pointer or focus is on the toast; check focus before
  dismissing; toasts are for non-critical, supplemental information.
- Bot monitoring (ondacommunication.com/automated-trading/bot-monitoring/,
  algoxp.com/learn/monitoring-trading-bots-without-alert-fatigue/): make every
  alert actionable — what happened, the current state and what to check;
  levels: critical (bot stopped), warning, info (trades); group repeated
  notifications; alert only on conditions that need a person.

## What shipped

- **Engine banner (`frontend/src/engineNotice.ts`, `components/EngineBanner.tsx`,
  `App.tsx`, `styles.css`)**: while the engine is stopped, paused or in error
  and the link is open, a bar sits under the top bar on every page: "The
  engine is stopped. No new paper trades until it starts again." (amber),
  "The engine is paused. No new paper trades while it is paused." (amber) or
  "The engine has an error. Open Start to see the message and start it
  again." (red), with an "open Start" button. It ends when the engine runs
  again; a closed link keeps its own banner and the engine bar stays quiet.
  The server alert list stays quiet on a deliberately stopped engine
  (`test_alerts_endpoint_is_quiet_when_engine_is_stopped`): the bar is the
  notice, not a fault.
- **New trade toast (`useEngineNotices.ts`, `engineNotice.ts`, `App.tsx`)**:
  when a trade closes, the shell reads the newest trade
  (`GET /api/trades?limit=1`) and shows its result: "BTC buy closed +180.00"
  with "+3.00R · The result is in Home and History." (green for a win,
  neutral for a loss). Several trades closed in one tick say "N trades
  closed"; when the trade cannot be read the plain "A trade was closed"
  stays. The toast has an "open History" button.
- **Feed stall toast (`useEngineNotices.ts`)**: the existing `stallNotice`
  helper is now wired: when the server grades the feed stale, one toast says
  "The market stopped coming" with the age of the last candle; when it comes
  back, "The feed is back". It uses the server's timeframe-aware quality (a
  healthy 4h candle stays fresh for hours), fires once per change and never
  on the first snapshot or while the link is down.
- **Toast with an action and a pause (`toast.tsx`, `styles.css`)**: a toast
  can carry one action button (`data-toast-action`); hovering or focusing a
  toast pauses its countdown and leaving resumes with the time that was left;
  the timer bar pauses too.
- **Copy fix (`LinkBanner.tsx`)**: the retry button says "Retry now" instead
  of the Spanish "Reintentar ahora"; the link banner test follows the new
  label.
- **Tests**: new `frontend/src/__tests__/engine-notice-303.test.tsx` (15
  tests) and `tests/test_round303.py` (3 tests); `tests/test_round302.py` no
  longer pins the version and looks for the 0.3.2 section in the changelog.
- **Docs**: README release line, badge, research notes; `docs/README.md` 148
  docs; CHANGELOG 0.3.3.

## Limits

- The notices live in the open dashboard tab: a closed tab gets no toast.
  Telegram and Discord alerts still cover position open and close when the
  tab is closed.
- The engine banner shows the state the server reports; if the server itself
  is gone, the link banner and the connection toast take over.
- The feed stall toast follows the server's quality grade; the age label is
  the wall-clock age of the last candle.
- Paper only. No new backtest and no strategy change: the rules and the
  profile stay as they are, and the forward test stays the gate.
