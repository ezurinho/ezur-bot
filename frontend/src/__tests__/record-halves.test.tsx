import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { RecordHalves } from "../components/RecordHalves";

const TRADES = [
  { closed_ts: "2026-01-01T10:00:00Z", pnl_net: 10 },
  { closed_ts: "2026-01-01T11:00:00Z", pnl_net: 20 },
  { closed_ts: "2026-01-01T12:00:00Z", pnl_net: -5 },
  { closed_ts: "2026-01-01T13:00:00Z", pnl_net: 10 },
  { closed_ts: "2026-01-01T14:00:00Z", pnl_net: 15 },
  { closed_ts: "2026-01-02T10:00:00Z", pnl_net: 5 },
  { closed_ts: "2026-01-02T11:00:00Z", pnl_net: -10 },
  { closed_ts: "2026-01-02T12:00:00Z", pnl_net: 10 },
  { closed_ts: "2026-01-02T13:00:00Z", pnl_net: -5 },
  { closed_ts: "2026-01-02T14:00:00Z", pnl_net: 5 },
];

describe("RecordHalves", () => {
  it("draws two bars and a screen-reader table for the same numbers", () => {
    const { container } = render(<RecordHalves trades={TRADES} />);

    expect(container.querySelector("[data-record-halves]")).not.toBeNull();
    expect(container.querySelectorAll(".halves-bar")).toHaveLength(2);
    expect(screen.getAllByText("+50").length).toBeGreaterThan(0);
    expect(screen.getAllByText("+5").length).toBeGreaterThan(0);
    expect(screen.getByText(/Both halves are positive\./)).toBeInTheDocument();
    expect(
      screen.getByText("Record halves: first half and second half of the measured closes"),
    ).toBeInTheDocument();
    expect(screen.getByText("made by ezur", { exact: false })).toBeInTheDocument();
  });

  it("shows the empty state before two measured closes", () => {
    render(<RecordHalves trades={[]} />);

    expect(screen.getByText("At least two measured closes with a close time are needed.")).toBeInTheDocument();
  });

  it("shows a load error instead of a blank chart", () => {
    render(<RecordHalves trades={[]} error />);

    expect(screen.getByText("Could not load the trade history for this card.")).toBeInTheDocument();
  });
});
