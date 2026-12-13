import { describe, expect, it } from "vitest";
import { bestSide, bestSideText, type BucketStats } from "../pages/Stats";

const row = (over: Partial<BucketStats> = {}): BucketStats => ({
  trades: 4,
  wins: 4,
  losses: 0,
  win_rate: 1,
  profit_factor: 1,
  expectancy_r: 0.2,
  pnl_net: 10,
  max_drawdown: 1,
  ...over,
});

describe("bestSide", () => {
  it("ranks a lossless side above a finite factor", () => {
    // The table prints ∞ for buy. Treating the stored 1.0 as its factor made
    // sell (2.00) win the label, so the same panel said two different things.
    const best = bestSide({
      sell: row({ wins: 3, losses: 1, profit_factor: 2, pnl_net: 20 }),
      buy: row({ wins: 4, losses: 0, profit_factor: 1, pnl_net: 40 }),
    });
    expect(best?.side).toBe("buy");
    expect(best?.profitFactor).toBe(Infinity);
  });

  it("keeps the ratio's decimals instead of rounding the winner", () => {
    const best = bestSide({
      buy: row({ trades: 5, wins: 4, losses: 1, profit_factor: 1.46 }),
    });
    expect(best?.profitFactor).toBe(1.46);
    expect(bestSideText(best)).toContain("profit factor 1.46");
  });

  it("ignores a side with no trades or no usable factor", () => {
    expect(bestSide({ buy: row({ trades: 0 }) })).toBeNull();
    expect(bestSide({})).toBeNull();
  });
});

describe("bestSideText", () => {
  it("shows the infinite factor and the signed net", () => {
    expect(bestSideText({ side: "long", profitFactor: Infinity, trades: 4, net: 40 })).toBe(
      "buy · profit factor ∞ · 4 trades · net +40.00",
    );
  });

  it("omits a net that was not measured", () => {
    expect(bestSideText({ side: "short", profitFactor: 1.5, trades: 2, net: null })).toBe(
      "sell · profit factor 1.50 · 2 trades",
    );
  });

  it("returns null without a side", () => {
    expect(bestSideText(null)).toBeNull();
  });
});
