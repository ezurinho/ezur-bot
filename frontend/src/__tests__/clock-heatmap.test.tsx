import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import {
  CLOCK_MIN_TRADES,
  ClockHeatmap,
  clockCells,
  clockSummary,
  type ClockBucket,
} from "../components/ClockHeatmap";

function bucket(overrides: Partial<ClockBucket> = {}): ClockBucket {
  return {
    trades: 6,
    wins: 3,
    losses: 3,
    win_rate: 0.5,
    pnl_net: 10,
    expectancy_r: 0.2,
    ...overrides,
  };
}

describe("clockCells", () => {
  it("keeps only real weekday-hour keys", () => {
    const cells = clockCells({
      "0-09": bucket(),
      "6-23": bucket(),
      "7-09": bucket(),
      "0-24": bucket(),
      monday: bucket(),
      "1-08": bucket({ trades: Number.NaN }),
    });
    expect(cells.map((cell) => cell.key)).toEqual(["0-09", "6-23"]);
  });

  it("sorts the grid Monday first and early hour first", () => {
    const cells = clockCells({ "4-19": bucket(), "0-09": bucket(), "0-08": bucket() });
    expect(cells.map((cell) => cell.key)).toEqual(["0-08", "0-09", "4-19"]);
  });
});

describe("clockSummary", () => {
  it("names the busiest slot and the best slot with enough trades", () => {
    const cells = clockCells({
      "0-09": bucket({ trades: 6, pnl_net: -30 }),
      "4-19": bucket({ trades: 8, pnl_net: 80 }),
      "2-10": bucket({ trades: 12, pnl_net: 5 }),
    });
    const summary = clockSummary(cells);
    expect(summary.total).toBe(26);
    expect(summary.days).toBe(3);
    expect(summary.busiest?.key).toBe("2-10");
    expect(summary.best?.key).toBe("4-19");
    expect(summary.worst?.key).toBe("0-09");
  });

  it("does not name a slot with fewer than five trades", () => {
    const cells = clockCells({
      "1-08": bucket({ trades: CLOCK_MIN_TRADES - 1, pnl_net: 900 }),
    });
    const summary = clockSummary(cells);
    expect(summary.best).toBeNull();
    expect(summary.worst).toBeNull();
  });

  it("does not call a losing slot the best because it is the only one", () => {
    const cells = clockCells({ "3-11": bucket({ trades: 9, pnl_net: -40 }) });
    const summary = clockSummary(cells);
    expect(summary.best).toBeNull();
    expect(summary.worst?.key).toBe("3-11");
  });
});

describe("ClockHeatmap", () => {
  it("draws the full 7 by 24 grid and marks the sample size", () => {
    const { container } = render(
      <ClockHeatmap
        timezone="America/New_York"
        rows={{
          "4-19": bucket({ trades: 8, pnl_net: 80 }),
          "4-20": bucket({ trades: 2, pnl_net: 4 }),
          "0-09": bucket({ trades: 6, pnl_net: -30 }),
        }}
      />,
    );
    expect(container.querySelectorAll("[data-clock-cell]")).toHaveLength(168);
    expect(container.querySelector('[data-clock-cell="4-19"]')).toHaveAttribute(
      "data-sample",
      "enough",
    );
    expect(container.querySelector('[data-clock-cell="4-20"]')).toHaveAttribute(
      "data-sample",
      "low",
    );
    expect(container.querySelector('[data-clock-cell="4-19"]')).toHaveAttribute(
      "data-tone",
      "up",
    );
    expect(screen.getByText(/session clock \(America\/New_York\)/)).toBeInTheDocument();
  });

  it("shows the count, best slot and an equivalent table", () => {
    render(
      <ClockHeatmap
        rows={{
          "4-19": bucket({ trades: 8, pnl_net: 80 }),
          "0-09": bucket({ trades: 6, pnl_net: -30 }),
        }}
      />,
    );
    expect(screen.getByText(/14 trades · 2 of 7 days/)).toBeInTheDocument();
    expect(screen.getAllByText("Fri 19:00").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/The best slot by net result is Fri 19:00/)).toBeInTheDocument();
    const table = screen.getByRole("table");
    expect(table).toHaveTextContent("Session clock");
    expect(table).toHaveTextContent("Mon");
    expect(table).toHaveTextContent("09:00");
    expect(table).toHaveTextContent("-30");
  });

  it("says when no slot has enough trades", () => {
    render(<ClockHeatmap rows={{ "1-08": bucket({ trades: 3, pnl_net: 12 }) }} />);
    expect(
      screen.getByText(new RegExp(`No slot has ${CLOCK_MIN_TRADES} trades and a positive`)),
    ).toBeInTheDocument();
  });

  it("keeps an empty grid empty", () => {
    const { container } = render(<ClockHeatmap rows={{}} />);
    expect(container.querySelectorAll("[data-clock-cell]")).toHaveLength(0);
    expect(screen.getByText("No closed trade by weekday and hour yet.")).toBeInTheDocument();
  });
});
