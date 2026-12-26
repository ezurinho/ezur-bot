import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { IChartApi, ISeriesApi } from "lightweight-charts";
import type { RefObject } from "react";

import {
  positionDistancePct,
  positionEntryChip,
  positionEntryTimeLabel,
  positionLevels,
  positionPnlPct,
  positionSideWord,
  positionStopChip,
  positionTargetChip,
  positionUnitsLabel,
  stackChips,
} from "../chart/positionOverlay";
import { PositionLayer } from "../components/PositionLayer";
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

import { UiModeProvider } from "../mode";
import { ThemeProvider } from "../theme";
import { ToastProvider } from "../toast";
import { ChartPage } from "../pages/Chart";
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

describe("the open position helpers", () => {
  it("reads the three levels and ignores missing ones", () => {
    expect(positionLevels(ETH)).toEqual({ entry: 1610.23, stop: 1517.07, target: null });
    expect(positionLevels(WITH_TARGET).target).toBe(1650);
    expect(positionLevels(null)).toEqual({ entry: null, stop: null, target: null });
    expect(positionSideWord(ETH)).toBe("long");
    expect(positionSideWord({ ...ETH, side: "short" })).toBe("short");
  });

  it("writes units without trailing zeros", () => {
    expect(positionUnitsLabel(14)).toBe("14");
    expect(positionUnitsLabel(0.5)).toBe("0.5");
    expect(positionUnitsLabel(1.23456)).toBe("1.2346");
    expect(positionUnitsLabel(0)).toBeNull();
    expect(positionUnitsLabel(null)).toBeNull();
  });

  it("measures the distance from the entry in percent", () => {
    expect(positionDistancePct(1610.23, 1517.07)).toBeCloseTo(-5.786, 2);
    expect(positionDistancePct(1610.23, 1650)).toBeCloseTo(2.47, 2);
    expect(positionDistancePct(0, 10)).toBeNull();
    expect(positionPnlPct(ETH, 1575.46)).toBeCloseTo(-2.16, 2);
    expect(positionPnlPct({ ...ETH, side: "short" }, 1575.46)).toBeCloseTo(2.16, 2);
  });

  it("builds the entry, stop and target chips", () => {
    expect(positionEntryChip(ETH, 1575.46)).toBe(
      "ENTRY 1,610.23 · 14 ETH · -50.94 (-2.2%) · -0.39R",
    );
    expect(positionStopChip(ETH)).toBe("SL 1,517.07 · -5.8%");
    expect(positionTargetChip(ETH)).toBeNull();
    expect(positionTargetChip(WITH_TARGET)).toBe("TP 1,650.00 · +2.5%");
    expect(positionEntryTimeLabel(ETH.opened_ts)).toBe("Dec 25, 12:00 UTC");
    expect(positionEntryTimeLabel(null)).toBeNull();
  });

  it("stacks chips around their lines without covering each other", () => {
    const tops = stackChips(
      [
        { id: "entry", y: 100, height: 24 },
        { id: "stop", y: 104, height: 24 },
      ],
      6,
      300,
    );
    expect(tops.stop).toBeGreaterThanOrEqual(tops.entry + 24 + 6);
    const bottom = stackChips(
      [
        { id: "entry", y: 290, height: 24 },
        { id: "stop", y: 296, height: 24 },
      ],
      6,
      300,
    );
    expect(bottom.stop + 24).toBeLessThanOrEqual(300);
    expect(bottom.entry + 24 + 6).toBeLessThanOrEqual(bottom.stop);
  });
});

function fakeChart(priceY: (price: number) => number | null, timeX: number | null) {
  const chartRef = {
    current: {
      timeScale: () => ({
        timeToCoordinate: () => timeX,
        subscribeVisibleLogicalRangeChange: () => undefined,
        unsubscribeVisibleLogicalRangeChange: () => undefined,
      }),
      subscribeCrosshairMove: () => undefined,
      unsubscribeCrosshairMove: () => undefined,
    } as unknown as IChartApi,
  } as RefObject<IChartApi | null>;
  const priceRef = {
    current: {
      priceToCoordinate: (price: number) => priceY(price),
    } as unknown as ISeriesApi<"Candlestick">,
  } as RefObject<ISeriesApi<"Candlestick"> | ISeriesApi<"Line"> | ISeriesApi<"Area"> | null>;
  const host = document.createElement("div");
  Object.defineProperty(host, "clientWidth", { value: 600 });
  Object.defineProperty(host, "clientHeight", { value: 300 });
  const containerRef = { current: host } as RefObject<HTMLDivElement | null>;
  return { chartRef, priceRef, containerRef };
}

