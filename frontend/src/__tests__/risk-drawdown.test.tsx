import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  riskDrawdown: vi.fn(),
}));

vi.mock("../api", () => ({ api }));

import { comparisonJson } from "../components/StrategyCompare";
import { RiskDrawdownCard } from "../components/RiskDrawdown";

const payload = {
  status: "attention" as const,
  generated_at: "2026-12-16T10:00:00+00:00",
  mode: "paper",
  engine_status: "running",
  blocked: false,
  points: 3,
  equity: 95000,
  peak_equity: 100000,
  current_drawdown_pct: -5,
  max_drawdown_pct: 9,
  max_drawdown_usd: 9000,
  recovery_pct: 5.26,
  underwater: true,
  worst_periods: [
    {
      depth_pct: 9,
      peak_equity: 100000,
      trough_equity: 91000,
      peak_ts: "2026-12-16T10:00:00+00:00",
      trough_ts: "2026-12-16T10:05:00+00:00",
      recovered: false,
      duration_s: 300,
      recovery_s: null,
    },
  ],
  drawdown_alert_pct: 5,
  drawdown_critical_pct: 10,
  curve: [
    { ts: "2026-12-16T10:00:00+00:00", equity: 100000, peak: 100000, drawdown_pct: 0 },
    { ts: "2026-12-16T10:05:00+00:00", equity: 91000, peak: 100000, drawdown_pct: -9 },
    { ts: "2026-12-16T10:10:00+00:00", equity: 95000, peak: 100000, drawdown_pct: -5 },
  ],
  risk: {
    equity: 95000,
    open_risk: 250,
    open_risk_pct: 0.26,
    daily_pnl: -300,
    daily_trades: 1,
    daily_loss_limit: 750,
    daily_loss_used: 300,
    daily_loss_pct_used: 40,
    trades_pct_used: 33.3,
    risk_per_trade_pct: 1,
    max_daily_loss_pct: 3,
    max_trades_per_day: 3,
    max_drawdown_limit_pct: 0,
    initial_capital: 25000,
    consecutive_losses: 1,
    no_trade_after_consecutive_losses: 0,
  },
  auto_preset: {
    risk_per_trade_pct: 0.5,
    max_daily_loss_pct: 2,
    max_trades_per_day: 2,
    no_trade_after_consecutive_losses: 0,
    cooldown_minutes: 0,
    max_concurrent_positions: 1,
    reasons: ["no history yet: small size until there is a sample"],
  },
  note: "paper/realized equity curve · read-only · not a live order or a recommendation",
};

describe("RiskDrawdownCard", () => {
  beforeEach(() => {
    api.riskDrawdown.mockReset();
    api.riskDrawdown.mockResolvedValue(payload);
  });

  it("shows drawdown, limits and the auto preset and refreshes", async () => {
    render(<RiskDrawdownCard />);
    await waitFor(() => expect(screen.getByText("current drawdown")).toBeTruthy());
    expect(screen.getByText("-5.0%")).toBeTruthy();
    expect(screen.getByText("9.0%")).toBeTruthy();
    expect(screen.getByText(/9,000 USD/)).toBeTruthy();
    expect(screen.getByText("250")).toBeTruthy();
    expect(screen.getByText("40.0%")).toBeTruthy();
    expect(screen.getByText(/auto preset: no history yet/)).toBeTruthy();
    expect(screen.getByText(/auto 0.5% risk/)).toBeTruthy();
    expect(screen.getByText(/needs \+5.26% to recover peak 100,000/)).toBeTruthy();
    expect(screen.getByText("worst periods")).toBeTruthy();
    expect(screen.getByText(/-9.0%/)).toBeTruthy();
    expect(screen.getByText(/open 5m/)).toBeTruthy();
    expect(document.querySelector("[data-risk-drawdown]")?.getAttribute("data-status")).toBe("attention");
    expect(document.querySelector("[data-risk-drawdown] svg")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "refresh" }));
    await waitFor(() => expect(api.riskDrawdown).toHaveBeenCalledTimes(2));
  });

  it("shows an error state and keeps the card usable", async () => {
    api.riskDrawdown.mockRejectedValue(new Error("risk endpoint unavailable"));
    render(<RiskDrawdownCard />);
    await waitFor(() => expect(screen.getByText(/check failed · risk endpoint unavailable/)).toBeTruthy());
    expect(document.querySelector("[data-risk-drawdown]")?.getAttribute("data-status")).toBe("attention");
  });

  it("downloads the risk json export for the selected window", async () => {
    const originalFetch = globalThis.fetch;
    const originalCreate = URL.createObjectURL;
    const originalRevoke = URL.revokeObjectURL;
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      text: async () => JSON.stringify({ format: "ezur-bot.risk-drawdown.v1", current_drawdown_pct: -5 }),
    });
    globalThis.fetch = fetchMock as never;
    URL.createObjectURL = vi.fn(() => "blob:risk");
    URL.revokeObjectURL = vi.fn();
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    try {
      render(<RiskDrawdownCard />);
      await waitFor(() => expect(screen.getByText("current drawdown")).toBeTruthy());
      fireEvent.click(screen.getByRole("button", { name: "export json" }));
      await waitFor(() => expect(fetchMock).toHaveBeenCalledWith("/api/dashboard/risk/export?format=json&window=all"));
      expect(click).toHaveBeenCalled();
      expect(document.querySelector("[data-risk-json]")).toBeTruthy();
      expect(document.querySelector("[data-risk-export-error]")).toBeNull();
    } finally {
      click.mockRestore();
      globalThis.fetch = originalFetch;
      URL.createObjectURL = originalCreate;
      URL.revokeObjectURL = originalRevoke;
    }
  });
});

describe("comparisonJson", () => {
  it("writes a stable versioned payload with every row", () => {
    const data = {
      dataset: { name: "BTC_1m.csv", label: "data/BTC_1m.csv", id: "seed", rows: 420, note: "seed" },
      active: "reference",
      generated_at: "2026-12-16T10:00:00+00:00",
      rows: [
        {
          strategy_id: "reference",
          strategy_version: "0.1.0",
          active: true,
          trades: 12,
          metrics: { trades: 12, win_rate: 0.58 },
          gates: { verdict: "fail", failed: ["G5"], not_measured: [] },
          equity: [0, 10],
        },
      ],
    };
    const text = comparisonJson(data as never);
    const parsed = JSON.parse(text);
    expect(parsed.format).toBe("ezur-bot.strategy-comparison.v1");
    expect(parsed.active).toBe("reference");
    expect(parsed.rows).toHaveLength(1);
    expect(text.endsWith("\n")).toBe(true);
    expect(comparisonJson(data as never)).toBe(text);
  });
});
