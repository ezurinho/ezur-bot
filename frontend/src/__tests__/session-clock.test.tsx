import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { SessionClock } from "../components/SessionClock";
import type { Position, Session } from "../types";

const NOW = Date.UTC(2026, 0, 1, 23, 30);
const SESSION: Session = {
  id: "2026-01-01:CRYPTO24",
  label: "CRYPTO24",
  is_open: true,
  open_ts: "2026-01-01T00:00:00Z",
  close_ts: "2026-01-01T23:59:00Z",
  phase: "open",
};

function position(): Position {
  return {
    symbol: "BTC",
    side: "long",
    units: 1,
    entry_price: 100,
    stop_price: 90,
    target_price: null,
    opened_ts: new Date(NOW - 2 * 60 * 60_000).toISOString(),
    unrealized: null,
    r_open: null,
  };
}

describe("SessionClock", () => {
  it("shows the UTC reset, the local time and a flat account", () => {
    render(
      <SessionClock
        position={null}
        session={SESSION}
        now={NOW}
        lastUpdate={NOW - 3_000}
      />,
    );
    const timer = screen.getByRole("timer");
    expect(timer).toHaveAttribute("aria-live", "off");
    expect(timer).toHaveAttribute("aria-atomic", "true");
    expect(screen.getByText("Risk day resets in 30m")).toBeInTheDocument();
    expect(screen.getByText(/00:00 UTC/)).toBeInTheDocument();
    expect(screen.getByText("No open position")).toBeInTheDocument();
    expect(screen.getByText(/State just now/)).toBeInTheDocument();
    expect(screen.getByText(/CRYPTO24 · Paper only/)).toBeInTheDocument();
    expect(timer.querySelector("[data-session-position]")).toHaveAttribute(
      "data-session-position",
      "flat",
    );
  });

  it("names the side, the age and the holding band", () => {
    render(
      <SessionClock position={position()} session={SESSION} now={NOW} lastUpdate={NOW} />,
    );
    expect(screen.getByText("buy BTC")).toBeInTheDocument();
    expect(screen.getByText(/2h 0m in trade · 1h to 4h/)).toBeInTheDocument();
    expect(screen.getByText(/Entered at 100/)).toBeInTheDocument();
    expect(
      screen.getByRole("timer").querySelector("[data-session-position]"),
    ).toHaveAttribute("data-session-position", "open");
  });

  it("says state old in words when the link stops", () => {
    render(
      <SessionClock
        position={null}
        session={SESSION}
        now={NOW}
        lastUpdate={NOW - 20_000}
      />,
    );
    expect(screen.getByText("State old")).toBeInTheDocument();
    expect(screen.getByText(/not updated for more than 15s/)).toBeInTheDocument();
  });
});
