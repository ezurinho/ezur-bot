import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { positionAgeLabel, positionRiskRewardLine } from "../chart/positionOverlay";
import { ACCENT_PRESETS, THEMES } from "../theme";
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
vi.mock("../chart/usePriceChart", () => {
  const series = () => ({ setData: () => undefined, applyOptions: () => undefined });
  return {
    usePriceChart: () => ({
      chartRef: { current: null },
      priceRef: { current: series() },
      volumeRef: { current: series() },
      smaRefs: { current: [series(), series()] },
      fitContent: () => undefined,
      applyRange: () => undefined,
      centerOnTime: () => undefined,
    }),
  };
});

import { UiModeProvider } from "../mode";
import { ThemeProvider } from "../theme";
import { ToastProvider } from "../toast";
import { ChartPage } from "../pages/Chart";
import { ThemePicker } from "../components/ThemePicker";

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

const SHORT: Position = {
  ...ETH,
  side: "short",
  stop_price: 1703.39,
  target_price: 1517.07,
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

describe("the position age and risk lines", () => {
  it("reads the age in minutes, hours and days", () => {
    const opened = "2026-12-25T12:00:00Z";
    expect(positionAgeLabel(opened, Date.parse("2026-12-25T12:45:00Z"))).toBe("45m");
    expect(positionAgeLabel(opened, Date.parse("2026-12-25T15:20:00Z"))).toBe("3h 20m");
    expect(positionAgeLabel(opened, Date.parse("2026-12-26T17:00:00Z"))).toBe("1d 5h");
    expect(positionAgeLabel(opened, Date.parse("2026-12-25T11:00:00Z"))).toBeNull();
    expect(positionAgeLabel("nope", Date.parse("2026-12-26T17:00:00Z"))).toBeNull();
  });

  it("writes the risk and the reward with the R multiple", () => {
    expect(positionRiskRewardLine(ETH)).toBe("Risk -5.8% · no target");
    expect(positionRiskRewardLine(WITH_TARGET)).toBe("Risk -5.8% · Reward +2.5% (0.4R)");
    expect(positionRiskRewardLine(SHORT)).toBe("Risk +5.8% · Reward -5.8% (1.0R)");
  });
});

describe("the position header on the chart", () => {
  it("shows the risk line, the age and the Center entry button", async () => {
    store.snapshot = snapshotWith({ ...WITH_TARGET, symbol: "BTC" });
    api.chart.mockResolvedValue({
      primary: "BTC",
      symbol: "BTC",
      timeframe: "1m",
      candles: [
        { t: "2026-12-25T00:00:00Z", o: 1600, h: 1610, l: 1590, c: 1605, v: 10 },
        { t: "2026-12-26T12:00:00Z", o: 1605, h: 1620, l: 1600, c: 1615, v: 12 },
      ],
    });
    renderChart();
    await waitFor(() => {
      expect(document.querySelector("[data-chart-position-risk]")).not.toBeNull();
    });
    expect(document.querySelector("[data-chart-position-risk]")?.textContent).toBe(
      "Risk -5.8% · Reward +2.5% (0.4R)",
    );
    expect(document.querySelector("[data-chart-position-age]")?.textContent).toContain("Opened Dec 25, 12:00 UTC");
    expect(document.querySelector("[data-chart-entry-center]")?.textContent).toBe("Center entry");
  });

  it("offers Show entry when the entry is older than the loaded candles", async () => {
    store.snapshot = snapshotWith({ ...ETH, symbol: "BTC" });
    renderChart();
    await waitFor(() => {
      expect(document.querySelector("[data-chart-entry-jump]")).not.toBeNull();
    });
    expect(document.querySelector("[data-chart-entry-center]")).toBeNull();
    fireEvent.click(document.querySelector("[data-chart-entry-jump]") as HTMLElement);
    await waitFor(() => {
      expect(api.chart).toHaveBeenCalledWith("30m", 500, "BTC");
    });
  });
});

describe("the chart palette tokens", () => {
  it("defines the chart colors for every theme", () => {
    const css = readFileSync(resolve(process.cwd(), "src", "styles.css"), "utf-8");
    for (const theme of THEMES) {
      const head = theme.id === "rgb" ? ':root[data-theme="rgb"] {' : `[data-theme="${theme.id}"] {`;
      const start = css.indexOf(head);
      expect(start).toBeGreaterThanOrEqual(0);
      const block = css.slice(start, css.indexOf("\n}", start));
      for (const token of ["--chart-up", "--chart-down", "--chart-grid", "--chart-axis", "--chart-crosshair", "--chart-volume-up", "--chart-volume-down"]) {
        expect(block).toContain(`${token}:`);
      }
    }
  });

  it("adds the violet and mint accents after the original presets", () => {
    expect(ACCENT_PRESETS.slice(0, 4).map((item) => item.value)).toEqual(["#ff6b2c", "#ffb454", "#3ddc97", "#6fd3ff"]);
    expect(ACCENT_PRESETS.map((item) => item.label)).toContain("violet");
    expect(ACCENT_PRESETS.map((item) => item.label)).toContain("mint");
  });
});

describe("the theme picker preview", () => {
  it("draws a small chart preview for every theme", async () => {
    render(
      <ThemeProvider>
        <ThemePicker />
      </ThemeProvider>,
    );
    fireEvent.click(screen.getByRole("button", { name: /Theme:/ }));
    await waitFor(() => {
      expect(document.querySelectorAll("[data-theme-preview]").length).toBe(THEMES.length);
    });
    expect(document.querySelector('[data-theme-preview="wraith"]')).not.toBeNull();
    expect(document.querySelector('[data-theme-preview="daylight"]')).not.toBeNull();
  });
});
