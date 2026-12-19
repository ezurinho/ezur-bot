import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { RecordPerformance } from "../components/RecordPerformance";

const ROWS = [
  { id: 1, pnl_net: 187.1, closed_ts: "2026-12-18T16:26:00+00:00" },
  { id: 2, pnl_net: -60, closed_ts: "2026-12-18T20:00:00+00:00" },
];

describe("RecordPerformance", () => {
  it("draws the equity curve, daily bars and the four numbers from real rows", () => {
    const { container } = render(<RecordPerformance rows={ROWS} loaded />);
    expect(container.querySelector('[data-record-chart="ready"]')).not.toBeNull();
    expect(container.querySelectorAll(".record-line")).toHaveLength(1);
    expect(container.querySelectorAll(".record-day")).toHaveLength(1);
    expect(container.querySelector("[data-record-net]")?.textContent).toContain("+$127.10");
    expect(container.querySelector("[data-record-winrate]")?.textContent).toBe("50%");
    expect(container.querySelector("[data-record-drawdown]")?.textContent).toContain("−$60.00");
    expect(screen.getByRole("img").getAttribute("aria-label")).toContain("2 closed trades");
  });

  it("shows a useful empty state when there are no closed trades yet", () => {
    const { container } = render(<RecordPerformance rows={[]} loaded />);
    expect(container.querySelector('[data-record-chart="empty"]')).not.toBeNull();
    expect(screen.getByText("No closed trades yet")).toBeInTheDocument();
  });

  it("says so when the rows carry no measured P/L", () => {
    const { container } = render(<RecordPerformance rows={[{ id: 1, pnl_net: null }]} loaded />);
    expect(container.querySelector('[data-record-chart="unmeasured"]')).not.toBeNull();
    expect(screen.getByText("1 closed trades without a measured result")).toBeInTheDocument();
  });

  it("does not invent numbers while reading", () => {
    const { container } = render(<RecordPerformance rows={[]} loaded={false} />);
    expect(container.querySelector('[data-record-chart="loading"]')).not.toBeNull();
  });
});
