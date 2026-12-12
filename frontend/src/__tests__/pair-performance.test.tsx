import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { PairPerformance, pairRows } from "../components/PairPerformance";

const trades = [
  { id: 1, symbol: "BTC", pnl_net: 12 },
  { id: 2, symbol: "BTC", pnl_net: -4 },
  { id: 3, symbol: "ETH", pnl_net: 6 },
  { id: 4, symbol: "ETH", pnl_net: null },
];

describe("pair performance", () => {
  it("adds the net result for each pair and skips unmeasured closes", () => {
    expect(pairRows(trades)).toEqual([
      { symbol: "BTC", trades: 2, wins: 1, losses: 1, net: 8 },
      { symbol: "ETH", trades: 1, wins: 1, losses: 0, net: 6 },
    ]);
  });

  it("draws one flat bar per pair with its count", () => {
    const { container } = render(<PairPerformance trades={trades} />);
    expect(screen.getByRole("img", { name: /BTC 8, ETH 6/ })).toBeInTheDocument();
    expect(container.querySelectorAll("[data-pair-row]")).toHaveLength(2);
    expect(container.querySelectorAll(".pair-bar")).toHaveLength(2);
    expect(screen.getByText("2 trades")).toBeInTheDocument();
  });

  it("says when there are no measured closes", () => {
    const { container } = render(<PairPerformance trades={[{ symbol: "BTC", pnl_net: null }]} />);
    expect(screen.getByText("No measured closes yet.")).toBeInTheDocument();
    expect(container.querySelector(".pair-bar")).toBeNull();
  });
});
