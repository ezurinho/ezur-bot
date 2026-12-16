import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  systemAlerts: vi.fn(),
  ackSystemAlert: vi.fn(),
}));

vi.mock("../api", () => ({ api }));

import { alertsHistoryCsv, SystemAlertsCard, thresholdPreview } from "../components/SystemAlerts";

const historyEntry = {
  id: "feed_stale",
  severity: "critical" as const,
  title: "market feed stale",
  detail: "no new candle for 1900 s",
  first_seen: "2026-12-16T06:00:00+00:00",
  last_seen: "2026-12-16T06:01:00+00:00",
  resolved_at: "2026-12-16T06:02:00+00:00",
  acked_at: null,
  count: 1,
};

const activeAlert = {
  id: "drawdown",
  severity: "warning" as const,
  title: "drawdown above limit",
  detail: "equity is 6.20% below its peak",
  value: 6.2,
  acked: false,
};

function payload(acked: boolean) {
  return {
    status: "critical" as const,
    summary: "2 active alerts",
    checked_at: "2026-12-16T06:00:00+00:00",
    alerts: [
      { ...activeAlert, acked },
      {
        id: "feed_stale",
        severity: "critical" as const,
        title: "market feed stale",
        detail: "no new candle for 1900 s",
        value: 1900,
        acked: false,
      },
    ],
    history: [{ ...historyEntry, acked_at: acked ? "2026-12-16T06:01:00+00:00" : null }],
    checks: {
      engine_status: "running",
      engine_mode: "paper",
      ready: false,
      ready_reasons: ["feed_stale"],
      last_bar_age_s: 1900,
      feed_status: "ok",
      feed_record_age_s: 10,
      recent_errors: 0,
      recent_error_window_min: 15,
      drawdown_pct: 6.2,
      drawdown_alert_pct: 5.0,
      notifier_failed: 0,
      notifier_dropped: 0,
    },
  };
}

describe("alertsHistoryCsv", () => {
  it("exports one header plus one row per history entry", () => {
    const csv = alertsHistoryCsv([historyEntry]);
    expect(csv.split("\n")[0]).toBe(
      "id,severity,title,state,count,first_seen,last_seen,resolved_at,acked_at,detail",
    );
    expect(csv).toContain("feed_stale,critical,market feed stale,resolved,1,");
    expect(csv).toContain("2026-12-16T06:02:00+00:00");
  });
});

describe("thresholdPreview", () => {
  it("names the state the current drawdown would reach under the typed thresholds", () => {
    expect(thresholdPreview(6.2, 5, 10)).toBe("at 6.20% drawdown: alert (not saved)");
    expect(thresholdPreview(12, 5, 10)).toBe("at 12.00% drawdown: critical (not saved)");
    expect(thresholdPreview(2, 5, 10)).toBe("at 2.00% drawdown: below alert (not saved)");
    expect(thresholdPreview(-6.2, 7.5, 14)).toBe("at 6.20% drawdown: below alert (not saved)");
    expect(thresholdPreview(6.2, 12, 10)).toBe("critical must be above alert");
    expect(thresholdPreview(6.2, 0, 10)).toBe("alert must be 0-50%");
    expect(thresholdPreview(null, 5, 10)).toBe("no closed drawdown reading yet");
  });
});

describe("SystemAlertsCard", () => {
  beforeEach(() => {
    api.systemAlerts.mockReset();
    api.ackSystemAlert.mockReset();
  });

  it("acknowledges an active alert, keeps it visible and reloads the history", async () => {
    api.systemAlerts
      .mockResolvedValueOnce(payload(false))
      .mockResolvedValueOnce(payload(true));
    api.ackSystemAlert.mockResolvedValue({
      acked: 1,
      id: "drawdown",
      acked_at: "2026-12-16T06:01:00+00:00",
    });

    const { unmount } = render(<SystemAlertsCard />);
    await screen.findByText("drawdown above limit");
    fireEvent.click(screen.getAllByRole("button", { name: "ack" })[0]);

    await waitFor(() => expect(api.ackSystemAlert).toHaveBeenCalledWith("drawdown"));
    await waitFor(() => expect(screen.getByText("acked")).toBeTruthy());
    expect(screen.getByText("drawdown above limit")).toBeTruthy();
    expect(screen.getByText(/recent alerts · 1/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "export csv" })).toBeTruthy();
    unmount();
  });

  it("shows the history with resolved state and no export when there are no alerts", async () => {
    api.systemAlerts.mockResolvedValueOnce({
      ...payload(false),
      status: "ok",
      summary: "all systems normal",
      alerts: [],
    });
    const { unmount } = render(<SystemAlertsCard />);
    await screen.findByText("all systems normal");
    expect(screen.getByText("recent alerts · 1")).toBeTruthy();
    expect(screen.getByText("resolved")).toBeTruthy();
    unmount();
  });
});
