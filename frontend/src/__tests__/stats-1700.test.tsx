import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { yearBookLine, yearRows, yearFactorText, yearDrawdownText, yearReturnText } from "../components/YearBook";
import { gainBuckets, gainDistributionLine } from "../components/GainDistribution";
import { healthRows, SystemHealth } from "../components/SystemHealth";

vi.mock("../api", () => ({
  api: {
    systemAlerts: vi.fn(),
  },
}));

import { api } from "../api";

const TRADES = [
  { closed_ts: "2025-03-01T00:00:00Z", pnl_net: 100, r_multiple: 1.0 },
  { closed_ts: "2025-04-01T00:00:00Z", pnl_net: -50, r_multiple: -0.5 },
  { closed_ts: "2025-05-01T00:00:00Z", pnl_net: -200, r_multiple: -2.0 },
  { closed_ts: "2026-01-01T00:00:00Z", pnl_net: 500, r_multiple: 2.0 },
  { closed_ts: "2026-02-01T00:00:00Z", pnl_net: 25, r_multiple: 0.25 },
];

const ALERTS = {
  status: "ok" as const,
  summary: "Everything looks fine.",
  checked_at: "2026-12-27T01:00:00Z",
  alerts: [],
  checks: {
    engine_status: "running",
    engine_mode: "paper",
    ready: true,
    ready_reasons: [],
    last_bar_age_s: 120,
    feed_status: "ok",
    feed_record_age_s: 60,
    recent_errors: 0,
    recent_error_window_min: 60,
    drawdown_pct: 1.2,
    drawdown_alert_pct: 10,
    notifier_failed: 0,
    notifier_dropped: 0,
  },
};

describe("the year book", () => {
  it("groups the closes by year and walks the equity", () => {
    const rows = yearRows(TRADES, 25000);
    expect(rows).toHaveLength(2);
    expect(rows[0].year).toBe(2025);
    expect(rows[0].trades).toBe(3);
    expect(rows[0].wins).toBe(1);
    expect(rows[0].winRate).toBeCloseTo(1 / 3);
    expect(rows[0].net).toBe(-150);
    expect(rows[0].returnPct).toBeCloseTo((-150 / 25000) * 100);
    expect(rows[0].expectancyR).toBeCloseTo(-0.5);
    expect(rows[0].profitFactor).toBeCloseTo(100 / 250);
    expect(rows[0].drawdownPct).toBeCloseTo((250 / 25100) * 100, 3);
    expect(rows[1].year).toBe(2026);
    expect(rows[1].net).toBe(525);
    expect(rows[1].returnPct).toBeCloseTo((525 / 24850) * 100);
    expect(rows[1].profitFactor).toBe(Infinity);
    expect(yearFactorText(rows[1])).toBe("∞");
  });

  it("writes the lines of a row", () => {
    const rows = yearRows(TRADES, 25000);
    expect(yearReturnText(rows[0])).toBe("-0.60%");
    expect(yearDrawdownText(rows[0])).toBe("-1.0%");
    expect(yearDrawdownText(rows[1])).toBe("none");
    expect(yearBookLine(rows)).toBe("2 years · 5 trades · net +375.00 · 1 of 2 positive");
    expect(yearBookLine([])).toBe("No measured closes yet.");
  });

  it("ignores rows without a result or a close time", () => {
    const rows = yearRows(
      [{ closed_ts: "2025-01-01T00:00:00Z" }, { pnl_net: 10 }, { closed_ts: "nope", pnl_net: 5 }],
      25000,
    );
    expect(rows).toEqual([]);
  });
});

describe("the distribution of gains", () => {
  it("splits the trades by the size of the result", () => {
    const buckets = gainBuckets(TRADES);
    const labels = buckets.map((row) => row.label);
    expect(labels[0]).toBe("up to $50");
    expect(labels[labels.length - 1]).toBe("$1,000 and up");
    const small = buckets.find((row) => row.label === "up to $50")!;
    expect(small.wins).toBe(1);
    expect(small.losses).toBe(0);
    const medium = buckets.find((row) => row.label === "$50 to $100")!;
    expect(medium.losses).toBe(1);
    const big = buckets.find((row) => row.label === "$500 to $1,000")!;
    expect(big.wins).toBe(1);
    const small250 = buckets.find((row) => row.label === "$100 to $250")!;
    expect(small250.losses).toBe(1);
    expect(gainDistributionLine(buckets)).toBe("3 wins and 2 losses · net +375.00");
  });

  it("says so when there is nothing to show", () => {
    expect(gainDistributionLine(gainBuckets([]))).toBe("No measured closes yet.");
  });
});

describe("the system health card", () => {
  beforeEach(() => {
    (api.systemAlerts as ReturnType<typeof vi.fn>).mockReset();
  });

  it("turns the checks into rows", () => {
    const rows = healthRows(ALERTS);
    expect(rows.map((row) => row.key)).toEqual(["engine", "ready", "feed", "errors", "drawdown"]);
    expect(rows[0].value).toBe("running · paper");
    expect(rows[0].tone).toBe("good");
    expect(rows[1].tone).toBe("good");
    expect(rows[2].tone).toBe("good");
    expect(rows[3].tone).toBe("good");
    expect(rows[4].tone).toBe("good");
    expect(healthRows(null)).toEqual([]);
  });

  it("marks a broken check as a problem", () => {
    const rows = healthRows({
      ...ALERTS,
      checks: {
        ...ALERTS.checks,
        engine_status: "stopped",
        ready: false,
        ready_reasons: ["feed stale"],
        feed_status: "stale",
        recent_errors: 12,
        drawdown_pct: 12,
      },
    });
    expect(rows[0].tone).toBe("bad");
    expect(rows[1].value).toBe("feed stale");
    expect(rows[1].tone).toBe("warn");
    expect(rows[2].tone).toBe("bad");
    expect(rows[3].tone).toBe("bad");
    expect(rows[4].tone).toBe("bad");
  });

  it("renders the card with the status and the rows", async () => {
    (api.systemAlerts as ReturnType<typeof vi.fn>).mockResolvedValue(ALERTS);
    render(<SystemHealth />);
    await waitFor(() => {
      expect(document.querySelector("[data-system-health]")).not.toBeNull();
    });
    expect(document.querySelector("[data-health-badge]")?.textContent).toBe("all clear");
    expect(document.querySelector("[data-health-row='engine']")?.textContent).toContain("running");
    expect(document.querySelector("[data-health-summary]")?.textContent).toBe("Everything looks fine.");

    (api.systemAlerts as ReturnType<typeof vi.fn>).mockResolvedValue({
      ...ALERTS,
      status: "critical",
      alerts: [{ id: "a1", severity: "critical", title: "Engine stopped", detail: "no ticks" }],
    });
    render(<SystemHealth />);
    await waitFor(() => {
      expect(document.querySelector("[data-health-status='critical']")).not.toBeNull();
    });
    expect(screen.getAllByText("Engine stopped").length).toBeGreaterThan(0);
  });
});