describe("the position layer on the chart", () => {
  it("draws the entry line, the stop line, the shaded zone and the entry flag", () => {
    const refs = fakeChart((price) => (price > 1600 ? 120 : 200), 420);
    const { container } = render(
      <PositionLayer {...refs} position={ETH} last={1575.46} />,
    );
    expect(container.querySelector('[data-position-line="entry"]')).not.toBeNull();
    expect(container.querySelector('[data-position-line="stop"]')).not.toBeNull();
    expect(container.querySelector('[data-position-line="target"]')).toBeNull();
    const zone = container.querySelector('[data-position-zone="stop"]') as HTMLElement;
    expect(zone).not.toBeNull();
    expect(zone.style.top).toBe("120px");
    expect(zone.style.height).toBe("80px");
    expect(screen.getByText("ENTRY 1,610.23 · 14 ETH · -50.94 (-2.2%) · -0.39R")).toBeInTheDocument();
    expect(screen.getByText("SL 1,517.07 · -5.8%")).toBeInTheDocument();
    expect(screen.getByText("Entry · Dec 25, 12:00 UTC")).toBeInTheDocument();
    expect(container.querySelector("[data-position-entry-marker]")).not.toBeNull();
  });

  it("adds the target line and zone when the trade has a target", () => {
    const refs = fakeChart((price) => (price > 1630 ? 80 : price > 1600 ? 150 : 220), 300);
    const { container } = render(
      <PositionLayer {...refs} position={WITH_TARGET} last={1620} />,
    );
    expect(container.querySelector('[data-position-line="target"]')).not.toBeNull();
    expect(container.querySelector('[data-position-zone="target"]')).not.toBeNull();
    expect(screen.getByText("TP 1,650.00 · +2.5%")).toBeInTheDocument();
  });

  it("pins a level that sits outside the visible range to the edge", () => {
    const refs = fakeChart((price) => (price > 1600 ? 120 : 999), 420);
    const { container } = render(
      <PositionLayer {...refs} position={ETH} last={1575.46} />,
    );
    expect(container.querySelector('[data-position-line="stop"]')).toBeNull();
    const pin = container.querySelector('[data-position-pin="stop"]') as HTMLElement;
    expect(pin).not.toBeNull();
    expect(pin.textContent).toContain("↓ SL 1,517.07 · -5.8%");
  });

  it("shows the entry flag at the left edge when the entry is off screen", () => {
    const refs = fakeChart((price) => (price > 1600 ? 120 : 200), -40);
    render(<PositionLayer {...refs} position={ETH} last={1575.46} />);
    expect(screen.getByText("← Entry · Dec 25, 12:00 UTC")).toBeInTheDocument();
  });
});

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

describe("the chart page draws the open trade", () => {
  it("offers a chip to switch to the trade pair and then draws the position", async () => {
    store.snapshot = snapshotWith(ETH);
    api.chart.mockResolvedValue({ primary: "BTC", symbol: "ETH", timeframe: "30m", candles: [] });
    render(
      <ThemeProvider>
        <UiModeProvider>
          <ToastProvider>
            <ChartPage />
          </ToastProvider>
        </UiModeProvider>
      </ThemeProvider>,
    );
    const chip = await screen.findByText("Open ETH long · show on chart");
    expect(screen.getByText("BTC", { selector: "[data-chart-symbol]" })).toBeInTheDocument();
    expect(screen.queryByText(/ETH long/, { selector: "[data-chart-position] *" })).toBeNull();
    fireEvent.click(chip);
    await waitFor(() => {
      expect(screen.getByText("ETH", { selector: "[data-chart-symbol]" })).toBeInTheDocument();
    });
    expect(api.chart).toHaveBeenCalledWith("1m", 500, "ETH");
    expect(screen.getByText("Back to BTC")).toBeInTheDocument();
    const header = document.querySelector("[data-chart-position]") as HTMLElement;
    expect(header.textContent).toContain("ETH long");
    expect(header.textContent).toContain("14 ETH");
    expect(header.textContent).toContain("-50.94");
    expect(header.textContent).toContain("Opened Dec 25, 12:00 UTC");
  });

  it("draws the position on the chart when the trade is already on the primary pair", async () => {
    store.snapshot = snapshotWith({ ...ETH, symbol: "BTC" });
    api.chart.mockResolvedValue({ primary: "BTC", symbol: "BTC", timeframe: "1m", candles: [] });
    render(
      <ThemeProvider>
        <UiModeProvider>
          <ToastProvider>
            <ChartPage />
          </ToastProvider>
        </UiModeProvider>
      </ThemeProvider>,
    );
    await waitFor(() => {
      expect(document.querySelector("[data-chart-position]")).not.toBeNull();
    });
    expect(screen.queryByText(/show on chart/)).toBeNull();
    expect(document.querySelector("[data-chart-position]")?.textContent).toContain("BTC long");
  });
});

describe("the compact chart on the Simple home", () => {
  it("follows the open trade and writes its numbers", async () => {
    api.chart.mockResolvedValue({ primary: "BTC", symbol: "ETH", timeframe: "30m", candles: [] });
    render(
      <ThemeProvider>
        <SimplePositionChart position={ETH} primary="BTC" now={Date.parse("2026-12-26T17:00:00Z")} />
      </ThemeProvider>,
    );
    expect(screen.getByText("Open trade · ETH long")).toBeInTheDocument();
    expect(screen.getByText(/14 ETH · entry 1,610\.23 · stop 1,517\.07/)).toBeInTheDocument();
    expect(screen.getByText("-50.94")).toBeInTheDocument();
    expect(screen.getByText(/Open for 1d 5h/)).toBeInTheDocument();
    await waitFor(() => {
      expect(api.chart).toHaveBeenCalledWith("30m", 200, "ETH");
    });
  });

  it("shows the primary pair when there is no open trade", async () => {
    api.chart.mockResolvedValue({ primary: "BTC", symbol: "BTC", timeframe: "30m", candles: [] });
    render(
      <ThemeProvider>
        <SimplePositionChart position={null} primary="BTC" now={Date.parse("2026-12-26T17:00:00Z")} />
      </ThemeProvider>,
    );
    expect(screen.getByText("BTC chart")).toBeInTheDocument();
    expect(screen.getByText(/No open trade/)).toBeInTheDocument();
    await waitFor(() => {
      expect(api.chart).toHaveBeenCalledWith("30m", 200, "BTC");
    });
  });
});
