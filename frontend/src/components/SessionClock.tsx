import type { Position, Session } from "../types";
import { formatValue, sideLabel } from "../utils";
import { sessionClockView } from "../sessionClock";

/**
 * The clock for the part of the day that the risk budget measures.
 *
 * The engine day ends at 00:00 UTC, not at the browser's local midnight. The
 * card shows the next UTC reset in local time, the age of the open position
 * and how old the snapshot is. It is a timer, so a screen reader does not
 * announce every tick.
 */
export function SessionClock({
  position,
  session,
  now,
  lastUpdate,
}: {
  position: Position | null;
  session: Session | null | undefined;
  now: number;
  lastUpdate: number | null;
}) {
  const view = sessionClockView({ now, position, lastUpdate });
  const open = view.position;
  return (
    <section
      className="session-clock"
      data-session-clock
      role="timer"
      aria-live="off"
      aria-atomic="true"
      aria-labelledby="session-clock-title"
    >
      <header className="session-clock-head">
        <span className="simple-label">Session clock</span>
        <span
          className={`badge session-clock-badge ${
            view.state.stale ? "session-clock-badge-stale" : "session-clock-badge-current"
          }`}
          data-session-clock-state={view.state.stale ? "stale" : "current"}
        >
          {view.state.stale ? "State old" : "Current"}
        </span>
      </header>
      <h3 id="session-clock-title">Risk day resets in {view.countdown}</h3>
      <p className="session-clock-reset">
        at {view.resetTimeUtc} · {view.resetTimeLocal} local
      </p>
      <div className="session-day" aria-hidden="true">
        <span style={{ width: `${view.dayPct}%` }} />
      </div>
      <p
        className={`session-clock-state ${view.state.stale ? "tone-warn" : ""}`}
        data-session-state-age
      >
        State {view.state.label}
        {view.state.stale ? " · not updated for more than 15s" : ""}
      </p>
      <div className="session-position" data-session-position={open ? "open" : "flat"}>
        <span className="simple-label">Open position</span>
        {open ? (
          <>
            <b>
              {sideLabel(open.side)} {open.symbol}
            </b>
            <span data-session-position-age>
              {open.ageLabel} in trade · {open.band}
            </span>
            <span className="simple-hint">
              Entered at {formatValue(open.entryPrice, "price")}
            </span>
          </>
        ) : (
          <>
            <b>No open position</b>
            <span className="simple-hint">The clock starts when a paper entry fills.</span>
          </>
        )}
      </div>
      <p className="session-clock-note">
        {session?.label ? `${session.label} · ` : ""}Paper only. Times use this computer.
      </p>
    </section>
  );
}
