import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { positionLevelsLine } from "../chart/positionOverlay";
import type { Position } from "../types";

const store = vi.hoisted(() => ({ snapshot: null as unknown }));
const api = vi.hoisted(() => {
  const known: Record<string, ReturnType<typeof vi.fn>> = {
    chart: vi.fn(),
  };
  return new Proxy(known, {
    get(target, key) {
      if (typeof key === "string" && !(key in target)) {
        target[key] = vi.fn().mockResolvedValue(undefined);
      }
      return target[key as string];
    },
  });
});

vi.mock("../store", () => ({
  useStore: () => ({
    snapshot: store.snapshot,
    connection: "open",
    error: null,
    lastUpdate: Date.now(),
    refresh: () => undefined,
  }),
}));
vi.mock("../api", () => ({ api }));
vi.mock("../components/PositionLayer", () => ({
  PositionLayer: () => <div data-position-overlay />,
}));

import { UiModeProvider } from "../mode";
import { ThemeProvider } from "../theme";
import { ToastProvider } from "../toast";
import { ChartPage, requestChartSymbol } from "../pages/Chart";
import { SimplePositionChart } from "../components/SimplePositionChart";

const ETH: Position = {
  symbol: "ETH",
  side: "long",
  units: 14,
  entry_price: 1610.23,
  stop_price: 1517.07,
  target_price: null,
  opened_ts: "2026-12-25T12:00:00+00:00",
  unrealized: -50.94,
  r_open: -0.39,
};

const WITH_TARGET: Position = {
  ...ETH,
  target_price: 1650,
  unrealized: 12.5,
  r_open: 0.4,
};

function snapshotWith(position: Position | null) {
  return {
    status: "running",
    mode: "paper",
    session: { id: "s", label: "CRYPTO24", is_open: true, open_ts: "", close_ts: "", phase: "open" },
    data: { last_bar_ts: "2026-12-26T12:00:00Z", quality: "ok", bars_available: 500 },
    instruments: [{ symbol: "BTC", role: "primary", enabled: true, tick_size: 1, tick_value: 1 }],
    quotes: { BTC: { last: 49376.8, bid: 49376, ask: 49377, change: 1, change_pct: 1, ts: null } },
    chart: {
      primary: "BTC",
      timeframe: "1m",
      timeframes: ["1m", "5m", "15m", "30m"],
      candles: [],
      series: [],
      zones: [],
      markers: [],
    },
    strategy: { id: "s", name: "s", version: "1", state: "working", state_label: "working", phases: [], metrics: {}, signal: null, rejection: null },
    position,
    positions: position ? [position] : [],
    orders: [],
    risk: { equity: 24647, daily_pnl: 0, open_risk: 0, unrealized: 0 },
    stats: {},
    day_stats: {},
    rejections: {},
    settings: {},
    ui: {},
  };
}

function renderChart() {
  return render(
    <ThemeProvider>
      <UiModeProvider>
        <ToastProvider>
          <ChartPage />
        </ToastProvider>
      </UiModeProvider>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  window.localStorage.clear();
  api.chart.mockReset();
  api.chart.mockResolvedValue({ primary: "BTC", symbol: "BTC", timeframe: "1m", candles: [] });
});

describe("the position levels line", () => {
  it("writes the entry, the stop and the target with their distance", () => {
    expect(positionLevelsLine(ETH)).toBe("Entry 1,610.23 · Stop 1,517.07 (-5.8%)");
    expect(positionLevelsLine(WITH_TARGET)).toBe(
      "Entry 1,610.23 · Stop 1,517.07 (-5.8%) · Target 1,650.00 (+2.5%)",
    );
  });
});

