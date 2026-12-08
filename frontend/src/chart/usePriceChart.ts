import { useCallback, useEffect, useRef } from "react";
import {
  createChart,
  type IChartApi,
  type ISeriesApi,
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
    const styles = getComputedStyle(document.documentElement);
    const read = (name: string, fallback: string) =>
      styles.getPropertyValue(name).trim() || fallback;
    const accent = read("--accent", "#35ea86");
    const good = read("--good", "#3ddc84");
    const bad = read("--bad", "#ff5c6c");
    const line = read("--line", "#1c2c23");
    const text = read("--text-dim", "#9fb5a9");
    const muted = read("--muted", "#6f8096");

    // The page transition can mount this card before it has a size. autoSize
    // waited for a resize that never came, so the canvas stayed at its 300x150
    // default and nothing was painted. Measure, then follow real resizes.
    const chart = createChart(host, {
      width: Math.max(host.clientWidth, 320),
      height: Math.max(host.clientHeight, 260),
      layout: {
        background: { color: "transparent" },
        textColor: text,
        fontFamily: "JetBrains Mono, Cascadia Mono, ui-monospace, monospace",
        fontSize: 11,
      },
      grid: {
        vertLines: { color: grid ? `${muted}14` : "transparent" },
        horzLines: { color: grid ? `${muted}14` : "transparent" },
      },
      rightPriceScale: { borderColor: line, scaleMargins: { top: 0.08, bottom: 0.26 } },
      timeScale: { timeVisible: true, borderColor: line, rightOffset: 4, fixLeftEdge: true },
      crosshair: {
        mode: 0,
        vertLine: { color: `${accent}66`, width: 1, style: 3, labelBackgroundColor: accent },
        horzLine: { color: `${accent}66`, width: 1, style: 3, labelBackgroundColor: accent },
      },
    });

    const detachFollow = follow.current.attach(host);
    const resize = new ResizeObserver((entries) => {
      const box = entries[0]?.contentRect;
      if (!box || box.width <= 0 || box.height <= 0) return;
      chart.resize(Math.round(box.width), Math.round(box.height));
    });
    resize.observe(host);

    const series =
      chartType === "candles"
        ? chart.addCandlestickSeries({
            upColor: good,
            downColor: bad,
            borderVisible: false,
            wickUpColor: `${good}aa`,
            wickDownColor: `${bad}aa`,
            priceLineColor: accent,
            priceLineStyle: 2,
            priceFormat: { type: "price", precision: 0, minMove: 1 },
          })
        : chartType === "line"
          ? chart.addLineSeries({
              color: accent,
              lineWidth: 2,
              priceLineColor: accent,
              priceLineStyle: 2,
              priceFormat: { type: "price", precision: 0, minMove: 1 },
            })
          : chart.addAreaSeries({
              lineColor: accent,
              topColor: `${accent}44`,
              bottomColor: `${accent}00`,
              lineWidth: 2,
              priceLineColor: accent,
              priceLineStyle: 2,
              priceFormat: { type: "price", precision: 0, minMove: 1 },
            });
    series.priceScale().applyOptions({ scaleMargins: { top: 0.08, bottom: 0.26 } });

    const volume = chart.addHistogramSeries({
      priceFormat: { type: "volume" },
      priceScaleId: "",
      lastValueVisible: false,
      priceLineVisible: false,
    });
    volume.priceScale().applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });

    const palette = [accent, read("--accent-2", "#6ea8ff"), read("--warn", "#ffb547")];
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
      if (typeof (data as { close?: number }).close === "number") {
        const bar = data as { open?: number; high?: number; low?: number; close: number };
        onHoverRef.current({ o: bar.open, h: bar.high, l: bar.low, c: bar.close });
      } else if (typeof (data as { value?: number }).value === "number") {
        onHoverRef.current({ c: (data as { value: number }).value });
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

  return { chartRef, priceRef, volumeRef, smaRefs, fitContent, applyRange };
}
