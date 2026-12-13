import { describe, expect, it } from "vitest";

import { bestSide, type BucketStats } from "../pages/Stats";

const row = (profitFactor: number, trades: number): BucketStats => ({
  trades,
  win_rate: 50,
  profit_factor: profitFactor,
  expectancy_r: 0,
  pnl_net: 0,
  max_drawdown: 0,
});

describe("bestSide", () => {
  it("names the side with the higher profit factor", () => {
    const best = bestSide({ long: row(1.8, 12), short: row(0.7, 5) });
    expect(best).toEqual({ side: "long", profitFactor: 1.8, trades: 12, net: 0 });
  });

  it("ignores a side with no closed trades", () => {
    const best = bestSide({ long: row(2, 0), short: row(1.1, 4) });
    expect(best?.side).toBe("short");
  });

  it("returns null when no side has a closed trade", () => {
    expect(bestSide({})).toBeNull();
    expect(bestSide({ long: row(2, 0) })).toBeNull();
  });
});
