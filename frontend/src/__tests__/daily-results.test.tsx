import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { DailyResults, dailyRows } from "../components/DailyResults";

const now = new Date(2026, 11, 12, 12, 0, 0);
const trades = [
  { symbol: "BTC", pnl_net: 5, closed_ts: "2026-12-12T09:00:00" },
  { symbol: "BTC", pnl_net: -2, closed_ts: "2026-12-11T09:00:00" },
  { symbol: "ETH", pnl_net: 1, closed_ts: "2026-12-11T11:00:00" },
  { symbol: "ETH", pnl_net: 0, closed_ts: "2026-12-10T11:00:00" },
  { symbol: "SOL", pnl_net: null, closed_ts: "2026-12-09T11:00:00" },
  { symbol: "SOL", pnl_net: 9, closed_ts: "not a date" },
  { symbol: "ADA", pnl_net: 100, closed_ts: "2026-11-01T11:00:00" },
];

describe("daily net result", () => {
  it("groups 14 local days and keeps missing apart from zero", () => {
    const rows = dailyRows(trades, now);
    expect(rows).toHaveLength(14);
    expect(rows[0].key).toBe("2026-11-29");
    expect(rows[13]).toMatchObject({ key: "2026-12-12", pnl: 5, trades: 1 });
    expect(rows[12]).toMatchObject({ key: "2026-12-11", pnl: -1, trades: 2 });
    expect(rows[11]).toMatchObject({ key: "2026-12-10", pnl: 0, trades: 1 });
    expect(rows[10]).toMatchObject({ key: "2026-12-09", pnl: null, trades: 0 });
  });

  it("draws one flat bar per measured day, including break-even", () => {
    const { container } = render(<DailyResults trades={trades} />);
    expect(screen.getByRole("img", { name: /Daily net result over 14 days: 4/ })).toBeInTheDocument();
    expect(container.querySelectorAll(".daily-bar")).toHaveLength(3);
    expect(container.querySelectorAll(".daily-bar-good")).toHaveLength(2);
    expect(container.querySelectorAll(".daily-bar-bad")).toHaveLength(1);
    expect(screen.getByText("A missing day has no measured close. Zero is a break-even day.")).toBeInTheDocument();
  });

  it("shows an empty state when the window has no measured close", () => {
    render(<DailyResults trades={[{ pnl_net: null, closed_ts: "2026-12-12T09:00:00" }]} />);
    expect(screen.getByText("No measured closes in the last 14 days.")).toBeInTheDocument();
  });
});
