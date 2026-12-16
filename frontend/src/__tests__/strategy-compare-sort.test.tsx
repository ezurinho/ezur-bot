import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  strategyComparison: vi.fn(),
}));

vi.mock("../api", () => ({ api }));

import { StrategyCompareCard, sortComparisonRows } from "../components/StrategyCompare";
import type { StrategyComparisonRow } from "../api";

function row(id: string, trades: number, metrics: Record<string, number | null>): StrategyComparisonRow {
  return {
    strategy_id: id,
    strategy_version: "0.1.0",
    active: id === "reference",
    trades,
    metrics: { trades, ...metrics } as never,
    gates: { verdict: "fail", failed: ["G5"], not_measured: [] },
    equity: [],
  };
}

const rows = [
  row("reference", 12, { win_rate: 0.58, expectancy_r: 0.31, max_drawdown: 42.5, pnl_net: 310.25 }),
  row("donchian", 0, { win_rate: null, expectancy_r: 0, max_drawdown: 0, pnl_net: 0 }),
  row("momentum", 8, { win_rate: 0.5, expectancy_r: 0.1, max_drawdown: 55, pnl_net: -20 }),
];

describe("strategy comparison sort", () => {
  beforeEach(() => {
    api.strategyComparison.mockReset();
    api.strategyComparison.mockResolvedValue({
      dataset: { name: "BTC_1m.csv", label: "data/BTC_1m.csv", id: "seed", rows: 420, note: "seed" },
      active: "reference",
      generated_at: "2026-12-16T10:00:00+00:00",
      rows,
    });
  });

  it("keeps server order by default and sorts numbers with missing values last", () => {
    expect(sortComparisonRows(rows, "server").map((item) => item.strategy_id)).toEqual([
      "reference",
      "donchian",
      "momentum",
    ]);
    expect(sortComparisonRows(rows, "pnl_net").map((item) => item.strategy_id)).toEqual([
      "reference",
      "donchian",
      "momentum",
    ]);
    expect(sortComparisonRows(rows, "trades").map((item) => item.strategy_id)).toEqual([
      "reference",
      "momentum",
      "donchian",
    ]);
    expect(sortComparisonRows(rows, "win_rate").map((item) => item.strategy_id)).toEqual([
      "reference",
      "momentum",
      "donchian",
    ]);
    expect(sortComparisonRows(rows, "max_drawdown").map((item) => item.strategy_id)).toEqual([
      "momentum",
      "reference",
      "donchian",
    ]);
    expect(sortComparisonRows(rows, "name").map((item) => item.strategy_id)).toEqual([
      "donchian",
      "momentum",
      "reference",
    ]);
  });

  it("reorders the table from the select and names the active sort", async () => {
    const { container } = render(<StrategyCompareCard />);
    await waitFor(() => expect(container.querySelectorAll("[data-compare-row]")).toHaveLength(3));
    const order = () =>
      Array.from(container.querySelectorAll("[data-compare-row]")).map((item) =>
        item.getAttribute("data-compare-row"),
      );
    expect(order()).toEqual(["reference", "donchian", "momentum"]);
    const select = screen.getByLabelText("sort strategies");
    fireEvent.change(select, { target: { value: "trades" } });
    expect(order()).toEqual(["reference", "momentum", "donchian"]);
    expect(container.querySelector("[data-compare-foot]")?.textContent).toContain("sorted by trades");
    fireEvent.change(select, { target: { value: "server" } });
    expect(order()).toEqual(["reference", "donchian", "momentum"]);
    expect(container.querySelector("[data-compare-foot]")?.textContent).not.toContain("sorted by");
  });
});
