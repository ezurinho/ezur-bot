import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { SnapshotData } from "../types";

vi.mock("../api", () => ({
  api: { update: () => new Promise(() => undefined) },
}));

import { TopBar } from "../components/TopBar";
import { UiModeProvider } from "../mode";
import { ThemeProvider } from "../theme";

function snapshot(provider: string): SnapshotData {
  return {
    status: "running",
    mode: "paper",
    session: null,
    data: {
      provider,
      quality: "ok",
      last_bar_ts: new Date().toISOString(),
      staleness_ms: null,
      bars_available: 10,
    },
    instruments: [],
    quotes: {},
    chart: {
      primary: "BTC",
      timeframe: "5m",
      timeframes: ["5m"],
      candles: [],
      series: [],
      zones: [],
      markers: [],
    },
    strategy: {
      id: "x",
      name: "X",
      version: "1.0.0",
      state: "scanning",
      state_label: "Waiting",
      phases: [],
      metrics: {},
      signal: null,
      rejection: null,
    },
    position: null,
    orders: [],
    risk: {
      equity: 25000,
      open_risk: 0,
      daily_pnl: 0,
      daily_trades: 0,
      blocked: false,
      block_reason: null,
      block_count: 0,
      limits: {},
    },
    stats: { equity: [], closed: { trades: 0, wins: 0, losses: 0, profit_factor: null, expectancy_r: null } },
    day_stats: { trades: 0, wins: 0, losses: 0, pnl: 0, consecutive_losses: 0 },
    settings: {},
    ui: { panels: [], theme: "dark", locale: "es" },
  } as unknown as SnapshotData;
}

function renderBar(data: SnapshotData | null) {
  window.localStorage.setItem("ezur.ui.mode", "advanced");
  return render(
    <ThemeProvider>
      <UiModeProvider>
        <TopBar
          snapshot={data}
          connection="open"
          lastUpdateMs={Date.now()}
          onOpenPalette={() => undefined}
        />
      </UiModeProvider>
    </ThemeProvider>,
  );
}

describe("the venue behind the candles", () => {
  it("is named in the advanced header", () => {
    renderBar(snapshot("okx"));
    expect(screen.getByText("okx")).toBeInTheDocument();
    expect(screen.getByText("okx").getAttribute("data-provider")).toBe("okx");
  });

  it("does not invent a venue before the first state", () => {
    renderBar(null);
    expect(screen.queryByText("okx")).not.toBeInTheDocument();
  });
});
