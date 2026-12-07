import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { SnapshotData } from "../types";

vi.mock("../api", () => ({
  api: { events: () => Promise.resolve([]) },
}));

import { BlockedBanner } from "../components/BlockedBanner";

function snapshot(blocked: boolean, reason: string | null): SnapshotData {
  return {
    risk: {
      equity: 25000,
      open_risk: 55,
      daily_pnl: 0,
      daily_trades: 2,
      blocked,
      block_reason: reason,
      block_count: blocked ? 1 : 0,
      limits: { loss_streak_cooldown_min: 45 },
    },
    position: blocked ? { symbol: "BTC" } : null,
  } as unknown as SnapshotData;
}

describe("notice why it doesn't work", () => {
  it("having an open position is not seen as a risk block", () => {
    render(<BlockedBanner snapshot={snapshot(true, "position_open")} />);
    expect(screen.getByText("No new entries for now")).toBeInTheDocument();
    expect(screen.queryByText("Active risk lock")).not.toBeInTheDocument();
    expect(screen.getByText(/open trade is closed/)).toBeInTheDocument();
    expect(document.querySelector('[data-why="hold"]')).not.toBeNull();
  });

  it("a real yes brake is announced as a risk block", () => {
    render(<BlockedBanner snapshot={snapshot(true, "daily_loss_limit")} />);
    expect(screen.getByText("Active risk lock")).toBeInTheDocument();
    expect(document.querySelector('[data-why="blocked"]')).not.toBeNull();
  });

  it("the 24-hour rejection count is read in the notice", () => {
    const snap = snapshot(true, "daily_loss_limit");
    snap.risk.rejection_window = 3;
    render(<BlockedBanner snapshot={snap} />);
    expect(screen.getByText("rejections 24h: 3")).toBeInTheDocument();
  });

  it("The last door that I rejected is read in the notice", () => {
    const snap = snapshot(true, "daily_loss_limit");
    snap.risk.rejection_recent = [
      { ts: "2026-01-15T10:00:00Z", code: "cooldown_active", explain: "cooldown" },
    ];
    render(<BlockedBanner snapshot={snap} />);
    expect(screen.getByText(/last rejection: cooldown_active/)).toBeInTheDocument();
    expect(
      document.querySelector('[data-rejection-last="cooldown_active"]'),
    ).not.toBeNull();
  });

  it("the age of the last rejection is read in minutes", () => {
    const snap = snapshot(true, "daily_loss_limit");
    snap.risk.rejection_recent = [
      {
        ts: new Date(Date.now() - 3 * 60_000).toISOString(),
        code: "cooldown_active",
        explain: "cooldown",
      },
    ];
    render(<BlockedBanner snapshot={snap} />);
    expect(
      screen.getByText("last rejection: cooldown_active (3m)"),
    ).toBeInTheDocument();
  });

  it("the age of the last rejection is read in hours", () => {
    const snap = snapshot(true, "daily_loss_limit");
    snap.risk.rejection_recent = [
      {
        ts: new Date(Date.now() - 2 * 3_600_000).toISOString(),
        code: "cooldown_active",
        explain: "cooldown",
      },
    ];
    render(<BlockedBanner snapshot={snap} />);
    expect(
      screen.getByText("last rejection: cooldown_active (2h)"),
    ).toBeInTheDocument();
  });

  it("The age of the last rejection is read in days.", () => {
    const snap = snapshot(true, "daily_loss_limit");
    snap.risk.rejection_recent = [
      {
        ts: new Date(Date.now() - 3 * 86_400_000).toISOString(),
        code: "cooldown_active",
        explain: "cooldown",
      },
    ];
    render(<BlockedBanner snapshot={snap} />);
    expect(
      screen.getByText("last rejection: cooldown_active (3d)"),
    ).toBeInTheDocument();
  });

  it("a broken mark shows the ageless door", () => {
    const snap = snapshot(true, "daily_loss_limit");
    snap.risk.rejection_recent = [
      { ts: "it is not a date", code: "cooldown_active", explain: "cooldown" },
    ];
    render(<BlockedBanner snapshot={snap} />);
    expect(screen.getByText("last rejection: cooldown_active")).toBeInTheDocument();
    expect(screen.queryByText(/cooldown_active \(/)).not.toBeInTheDocument();
  });

  it("without saved rejections it does not invent a door", () => {
    const snap = snapshot(true, "daily_loss_limit");
    snap.risk.rejection_recent = [];
    render(<BlockedBanner snapshot={snap} />);
    expect(screen.queryByText(/last rejection:/)).not.toBeInTheDocument();
  });

  it("an old canceled order is not displayed as a risk alarm", () => {
    render(<BlockedBanner snapshot={snapshot(true, "stale_order")} />);
    expect(screen.getByText("No new entries for now")).toBeInTheDocument();
    expect(document.querySelector('[data-why="hold"]')).not.toBeNull();
  });

  it("An expired sign is not shown as a risk alarm either.", () => {
    render(<BlockedBanner snapshot={snapshot(true, "stale_signal")} />);
    expect(screen.getByText("No new entries for now")).toBeInTheDocument();
    expect(document.querySelector('[data-why="hold"]')).not.toBeNull();
  });

  it("a minimum notional rejection is a hold, not an alarm", () => {
    render(<BlockedBanner snapshot={snapshot(true, "below_min_notional")} />);
    expect(screen.getByText("No new entries for now")).toBeInTheDocument();
    expect(document.querySelector('[data-why="hold"]')).not.toBeNull();
  });

  it("advantage guard teaches hope and cost, not just reason", () => {
    const snap = snapshot(true, "edge_below_cost");
    snap.risk.edge = {
      expectancy_r: 0.03,
      cost_r: 0.049,
      timeframe: "15m",
      scope: "out of sample",
      passes: false,
      reason: null,
      detail: "the measured expectation does not exceed the cost per operation",
    };
    render(<BlockedBanner snapshot={snap} />);
    expect(screen.getByText("Active risk lock")).toBeInTheDocument();
    expect(screen.getByText(/0\.030 R/)).toBeInTheDocument();
    expect(screen.getByText(/0\.049 R/)).toBeInTheDocument();
    expect(document.querySelector('[data-edge="blocked"]')).not.toBeNull();
  });

  it("no lock says it can operate", () => {
    render(<BlockedBanner snapshot={snapshot(false, null)} />);
    expect(screen.getByText("Can operate.")).toBeInTheDocument();
  });
});