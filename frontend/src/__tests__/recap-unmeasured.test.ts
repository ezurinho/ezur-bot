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