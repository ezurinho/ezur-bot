import { describe, expect, it } from "vitest";

import { summarize } from "../pages/SimpleDashboard";

describe("summary of the day with an operation without result", () => {
  it("does not count it as a tie: it separates it and does not add a zero", () => {
    const recap = summarize([
      { pnl_net: 10, exit_reason: "target" },
      { exit_reason: "stop" },
    ]);
    expect(recap.total).toBe(2);
    expect(recap.wins + recap.losses).toBe(1);
    expect(recap.unmeasured).toBe(1);
    expect(recap.best).toBe(10);
    expect(recap.worst).toBe(10);
    expect(recap.gross).toBe(10);
  });

  it("without any measured result it does not invent worse or better", () => {
    const recap = summarize([{ exit_reason: "manual" }]);
    expect(recap.unmeasured).toBe(1);
    expect(recap.wins).toBe(0);
    expect(recap.losses).toBe(0);
    expect(recap.best).toBe(0);
    expect(recap.worst).toBe(0);
    expect(recap.mainReason).toBe("manual");
  });

  it("a missing exit reason is not the most common close", () => {
    const recap = summarize([
      { pnl_net: 1 },
      { pnl_net: 2 },
      { pnl_net: 3, exit_reason: "target" },
    ]);
    expect(recap.mainReason).toBe("target");
    expect(summarize([{ pnl_net: 1 }]).mainReason).toBeNull();
  });

  it("a null pnl_net is also not a tie", () => {
    // Number(null) is 0: without filtering it, the operation was counted as a measurement.
    const recap = summarize([
      { pnl_net: null, exit_reason: "stop" },
      { pnl_net: -4, exit_reason: "stop" },
    ]);
    expect(recap.unmeasured).toBe(1);
    expect(recap.losses).toBe(1);
    expect(recap.wins).toBe(0);
    expect(recap.worst).toBe(-4);
    expect(recap.gross).toBe(-4);
  });
});
describe("summary of the day: net, profit factor and worst losing streak", () => {
  it("adds the net result and divides wins by losses", () => {
    const recap = summarize([
      { pnl_net: 30, exit_reason: "target" },
      { pnl_net: -10, exit_reason: "stop" },
      { pnl_net: -20, exit_reason: "stop" },
      { pnl_net: 20, exit_reason: "target" },
    ]);
    expect(recap.net).toBe(20);
    expect(recap.profitFactor).toBeCloseTo(50 / 30, 5);
    expect(recap.worstStreak).toBe(2);
  });

  it("has no profit factor while no trade lost and no streak of zero", () => {
    const recap = summarize([{ pnl_net: 15 }, { pnl_net: 5 }]);
    expect(recap.net).toBe(20);
    expect(recap.profitFactor).toBeNull();
    expect(recap.worstStreak).toBe(0);
  });

  it("counts the longest run of losses, not the total", () => {
    const recap = summarize([
      { pnl_net: -1 }, { pnl_net: 4 }, { pnl_net: -1 }, { pnl_net: -1 }, { pnl_net: -1 }, { pnl_net: 2 },
    ]);
    expect(recap.worstStreak).toBe(3);
    expect(recap.net).toBe(2);
  });

  it("measures the largest drawdown from the cumulative net result", () => {
    const recap = summarize([
      { pnl_net: 20 }, { pnl_net: -15 }, { pnl_net: -10 }, { pnl_net: 30 }, { pnl_net: -5 },
    ]);
    // Peak 20, trough -5: drop of 25. Then 45 peak and 40 end: drop of 5.
    expect(recap.maxDrawdown).toBe(25);
    const flat = summarize([{ pnl_net: 5 }, { pnl_net: 10 }]);
    expect(flat.maxDrawdown).toBe(0);
  });
});
