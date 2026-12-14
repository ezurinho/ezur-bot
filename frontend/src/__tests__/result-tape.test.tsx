import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ResultTape, TAPE_LIMIT, tapeMarks, tapeSummary } from "../components/ResultTape";

function trade(pnl: unknown, day: number, side = "long") {
  return {
    id: `${day}-${side}-${String(pnl)}`,
    pnl_net: pnl,
    side,
    closed_ts: `2026-12-${String(day).padStart(2, "0")}T10:00:00Z`,
  };
}

describe("tapeMarks", () => {
  it("keeps measured closes, oldest first, and leaves out a missing result", () => {
    const marks = tapeMarks([trade(5, 3), trade(null, 2), trade(-2, 1), trade("", 4)]);
    expect(marks.map((mark) => mark.pnl)).toEqual([-2, 5]);
  });

  it("keeps the last marks when the list is longer than the tape", () => {
    const trades = Array.from({ length: TAPE_LIMIT + 5 }, (_, index) => ({
      ...trade(index + 1, 1),
      closed_ts: new Date(Date.UTC(2026, 11, 1, 0, index)).toISOString(),
    }));
    const marks = tapeMarks(trades);
    expect(marks).toHaveLength(TAPE_LIMIT);
    expect(marks[0].pnl).toBe(6);
    expect(marks[marks.length - 1].pnl).toBe(TAPE_LIMIT + 5);
  });
});

describe("tapeSummary", () => {
  it("counts wins, losses and the run at the right edge", () => {
    const marks = tapeMarks([trade(5, 1), trade(2, 2), trade(-1, 3), trade(-3, 4), trade(-4, 5)]);
    const summary = tapeSummary(marks);
    expect(summary.wins).toBe(2);
    expect(summary.losses).toBe(3);
    expect(summary.net).toBe(-1);
    expect(summary.streak).toBe(3);
    expect(summary.streakSign).toBe("loss");
  });

  it("does not count a flat close as a win or a loss", () => {
    const marks = tapeMarks([trade(5, 1), trade(0, 2)]);
    const summary = tapeSummary(marks);
    expect(summary.flat).toBe(1);
    expect(summary.streak).toBe(0);
    expect(summary.streakSign).toBeNull();
  });
});

describe("ResultTape", () => {
  it("draws one labelled mark per measured close", () => {
    render(
      <ResultTape
        trades={[trade(10, 2), trade(-4, 1), trade(null, 3)]}
      />,
    );
    expect(screen.getByText("Result tape")).toBeInTheDocument();
    expect(screen.getAllByRole("listitem")).toHaveLength(2);
    const summary = document.querySelector("[data-tape-summary]");
    expect(summary).toHaveTextContent("2 measured closes");
    expect(summary).toHaveTextContent("1 win");
    expect(summary).toHaveTextContent("1 loss");
    expect(summary).toHaveTextContent("Current streak: 1 win");
  });

  it("says that it is reading before the first state arrives", () => {
    render(<ResultTape trades={[]} loading />);
    expect(screen.getByText("Reading the latest closes…")).toBeInTheDocument();
  });

  it("starts empty without pretending a zero", () => {
    render(<ResultTape trades={[trade(null, 1)]} />);
    expect(
      screen.getByText("No measured close yet. The tape starts with the first one."),
    ).toBeInTheDocument();
  });
});
