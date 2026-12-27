import { useCallback, useEffect, useRef } from "react";
import {
  createChart,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from "lightweight-charts";
import type { MutableRefObject, RefObject } from "react";
import type { ThemeId } from "../theme";
import { createFollowController, resolveRange } from "./follow";

export type ChartType = "candles" | "line" | "area";

/** Bar under the crosshair, or the close when the series has no OHLC. */
export interface HoverBar {
  o?: number;
  h?: number;
  l?: number;
  c: number;
  /** Crosshair position inside the chart, for the floating tooltip. */
  x?: number;
  y?: number;
  /** Bar time, in seconds. */
  t?: number;
}

interface Options {
  containerRef: RefObject<HTMLDivElement | null>;
  theme: ThemeId;
  accentOverride: string | null;
  chartType: ChartType;
  grid: boolean;
  onHover: (bar: HoverBar | null) => void;
}

export interface PriceChart {
  chartRef: RefObject<IChartApi | null>;
  priceRef: RefObject<
    ISeriesApi<"Candlestick"> | ISeriesApi<"Line"> | ISeriesApi<"Area"> | null
  >;
  volumeRef: RefObject<ISeriesApi<"Histogram"> | null>;
  smaRefs: MutableRefObject<(ISeriesApi<"Line"> | null)[]>;
  fitContent: () => void;
  applyRange: (count: number) => void;
  centerOnTime: (ts: number) => void;
}

export function usePriceChart({
  containerRef,
  theme,
  accentOverride,
  chartType,
  grid,
  onHover,
}: Options): PriceChart {
  const chartRef = useRef<IChartApi | null>(null);
  const priceRef = useRef<
    ISeriesApi<"Candlestick"> | ISeriesApi<"Line"> | ISeriesApi<"Area"> | null
  >(null);
  const volumeRef = useRef<ISeriesApi<"Histogram"> | null>(null);
  const smaRefs = useRef<(ISeriesApi<"Line"> | null)[]>([]);
  const follow = useRef(createFollowController());
  const countRef = useRef(0);
  // The chart outlives any one render; a new inline callback must not rebuild it.
  const onHoverRef = useRef(onHover);
  onHoverRef.current = onHover;

  useEffect(() => {
    const host = containerRef.current;
    if (!host) return;
    // A test DOM has no matchMedia or canvas: the card keeps its frame and the
    // page keeps working without a chart.
    if (typeof window.matchMedia !== "function") return;
    const styles = getComputedStyle(document.documentElement);
    const read = (name: string, fallback: string) =>
      styles.getPropertyValue(name).trim() || fallback;
    const accent = read("--accent", "#ff6b2c");
    const good = read("--good", "#3ddc97");
    const bad = read("--bad", "#ff5a6a");
    const line = read("--line", "#2c333a");
    const lineSoft = read("--line-soft", "#20262b");
    const muted = read("--muted", "#908d84");
    const sky = read("--violet", "#6fb8ff");
    const warn = read("--warn", "#ffb454");
    const panel3 = read("--panel-3", "#22272c");
    const chartUp = read("--chart-up", good);
    const chartDown = read("--chart-down", bad);
    const chartGrid = read("--chart-grid", lineSoft);
    const chartAxis = read("--chart-axis", muted);
    const chartCrosshair = read("--chart-crosshair", muted);

    // The page transition can mount this card before it has a size. autoSize
    // waited for a resize that never came, so the canvas stayed at its 300x150
    // default and nothing was painted. Measure, then follow real resizes.
    let chart: IChartApi;
    try {
      chart = createChart(host, {
      width: Math.max(host.clientWidth, 320),
      height: Math.max(host.clientHeight, 260),
      layout: {
        background: { color: "transparent" },
        textColor: chartAxis,
        fontFamily: '"Cascadia Mono", "Cascadia Code", Consolas, ui-monospace, monospace',
        fontSize: 11,
        attributionLogo: false,
      },
      grid: {
        vertLines: { color: grid ? `${chartGrid}cc` : "transparent" },
        horzLines: { color: grid ? `${chartGrid}cc` : "transparent" },
      },
      rightPriceScale: {
        borderColor: line,
        borderVisible: false,
        ticksVisible: false,
        scaleMargins: { top: 0.08, bottom: 0.24 },
      },
      timeScale: {
        borderColor: line,
        borderVisible: false,
        ticksVisible: false,
        timeVisible: true,
        secondsVisible: false,
        rightOffset: 4,
        fixLeftEdge: true,
      },
      crosshair: {
        mode: 0,
        vertLine: { color: `${chartCrosshair}66`, width: 1, style: 3, labelBackgroundColor: panel3 },
        horzLine: { color: `${chartCrosshair}66`, width: 1, style: 3, labelBackgroundColor: panel3 },
      },
      });
    } catch {
      // A test DOM has no canvas or matchMedia: the card keeps its frame and
      // the page keeps working without a chart.
      return;
    }

    const detachFollow = follow.current.attach(host);
    const resize = new ResizeObserver((entries) => {
      const box = entries[0]?.contentRect;
      if (!box || box.width <= 0 || box.height <= 0) return;
      chart.resize(Math.round(box.width), Math.round(box.height));
    });
    resize.observe(host);

    const priceFormat = { type: "price" as const, precision: 2, minMove: 0.01 };
    const series =
      chartType === "candles"
        ? chart.addCandlestickSeries({
            upColor: chartUp,
            downColor: chartDown,
            borderVisible: false,
            wickUpColor: chartUp,
            wickDownColor: chartDown,
            priceLineColor: `${chartAxis}99`,
            priceLineStyle: 2,
            priceLineWidth: 1,
            priceFormat,
          })
        : chartType === "line"
          ? chart.addLineSeries({
              color: accent,
              lineWidth: 2,
              priceLineColor: `${chartAxis}99`,
              priceLineStyle: 2,
              priceLineWidth: 1,
              priceFormat,
            })
          : chart.addAreaSeries({
              lineColor: accent,
              topColor: `${accent}33`,
              bottomColor: `${accent}00`,
              lineWidth: 2,
              priceLineColor: `${chartAxis}99`,
              priceLineStyle: 2,
              priceLineWidth: 1,
              priceFormat,
            });
    series.priceScale().applyOptions({ scaleMargins: { top: 0.08, bottom: 0.24 } });

    const volume = chart.addHistogramSeries({
      priceFormat: { type: "volume" },
      priceScaleId: "",
      lastValueVisible: false,
      priceLineVisible: false,
    });
    volume.priceScale().applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });

    const palette = [sky, warn];
    // Always keep two overlay slots: a change in the strategy metrics must not
    // rebuild the whole chart and throw away the candles already drawn.
    smaRefs.current = [0, 1].map((index) =>
      chart.addLineSeries({
        color: palette[index % palette.length],
        lineWidth: 1,
        priceLineVisible: false,
        lastValueVisible: false,
        crosshairMarkerVisible: false,
      }),
    );

    chart.subscribeCrosshairMove((param) => {
      const active = priceRef.current;
      if (!active || !param.time) {
        onHoverRef.current(null);
        return;
      }
      const data = param.seriesData.get(active as ISeriesApi<"Candlestick">) as
        | { open?: number; high?: number; low?: number; close?: number }
        | { value?: number }
        | undefined;
      if (!data) {
        onHoverRef.current(null);
        return;
      }
      const point = param.point;
      const spot = point ? { x: point.x, y: point.y } : {};
      const time = typeof param.time === "number" ? { t: param.time } : {};
      if (typeof (data as { close?: number }).close === "number") {
        const bar = data as { open?: number; high?: number; low?: number; close: number };
        onHoverRef.current({ o: bar.open, h: bar.high, l: bar.low, c: bar.close, ...spot, ...time });
      } else if (typeof (data as { value?: number }).value === "number") {
        onHoverRef.current({ c: (data as { value: number }).value, ...spot, ...time });
      } else {
        onHoverRef.current(null);
      }
    });

    follow.current.reset();
    countRef.current = 0;
    chartRef.current = chart;
    priceRef.current = series;
    volumeRef.current = volume;

    return () => {
      detachFollow();
      resize.disconnect();
      chart.remove();
      chartRef.current = null;
      priceRef.current = null;
      volumeRef.current = null;
      smaRefs.current = [];
      follow.current.reset();
      countRef.current = 0;
      onHoverRef.current(null);
    };
  }, [theme, chartType, grid, accentOverride, containerRef]);

  const fitContent = useCallback(() => {
    follow.current.reset();
    chartRef.current?.timeScale().fitContent();
  }, []);

  const centerOnTime = useCallback((ts: number) => {
    const scale = chartRef.current?.timeScale();
    if (!scale || !Number.isFinite(ts)) return;
    follow.current.follow = false;
    const range = scale.getVisibleRange();
    const from = range ? Number(range.from) : NaN;
    const to = range ? Number(range.to) : NaN;
    const span = Number.isFinite(from) && Number.isFinite(to) && to > from ? to - from : 86400;
    scale.setVisibleRange({
      from: (ts - span / 2) as UTCTimestamp,
      to: (ts + span / 2) as UTCTimestamp,
    });
  }, []);

  const applyRange = useCallback((count: number) => {
    const scale = chartRef.current?.timeScale();
    // Read the window when the response arrives, not when the request starts:
    // a drag made during a slow fetch must survive the response.
    const currentRange = scale?.getVisibleLogicalRange() ?? null;
    const action = resolveRange(follow.current.follow, currentRange, countRef.current);
    if (action === "fit") {
      scale?.fitContent();
    } else if (action === "keep" && currentRange) {
      scale?.setVisibleLogicalRange(currentRange);
    }
    countRef.current = count;
  }, []);

  return { chartRef, priceRef, volumeRef, smaRefs, fitContent, applyRange, centerOnTime };
}
