import { describe, expect, it } from "vitest";

import { sessionReportFile, sessionReportText } from "../sessionReport";

const recap = {
  total: 3,
  wins: 2,
  losses: 1,
  unmeasured: 0,
  worst: -4,
  best: 12,
  mainReason: "target",
  fees: 3,
  gross: 11,
};

describe("session report", () => {
  it("carries the day, the risk limits and the open position", () => {
    const text = sessionReportText({
      day: "2026-12-15",
      session: { label: "CRYPTO24", utc: "00:00-23:59", local: "01:00-00:59" },
      mode: "paper",
      status: "running",
      recap,
      risk: {
        equity: 25008,
        daily_pnl: 8,
        daily_trades: 3,
        open_risk: 240,
        blocked: false,
        block_reason: null,
        limits: {
          risk_per_trade_pct: 1.06,
          max_daily_loss_pct: 2,
          max_trades_per_day: 8,
        },
      },
      position: {
        symbol: "BTC",
        side: "long",
        units: 256,
        entry_price: 59376.31,
        stop_price: 58437.8,
        target_price: 60340.8,
        unrealized: -14.65,
        r_open: -0.033,
      },
      trades: [
        { closed_ts: "2026-12-15T10:00:00Z", side: "long", exit_reason: "target", pnl_net: 8 },
        { closed_ts: "2026-12-15T09:00:00Z", side: "short", exit_reason: "stop", pnl_net: -4 },
      ],
    });

    expect(text).toContain("ezur bot session report");
    expect(text).toContain("Day: 2026-12-15");
    expect(text).toContain("Session: CRYPTO24");
    expect(text).toContain("Window: 00:00-23:59 UTC (01:00-00:59 local)");
    expect(text).toContain("Engine: running · paper");
    expect(text).toContain("Equity: 25008");
    expect(text).toContain("Daily P&L: +8");
    expect(text).toContain("Daily trades: 3 of 8");
    expect(text).toContain("Open risk: 240");
    expect(text).toContain("Risk per trade: 1.06%");
    expect(text).toContain("Daily loss limit: 2%");
    expect(text).toContain("Status: ok");
    expect(text).toContain("buy BTC 256 units @ 59376.31");
    expect(text).toContain("Stop: 58437.8 · Target: 60340.8");
    expect(text).toContain("Unrealized: -14.65 · R: -0.03");
    expect(text).toContain("Operations: 3");
    expect(text).toContain("Win rate: 67% (2 of 3 measured)");
    expect(text).toContain("Gross: 11");
    expect(text).toContain("Fees: 3");
    expect(text).toContain("Net: 8");
    expect(text).toContain("Most common close: target");
    expect(text).toContain("recent closes");
    expect(text).toMatch(/buy · target · \+8/);
    expect(text).toMatch(/sell · stop · -4/);
    expect(text).toContain("made by ezur");
  });

  it("says none and dash instead of inventing zeros", () => {
    const text = sessionReportText({
      day: "2026-12-15",
      recap: { ...recap, total: 0, wins: 0, losses: 0, unmeasured: 0, fees: 0, gross: 0, best: 0, worst: 0, mainReason: null },
      risk: { equity: 25000, limits: {} },
      position: null,
      trades: [],
    });

    expect(text).toContain("Daily P&L: —");
    expect(text).toContain("Risk per trade: —");
    expect(text).toContain("Daily trades: —");
    expect(text).not.toContain("Engine:");
    expect(text).toContain("No open position");
    expect(text).toContain("Win rate: —");
    expect(text).toContain("Most common close: none");
    expect(text).toContain("No closes recorded for this session.");
  });

  it("names a block reason and caps the close list", () => {
    const trades = Array.from({ length: 25 }, (_, index) => ({
      closed_ts: "2026-12-15T10:00:00Z",
      side: "long",
      exit_reason: "target",
      pnl_net: index + 1,
    }));
    const text = sessionReportText({
      day: "2026-12-15",
      recap: { ...recap, total: 25, wins: 25, losses: 0 },
      risk: { blocked: true, block_reason: "daily_loss_limit", limits: {} },
      trades,
      maxTrades: 3,
    });

    expect(text).toContain("Status: blocked (daily_loss_limit)");
    expect(text).toContain("... 22 older closes not listed");
    expect(text.split("\n").filter((line) => line.startsWith("  - ")).length).toBe(3);
  });

  it("adds journal notes and tags to the closes that have them", () => {
    const text = sessionReportText({
      day: "2026-12-15",
      recap,
      risk: null,
      position: null,
      trades: [
        { id: 7, closed_ts: "2026-12-15T10:00:00Z", side: "long", exit_reason: "target", pnl_net: 8 },
        { id: 8, closed_ts: "2026-12-15T09:00:00Z", side: "short", exit_reason: "stop", pnl_net: -4 },
      ],
      journal: {
        "7": { note: "late entry", tags: ["fomo", "late"] },
        "8": { note: "", tags: [] },
      },
    });
    expect(text).toContain("+8 · note: late entry · tags: fomo, late");
    expect(text).toMatch(/sell · stop · -4$/m);
  });

  it("builds a text file named after the day", () => {
    const { blob, filename } = sessionReportFile({
      day: "2026-12-15",
      recap,
      risk: null,
      position: null,
      trades: [],
      session: null,
    });
    expect(filename).toBe("ezur-session-2026-12-15.txt");
    expect(blob.type).toContain("text/plain");
  });
});
