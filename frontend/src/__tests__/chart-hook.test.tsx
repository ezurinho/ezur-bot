import { act, render, screen } from "@testing-library/react";
import { useEffect, useRef } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { LogicalRange } from "lightweight-charts";
import type { PriceChart } from "../chart/usePriceChart";

const chart = vi.hoisted(() => {
  const fitContent = vi.fn();
  const setVisibleLogicalRange = vi.fn();
  const visible = { current: null as { from: number; to: number } | null };
  const series = () => ({
    priceScale: () => ({ applyOptions: vi.fn() }),
    setData: vi.fn(),
    applyOptions: vi.fn(),
  });
  const api = {
    addCandlestickSeries: vi.fn(series),
    addLineSeries: vi.fn(series),
    addAreaSeries: vi.fn(series),
    addHistogramSeries: vi.fn(series),
    timeScale: () => ({
      fitContent,
      setVisibleLogicalRange,
      getVisibleLogicalRange: () => visible.current,
    }),
    subscribeCrosshairMove: vi.fn(),
    remove: vi.fn(),
    resize: vi.fn(),
  };
  return { api, fitContent, setVisibleLogicalRange, visible };
});

vi.mock("lightweight-charts", () => ({
  createChart: vi.fn(() => chart.api),
}));

class ResizeObserverStub {
  observe() {}
  disconnect() {}
}
vi.stubGlobal("ResizeObserver", ResizeObserverStub);
vi.stubGlobal("matchMedia", () => ({
  matches: false,
  addEventListener() {},
  removeEventListener() {},
}));

import { usePriceChart } from "../chart/usePriceChart";

function Harness({ ready }: { ready: (value: PriceChart) => void }) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const value = usePriceChart({
    containerRef,
    theme: "wraith",
    accentOverride: null,
    chartType: "candles",
    grid: true,
    onHover: () => {},
  });
  useEffect(() => ready(value), [ready, value]);
  return <div ref={containerRef} data-testid="chart-host" />;
}

describe("price chart range behavior", () => {
  beforeEach(() => {
    chart.fitContent.mockClear();
    chart.setVisibleLogicalRange.mockClear();
  });

  it("fits after a plain click and keeps the window after a drag or wheel", () => {
    let value: PriceChart | null = null;
    render(<Harness ready={(next) => { value = next; }} />);
    const host = screen.getByTestId("chart-host");
    const range = { from: 5, to: 40 } as unknown as LogicalRange;

    host.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, clientX: 100 }));
    window.dispatchEvent(new MouseEvent("pointerup", { bubbles: true, clientX: 100 }));
    act(() => value!.applyRange(20));
    expect(chart.fitContent).toHaveBeenCalledTimes(1);
    expect(chart.setVisibleLogicalRange).not.toHaveBeenCalled();

    chart.fitContent.mockClear();
    host.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, clientX: 100 }));
    window.dispatchEvent(new MouseEvent("pointermove", { bubbles: true, clientX: 120 }));
    chart.visible.current = range;
    act(() => value!.applyRange(21));
    expect(chart.setVisibleLogicalRange).toHaveBeenCalledWith(range);
    expect(chart.fitContent).not.toHaveBeenCalled();

    act(() => value!.fitContent());
    chart.fitContent.mockClear();
    chart.setVisibleLogicalRange.mockClear();
    host.dispatchEvent(new Event("wheel", { bubbles: true }));
    chart.visible.current = range;
    act(() => value!.applyRange(22));
    expect(chart.setVisibleLogicalRange).toHaveBeenCalledWith(range);
    expect(chart.fitContent).not.toHaveBeenCalled();
  });
});