describe("the position toggle on the chart", () => {
  it("shows the overlay by default and hides it when the toggle is off", async () => {
    store.snapshot = snapshotWith({ ...ETH, symbol: "BTC" });
    renderChart();
    await waitFor(() => {
      expect(document.querySelector("[data-position-overlay]")).not.toBeNull();
    });
    const toggle = document.querySelector('[data-chart-toggle="position"]') as HTMLElement;
    expect(toggle).not.toBeNull();
    expect(toggle.textContent).toBe("position");
    fireEvent.click(toggle);
    await waitFor(() => {
      expect(document.querySelector("[data-position-overlay]")).toBeNull();
    });
    expect(document.querySelector("[data-chart-position]")).not.toBeNull();
    fireEvent.click(toggle);
    await waitFor(() => {
      expect(document.querySelector("[data-position-overlay]")).not.toBeNull();
    });
  });

  it("hides the toggle when there is no open trade on the chart", async () => {
    store.snapshot = snapshotWith(null);
    renderChart();
    await waitFor(() => {
      expect(api.chart).toHaveBeenCalled();
    });
    expect(document.querySelector('[data-chart-toggle="position"]')).toBeNull();
  });

  it("writes the stop and target distance in the position header", async () => {
    store.snapshot = snapshotWith({ ...WITH_TARGET, symbol: "BTC" });
    renderChart();
    await waitFor(() => {
      expect(document.querySelector("[data-chart-position-levels]")).not.toBeNull();
    });
    const levels = document.querySelector("[data-chart-position-levels]") as HTMLElement;
    expect(levels.textContent).toBe(
      "Entry 1,610.23 · Stop 1,517.07 (-5.8%) · Target 1,650.00 (+2.5%)",
    );
  });
});

describe("the chart opens on the pair the Simple home asks for", () => {
  it("starts on the requested symbol", async () => {
    store.snapshot = snapshotWith(ETH);
    requestChartSymbol("ETH");
    renderChart();
    await waitFor(() => {
      expect(screen.getByText("ETH", { selector: "[data-chart-symbol]" })).toBeInTheDocument();
    });
    expect(api.chart).toHaveBeenCalledWith("1m", 500, "ETH");
    expect(screen.queryByText("Open ETH long · show on chart")).toBeNull();
  });
});

describe("the Full chart link on the Simple home", () => {
  it("asks for the chart of the trade pair", async () => {
    api.chart.mockResolvedValue({ primary: "BTC", symbol: "ETH", timeframe: "30m", candles: [] });
    const onOpenChart = vi.fn();
    render(
      <ThemeProvider>
        <SimplePositionChart
          position={ETH}
          primary="BTC"
          now={Date.parse("2026-12-26T17:00:00Z")}
          onOpenChart={onOpenChart}
        />
      </ThemeProvider>,
    );
    const button = await screen.findByText("Full chart");
    fireEvent.click(button);
    expect(onOpenChart).toHaveBeenCalledWith("ETH");
  });

  it("is not drawn when the home cannot open the chart", async () => {
    api.chart.mockResolvedValue({ primary: "BTC", symbol: "BTC", timeframe: "30m", candles: [] });
    render(
      <ThemeProvider>
        <SimplePositionChart position={null} primary="BTC" now={Date.parse("2026-12-26T17:00:00Z")} />
      </ThemeProvider>,
    );
    await waitFor(() => {
      expect(api.chart).toHaveBeenCalled();
    });
    expect(screen.queryByText("Full chart")).toBeNull();
  });

  it("shows the target in the line and the legend when the trade has one", async () => {
    api.chart.mockResolvedValue({ primary: "BTC", symbol: "ETH", timeframe: "30m", candles: [] });
    render(
      <ThemeProvider>
        <SimplePositionChart
          position={WITH_TARGET}
          primary="BTC"
          now={Date.parse("2026-12-26T17:00:00Z")}
        />
      </ThemeProvider>,
    );
    expect(screen.getByText(/· target 1,650\.00/)).toBeInTheDocument();
    const legend = document.querySelector(".home-position-chart-legend") as HTMLElement;
    expect(legend.textContent).toContain("Entry");
    expect(legend.textContent).toContain("Stop");
    expect(legend.textContent).toContain("Target");
  });
});
