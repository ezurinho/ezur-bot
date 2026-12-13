import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import {
  PairPerformance,
  filterPairTrades,
  hourRows,
  pairDrawdown,
  pairEquity,
  pairLeaders,
  pairRows,
  tradeDay,
  weekdayRows,
  worstLossStreak,
} from "../components/PairPerformance";

const trades = [
  { id: 1, symbol: "BTC", pnl_net: 12, closed_ts: "2026-11-01T00:00:00" },
  { id: 2, symbol: "BTC", pnl_net: -4, closed_ts: "2026-11-02T12:00:00" },
  { id: 3, symbol: "ETH", pnl_net: 6, closed_ts: "2026-11-30T23:59:59" },
  { id: 4, symbol: "ETH", pnl_net: null, closed_ts: "2026-11-30T23:59:59" },
];

const dated = [
  ...trades,
  { id: 5, symbol: "SOL", pnl_net: 9, closed_ts: "2026-12-01T00:00:00" },
  { id: 6, symbol: "ADA", pnl_net: 3, closed_ts: "2026-10-31T23:59:59" },
  { id: 7, symbol: "XRP", pnl_net: 5, closed_ts: "not a date" },
  { id: 8, symbol: "DOGE", pnl_net: 4 },
];

describe("pair performance", () => {
  it("adds the net result for each pair and skips unmeasured closes", () => {
    expect(pairRows(trades)).toEqual([
      { symbol: "BTC", trades: 2, wins: 1, losses: 1, net: 8, drawdown: 4, exposure: null },
      { symbol: "ETH", trades: 1, wins: 1, losses: 0, net: 6, drawdown: 0, exposure: null },
    ]);
  });

  it("reads the local calendar day of a close", () => {
    expect(tradeDay(trades[0])).toBe("2026-11-01");
    expect(tradeDay({ closed_ts: "bad" })).toBeNull();
    expect(tradeDay({ closed_ts: null })).toBeNull();
  });

  it("keeps both range ends and drops missing dates once a filter is on", () => {
    expect(filterPairTrades(dated, "2026-11-01", "2026-11-30")).toEqual(trades);
    expect(filterPairTrades(dated, "", "")).toBe(dated);
    expect(filterPairTrades(dated, "2026-11-02", "2026-11-30").map((trade) => trade.symbol))
      .toEqual(["BTC", "ETH", "ETH"]);
  });

  it("reads each close once and reuses the rows for the same list", () => {
    let reads = 0;
    const counted = [
      { get symbol() { return "BTC"; }, get pnl_net() { reads += 1; return 10; }, closed_ts: "2026-11-01T00:00:00" },
      { get symbol() { return "BTC"; }, get pnl_net() { reads += 1; return -4; }, closed_ts: "2026-11-02T00:00:00" },
    ];
    expect(pairRows(counted)[0]).toMatchObject({ net: 6, drawdown: 4 });
    const first = reads;
    expect(pairRows(counted)[0]).toMatchObject({ net: 6, drawdown: 4 });
    expect(reads).toBe(first);
    expect(first).toBe(2);
  });

  it("draws one flat bar per pair with its count", () => {
    const { container } = render(<PairPerformance trades={trades} />);
    expect(screen.getByRole("img", { name: /BTC 8, drawdown 4/ })).toBeInTheDocument();
    expect(container.querySelectorAll("[data-pair-row]")).toHaveLength(2);
    expect(container.querySelectorAll(".pair-bar")).toHaveLength(2);
    expect(screen.getByText("2 trades")).toBeInTheDocument();
    expect(screen.getByText("DD 4")).toBeInTheDocument();
    expect(screen.getByText("DD 0")).toBeInTheDocument();
    expect(container.querySelector("[data-pair-leaders]")).not.toBeNull();
    expect(screen.getByText("Best net")).toBeInTheDocument();
    expect(screen.getByText("BTC +8")).toBeInTheDocument();
    expect(screen.getByText("Worst net")).toBeInTheDocument();
  });

  it("shows only one pair once, not as both best and worst", () => {
    const { container } = render(<PairPerformance trades={[
      { symbol: "BTC", pnl_net: -4, closed_ts: "2026-11-02T12:00:00" },
      { symbol: "BTC", pnl_net: -3, closed_ts: "2026-11-02T13:00:00" },
    ]} />);
    expect(screen.getByText("Only one pair")).toBeInTheDocument();
    expect(screen.queryByText("Best net")).toBeNull();
    expect(screen.queryByText("Worst net")).toBeNull();
    expect(container.querySelector("[data-pair-single]")?.textContent).toContain("-7");
  });

  it("adds the net result of each local weekday", () => {
    const rows = weekdayRows(trades);
    expect(rows).toHaveLength(7);
    expect(rows[0]).toMatchObject({ day: "Sun", net: 12, closes: 1 });
    expect(rows[1]).toMatchObject({ day: "Mon", net: 2, closes: 2 });
    expect(rows.reduce((sum, row) => sum + row.net, 0)).toBe(14);
    expect(weekdayRows([]).every((row) => row.net === 0 && row.closes === 0)).toBe(true);
  });

  it("draws one flat weekday bar for each day with a close", () => {
    const { container } = render(<PairPerformance trades={trades} />);
    expect(screen.getByRole("img", { name: /Net result by weekday: Sun 12/ })).toBeInTheDocument();
    expect(container.querySelectorAll("[data-pair-weekday]")).toHaveLength(7);
    expect(container.querySelector("[data-pair-weekdays]")?.textContent).toContain("Net result by weekday");
    expect(container.querySelector("[data-pair-best-weekday]")?.textContent).toContain("best Sun");
  });

  it("adds the net result of each local hour", () => {
    const rows = hourRows(trades);
    expect(rows).toHaveLength(24);
    expect(rows[0]).toMatchObject({ hour: 0, net: 12, closes: 1 });
    expect(rows[12]).toMatchObject({ hour: 12, net: -4, closes: 1 });
    expect(rows[23]).toMatchObject({ hour: 23, net: 6, closes: 1 });
    expect(rows.reduce((sum, row) => sum + row.net, 0)).toBe(14);
    expect(hourRows([]).every((row) => row.net === 0 && row.closes === 0)).toBe(true);
  });

  it("draws one flat bar for each hour and names the best one", () => {
    const { container } = render(<PairPerformance trades={trades} />);
    expect(screen.getByRole("img", { name: /Net result by hour: 0 12/ })).toBeInTheDocument();
    expect(container.querySelectorAll("[data-pair-hour]")).toHaveLength(24);
    expect(container.querySelector("[data-pair-hours]")?.textContent).toContain("Net result by hour");
    expect(container.querySelector("[data-pair-best-hour]")?.textContent).toContain("Best hour: 00:00, 12");
  });

  it("warns about the longest losing streak", () => {
    const streak = worstLossStreak([
      { symbol: "BTC", pnl_net: 5, closed_ts: "2026-11-01T00:00:00" },
      { symbol: "BTC", pnl_net: -2, closed_ts: "2026-11-02T00:00:00" },
      { symbol: "BTC", pnl_net: -3, closed_ts: "2026-11-03T00:00:00" },
      { symbol: "ETH", pnl_net: -1, closed_ts: "2026-11-04T00:00:00" },
    ]);
    expect(streak).toEqual({ symbol: "BTC", count: 2 });
    expect(worstLossStreak([{ symbol: "BTC", pnl_net: -1, closed_ts: "2026-11-01T00:00:00" }])).toBeNull();
  });

  it("ranks the best, the worst and the best recovery from real rows", () => {
    const rows = [
      { symbol: "A", trades: 2, wins: 1, losses: 1, net: 10, drawdown: 5, exposure: null },
      { symbol: "B", trades: 3, wins: 1, losses: 2, net: -3, drawdown: 8, exposure: null },
      { symbol: "C", trades: 1, wins: 1, losses: 0, net: 4, drawdown: 0, exposure: null },
    ];
    const leaders = pairLeaders(rows);
    expect(leaders.best?.symbol).toBe("A");
    expect(leaders.worst?.symbol).toBe("B");
    expect(leaders.resilient?.row.symbol).toBe("A");
    expect(leaders.resilient?.ratio).toBe(2);
    expect(pairLeaders([]).best).toBeNull();
    expect(pairLeaders([rows[2]]).resilient).toBeNull();
  });

  it("filters the chart by an inclusive date range", () => {
    const { container } = render(<PairPerformance trades={dated} />);
    fireEvent.change(screen.getByLabelText("From"), { target: { value: "2026-11-02" } });
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2026-11-02" } });

    const rows = container.querySelectorAll("[data-pair-row]");
    expect(rows).toHaveLength(1);
    expect(rows[0].getAttribute("data-pair-row")).toBe("BTC");
    expect(screen.getByText("1 trade")).toBeInTheDocument();
    expect(screen.getByText("1 pair with measured closes.")).toBeInTheDocument();
  });

  it("says when the range has no measured closes and can show all again", () => {
    const { container } = render(<PairPerformance trades={dated} />);
    fireEvent.change(screen.getByLabelText("From"), { target: { value: "2027-01-01" } });
    expect(screen.getByText("No measured closes in this range.")).toBeInTheDocument();
    expect(screen.getByText("No closes in this range. Choose other dates.")).toBeInTheDocument();
    expect(container.querySelector(".pair-bar")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Show all" }));
    expect(container.querySelectorAll("[data-pair-row]")).toHaveLength(6);
  });

  it("warns when the start date is after the end date", () => {
    const { container } = render(<PairPerformance trades={dated} />);
    fireEvent.change(screen.getByLabelText("From"), { target: { value: "2026-12-02" } });
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2026-11-01" } });
    expect(screen.getByText("The start date is after the end date.")).toBeInTheDocument();
    expect(screen.getByText("Choose a start date on or before the end date.")).toBeInTheDocument();
    expect(container.querySelector(".pair-bar")).toBeNull();
  });

  it("measures exposure as the share of the range with an open position", () => {
    const rows = pairRows([
      { symbol: "BTC", pnl_net: 1, opened_ts: "2026-11-01T00:00:00Z", closed_ts: "2026-11-01T12:00:00Z" },
      { symbol: "ETH", pnl_net: 1, opened_ts: "2026-11-02T00:00:00Z", closed_ts: "2026-11-03T00:00:00Z" },
    ]);
    expect(rows.find((row) => row.symbol === "BTC")?.exposure).toBeCloseTo(0.25, 5);
    expect(rows.find((row) => row.symbol === "ETH")?.exposure).toBeCloseTo(0.5, 5);
  });

  it("merges overlapping trades instead of counting them twice", () => {
    const rows = pairRows([
      { symbol: "BTC", pnl_net: 1, opened_ts: "2026-11-01T00:00:00", closed_ts: "2026-11-01T12:00:00" },
      { symbol: "BTC", pnl_net: 1, opened_ts: "2026-11-01T06:00:00", closed_ts: "2026-11-02T00:00:00" },
    ]);
    expect(rows[0].exposure).toBeCloseTo(1, 5);
  });

  it("shows the exposure next to the closes", () => {
    const { container } = render(<PairPerformance trades={[
      { symbol: "BTC", pnl_net: 1, opened_ts: "2026-11-01T00:00:00Z", closed_ts: "2026-11-01T12:00:00Z" },
      { symbol: "ETH", pnl_net: 1, opened_ts: "2026-11-02T00:00:00Z", closed_ts: "2026-11-03T00:00:00Z" },
    ]} />);
    expect(container.textContent).toContain("25%");
    expect(container.textContent).toContain("50%");
  });

  it("measures the worst fall from a peak, not the final result", () => {
    const curve = [
      { symbol: "BTC", pnl_net: 10, closed_ts: "2026-11-01T00:00:00" },
      { symbol: "BTC", pnl_net: -20, closed_ts: "2026-11-02T00:00:00" },
      { symbol: "BTC", pnl_net: 5, closed_ts: "2026-11-03T00:00:00" },
    ];
    expect(pairDrawdown(curve, "BTC")).toBe(20);
    expect(pairRows(curve)[0]).toMatchObject({ net: -5, drawdown: 20 });
  });

  it("uses the close order, so a late peak can make a new drawdown", () => {
    const curve = [
      { symbol: "ETH", pnl_net: 4, closed_ts: "2026-11-03T00:00:00" },
      { symbol: "ETH", pnl_net: 6, closed_ts: "2026-11-01T00:00:00" },
      { symbol: "ETH", pnl_net: -5, closed_ts: "2026-11-02T00:00:00" },
    ];
    expect(pairDrawdown(curve, "ETH")).toBe(5);
  });

  it("adds the net result in close order for the selected pair", () => {
    expect(pairEquity(trades, "BTC")).toEqual([
      { ts: "2026-11-01T00:00:00", day: "2026-11-01", equity: 12 },
      { ts: "2026-11-02T12:00:00", day: "2026-11-02", equity: 8 },
    ]);
    expect(pairEquity(trades, "ETH")).toEqual([
      { ts: "2026-11-30T23:59:59", day: "2026-11-30", equity: 6 },
    ]);
    expect(pairEquity(trades, "SOL")).toEqual([]);
  });

  it("draws the curve of the first pair and follows a click", () => {
    const { container } = render(<PairPerformance trades={trades} />);
    expect(screen.getByText("Equity · BTC")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Equity for BTC: 12, 8" })).toBeInTheDocument();
    expect(container.querySelector("[data-pair-curve=\"BTC\"]")).not.toBeNull();

    fireEvent.click(container.querySelector("[data-pair-row=\"ETH\"]")!);
    expect(screen.getByRole("img", { name: "Equity for ETH: 6" })).toBeInTheDocument();
    expect(container.querySelector("[data-pair-curve=\"ETH\"]")).not.toBeNull();
  });

  it("says when there are no measured closes", () => {
    const { container } = render(<PairPerformance trades={[{ symbol: "BTC", pnl_net: null }]} />);
    expect(screen.getByText("No measured closes yet.")).toBeInTheDocument();
    expect(screen.getByText("There are no measured closes yet.")).toBeInTheDocument();
    expect(container.querySelector(".pair-bar")).toBeNull();
  });
});
