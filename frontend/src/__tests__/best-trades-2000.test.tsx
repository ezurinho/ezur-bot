import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { BestTrades, bestAndWorst } from "../components/BestTrades";

const TRADES = [
  { symbol: "BTC", side: "long", pnl_net: 120, r_multiple: 1.2, closed_ts: "2026-01-02T00:00:00Z" },
  { symbol: "ETH", side: "short", pnl_net: -80, r_multiple: -0.8, closed_ts: "2026-01-05T00:00:00Z" },
  { symbol: "SOL", side: "long", pnl_net: 400, r_multiple: 4.0, closed_ts: "2026-01-09T00:00:00Z" },
  { symbol: "XRP", side: "long", pnl_net: -250, r_multiple: -2.5, closed_ts: "2026-01-11T00:00:00Z" },
  { symbol: "ADA", side: "short", pnl_net: 30, r_multiple: 0.3, closed_ts: "2026-01-12T00:00:00Z" },
];

describe("the best and worst trades", () => {
  it("sorts the winners and the losers by money", () => {
    const { best, worst } = bestAndWorst(TRADES);
    expect(best.map((row) => row.symbol)).toEqual(["SOL", "BTC", "ADA"]);
    expect(worst.map((row) => row.symbol)).toEqual(["XRP", "ETH"]);
    expect(best[0].pnl).toBe(400);
  });

  it("skips rows without a measured result", () => {
    const { best } = bestAndWorst([{ symbol: "BTC", closed_ts: "2026-01-01T00:00:00Z" }]);
    expect(best).toEqual([]);
  });

  it("renders the two lists", () => {
    const view = render(<BestTrades trades={TRADES} />);
    expect(view.container.querySelectorAll("[data-best-trade]").length).toBe(5);
    expect(view.container.textContent).toContain("SOL buy");
    expect(view.container.textContent).toContain("XRP buy");
  });

  it("says when there is nothing to show", () => {
    const view = render(<BestTrades trades={[]} />);
    expect(view.container.textContent).toContain("No measured closes yet.");
  });
});
