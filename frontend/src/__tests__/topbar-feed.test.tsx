import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { SnapshotData } from "../types";

vi.mock("../api", () => ({
  api: { update: () => new Promise(() => undefined) },
}));

import { TopBar } from "../components/TopBar";
import { UiModeProvider } from "../mode";
import { ThemeProvider } from "../theme";

function snapshot(lastBarTs: string | null): SnapshotData {
  return {
    status: "running",
    mode: "paper",
    session: null,
    data: { provider: "okx", quality: "ok", last_bar_ts: lastBarTs, staleness_ms: null, bars_available: 0 },
    instruments: [],
    quotes: {},
    chart: { primary: "BTC", timeframe: "5m", timeframes: ["5m"], candles: [], series: [], zones: [], markers: [] },
    strategy: { id: "x", name: "X", version: "1.0.0", state: "scanning", state_label: "Waiting", phases: [], metrics: {}, signal: null, rejection: null },
    position: null,
    orders: [],
    risk: { equity: 25000, open_risk: 0, daily_pnl: 0, daily_trades: 0, blocked: false, block_reason: null, block_count: 0, limits: {} },
    stats: { equity: [], closed: { trades: 0, wins: 0, losses: 0, profit_factor: null, expectancy_r: null } },
    day_stats: { trades: 0, wins: 0, losses: 0, pnl: 0, consecutive_losses: 0 },
    settings: {},
    ui: { panels: [], theme: "dark", locale: "es" },
  } as unknown as SnapshotData;
}

function renderBar(data: SnapshotData, lastUpdateMs: number | null = null) {
  return render(
    <ThemeProvider>
      <UiModeProvider>
        <TopBar
          snapshot={data}
          connection="open"
          lastUpdateMs={lastUpdateMs}
          onOpenPalette={() => undefined}
        />
      </UiModeProvider>
    </ThemeProvider>,
  );
}

describe("the essential top bar and an empty feed", () => {
  it("shows that no candle arrived, even with the socket open", () => {
    renderBar(snapshot(null));
    expect(screen.getByText("online")).toBeInTheDocument();
    expect(screen.getByText("no data")).toBeInTheDocument();
  });

  it("keeps the chip out of the way when the feed is live", () => {
    renderBar(snapshot(new Date().toISOString()));
    expect(screen.queryByText("no data")).not.toBeInTheDocument();
  });

  it("says how long the open socket has been silent", () => {
    renderBar(snapshot(new Date().toISOString()), Date.now() - 120_000);
    expect(screen.getByText("last data 2 min ago")).toBeInTheDocument();
  });

  it("says nothing when snapshots keep arriving", () => {
    renderBar(snapshot(new Date().toISOString()), Date.now());
    expect(screen.queryByText(/last data/)).not.toBeInTheDocument();
  });
});
