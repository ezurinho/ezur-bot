import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { HourWinRate, hourRateRows, hourSummary, MIN_BEST_HOUR_TRADES } from "../components/HourWinRate";
import type { BucketStats } from "../pages/Stats";

const row = (trades: number, winRate: number): BucketStats => ({
  trades, win_rate: winRate, profit_factor: 1, expectancy_r: 0,
  pnl_net: 0, max_drawdown: 0,
});

describe("HourWinRate", () => {
  it("orders hours and skips hours without closed trades", () => {
    const rows = hourRateRows({ "14": row(4, 0.75), "9": row(3, 0.5), "10": row(0, 0) });
    expect(rows.map((item) => item.hour)).toEqual(["9", "14"]);
    expect(rows[0].rate).toBe(0.5);
  });

  it("draws one bar per hour with its percentage and count", () => {
    render(<HourWinRate rows={{ "9": row(3, 2 / 3), "10": row(2, 0.5) }} />);
    expect(screen.getByText("Win rate by hour")).toBeTruthy();
    expect(screen.getByText("67% · 3")).toBeTruthy();
    expect(screen.getByText("50% · 2")).toBeTruthy();
    expect(document.querySelectorAll("[data-hour]").length).toBe(2);
    expect(document.querySelector("[data-hour-covered]")?.textContent).toContain("2/24 hours");
  });

  it("names the best hour only with a real sample", () => {
    const rows = {
      "9": row(3, 0.5),
      "14": row(2, 1),
      "20": row(4, 0.75),
    };
    expect(hourSummary(rows)).toMatchObject({
      best: { hour: "20", trades: 4 },
      covered: 3,
      totalTrades: 9,
    });
    render(<HourWinRate rows={rows} />);
    expect(document.querySelector("[data-hour-best]")?.textContent).toContain("Best hour: 20:00");
    expect(document.querySelector("[data-hour-best]")?.textContent).toContain("75% win rate");
    expect(document.querySelector("[data-hour-best]")?.textContent).not.toContain("14:00");
  });

  it("does not name a best hour from a single lucky trade", () => {
    render(<HourWinRate rows={{ "9": row(1, 1), "10": row(2, 1) }} />);
    expect(document.querySelector("[data-hour-best]")?.textContent).toContain(
      `No hour has ${MIN_BEST_HOUR_TRADES} closed trades yet`,
    );
    expect(document.querySelectorAll("[data-hour]").length).toBe(2);
  });

  it("says when there is no data instead of drawing zeroes", () => {
    render(<HourWinRate rows={{}} />);
    expect(screen.getByText("No closed trades by hour yet.")).toBeTruthy();
    expect(document.querySelector("[data-hour]")).toBeNull();
  });
});
