# Three Start-page upgrades for round 55

The Start page answers one question first: can the paper engine take more risk
today? The page already shows the state, the reasons and the risk budget. It
does not show when the daily budget resets or how long an open position has
been alive. These three ideas use the snapshot and the local clock. They add no
request and no order path.

## 1. Show the session clock (shipped)

The engine day ends at 00:00 UTC. The new card shows the countdown to that
boundary, the same instant in local time, and the age and holding-time band of
an open position. The local clock is shown for the reader; the count follows
the engine day, not the browser's midnight. It names the holding-time band and says
`No open position` when the position is flat. The card updates with the clock
that the page already has.

Sources:

- Fidelity, "Using Daily Dashboards":
  https://www.fidelity.com/trading/help/active-trader-pro/daily-dashboard
  (a market clock and a countdown to the next session change)
- 0xArchive, "Prep your session":
  https://docs.0xarchive.io/terminal/using/prep-your-session
  (a session clock shows the time left and the next open)
- MDN, "ARIA: timer role":
  https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/timer_role
  (a timer is a counter; screen readers do not announce every tick)

## 2. Make waiting states carry the age of the data (shipped)

A state can look current when it is old. The Start page now shows the age of
the last state next to the session clock. The age turns amber after 15 seconds,
the same limit that **Check my setup** uses. The countdown and the state age
are read-only and do not call the server.

Sources:

- Damien Komala, "A Dashboard That Refuses to Look Good":
  https://portfolio.damienkomala.com/blog/a-dashboard-that-refuses-to-look-good
  (missing data stays missing; a quote says how old it is)
- Government Analysis Function, "Data visualisation: dashboards":
  https://analysisfunction.civilservice.gov.uk/policy-store/top-tips-for-designing-dashboards
  (headline first, trends next, detail last; remove clutter)

## 3. Pair the budget with the clock (shipped)

The risk budget was a full-width card. The session clock now sits beside it on
wide screens and below it at 360 px. The two cards answer two parts of the same
question: how much risk is left, and when does the day reset. The result tape
stays below them. At 360 px the pair stacks and keeps one reading order.

Sources:

- Hudson River Trading, "Optimizing UX/UI Design for Trading":
  https://www.hudsonrivertrading.com/hrtbeat/optimizing-ux-ui-design-for-trading
  (a high-level summary belongs on the monitoring screen)
- W3C, "WCAG 2.2 contrast minimum":
  https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html
  (the new labels keep a readable contrast in both themes)

## Accessibility checks used

- The clock has `role="timer"` and `aria-live="off"`. It does not read every
  second to a screen reader.
- The state age and the countdown are words, not colour alone.
- The open position line names the side, the symbol, the age and the band.
- The cards keep a visible focus outline and stack at 360 px.

## Decision

Ship the session clock, the state-age line and the paired layout. The clock is
read-only. It uses `position.opened_ts`, the next 00:00 UTC boundary and the
same 15 second stale limit as the setup check. It does not change the engine, the risk rules
or any paper order.
