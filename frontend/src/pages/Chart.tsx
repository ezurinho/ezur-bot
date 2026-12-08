import { useEffect, useMemo, useRef, useState } from "react";
import {
  createChart,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from "lightweight-charts";
import { MarkerLayer } from "../components/MarkerLayer";
import { ZoneLayer } from "../components/ZoneLayer";
import { useClock } from "../components/Sparkline";
import { useUiMode } from "../mode";
import { useTheme } from "../theme";
import { api } from "../api";
import { useStore } from "../store";
import { marketFreshness } from "../utils";
import type { Candle } from "../types";

const TIMEFRAMES = ["1m", "5m", "15m", "30m"] as const;
// The essential mode phrase names the candle on the screen; with 5m fixed
// saying "each candle is one minute" was false as soon as the operator changed.
const VELA_WORDS: Record<(typeof TIMEFRAMES)[number], string> = {
  "1m": "one minute",
  "5m": "five minutes",
  "15m": "fifteen minutes",
  "30m": "thirty minutes",
};
const CHART_TYPES = ["candles", "line", "area"] as const;
type ChartType = (typeof CHART_TYPES)[number];
const TYPE_LABELS: Record<ChartType, string> = {
  candles: "candles",
  line: "line",
  area: "area",
};
const PREF_KEY = "ezur.chart.prefs";

interface Prefs {
  timeframe: (typeof TIMEFRAMES)[number];
  type: ChartType;
  grid: boolean;
  overlays: Overlays;
}

/** Bar under the crosshair, or the close when the series has no OHLC. */
interface HoverBar {
  o?: number;
  h?: number;
  l?: number;
  c: number;
}

function readPrefs(): Prefs | null {
  try {
    const raw = window.localStorage.getItem(PREF_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<Prefs>;
    if (!parsed.timeframe || !TIMEFRAMES.includes(parsed.timeframe)) return null;
    return {
      timeframe: parsed.timeframe,
      type: parsed.type && CHART_TYPES.includes(parsed.type) ? parsed.type : "candles",
      grid: parsed.grid ?? true,
      overlays: {
        sma: parsed.overlays?.sma ?? true,
        volume: parsed.overlays?.volume ?? true,
        zones: parsed.overlays?.zones ?? true,
        markers: parsed.overlays?.markers ?? true,
      },
    };
  } catch {
    return null;
  }
}

interface Overlays {
  sma: boolean;
  volume: boolean;
  zones: boolean;
  markers: boolean;
}

/** Simple moving average over closes; null until the window is full. */
export function movingAverage(candles: Candle[], period: number): (number | null)[] {
  const out: (number | null)[] = [];
  let sum = 0;
  for (let index = 0; index < candles.length; index += 1) {
    sum += candles[index].c;
    if (index >= period) sum -= candles[index - period].c;
    out.push(index >= period - 1 ? sum / period : null);
  }
  return out;
}

function periodsFromMetrics(metrics: Record<string, { label: string }>): number[] {
  const found = Object.values(metrics)
    .map((metric) => /SMA\((\d+)\)/i.exec(metric.label))
    .filter((match): match is RegExpExecArray => match !== null)
    .map((match) => Number(match[1]));
  return [...new Set(found)].sort((a, b) => a - b).slice(0, 2);
}

export function ChartPage() {
  const { snapshot } = useStore();
  const { isSimple } = useUiMode();
  const { theme, accent: accentOverride } = useTheme();
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const priceRef = useRef<
    ISeriesApi<"Candlestick"> | ISeriesApi<"Line"> | ISeriesApi<"Area"> | null
  >(null);
  const volumeRef = useRef<ISeriesApi<"Histogram"> | null>(null);
  const smaRefs = useRef<(ISeriesApi<"Line"> | null)[]>([]);
  const initial = useRef(readPrefs());
  const [timeframe, setTimeframe] = useState<(typeof TIMEFRAMES)[number]>(
    initial.current?.timeframe ?? "1m",
  );
  const [overlays, setOverlays] = useState<Overlays>(
    initial.current?.overlays ?? { sma: true, volume: true, zones: true, markers: true },
  );
  const [chartType, setChartType] = useState<ChartType>(initial.current?.type ?? "candles");
  const [grid, setGrid] = useState<boolean>(initial.current?.grid ?? true);
  const [hover, setHover] = useState<HoverBar | null>(null);

  // The chart configuration is the operator's, not the session's: it is remembered.
  useEffect(() => {
    try {
      window.localStorage.setItem(
        PREF_KEY,
        JSON.stringify({ timeframe, type: chartType, grid, overlays }),
      );
    } catch {
      /* without storage, the graph simply reverts to default values */
    }
  }, [timeframe, chartType, grid, overlays]);
  const [candles, setCandles] = useState<Candle[]>([]);
  const [chartError, setChartError] = useState<string | null>(null);
  const [chartLoading, setChartLoading] = useState(true);
  // Follow the newest candle until the operator pans or zooms; after that,
  // keep their window instead of snapping back on every data refresh.
  const followRef = useRef(true);
  const countRef = useRef(0);

  // Only the SMA periods matter to the chart. The metrics numbers change on
  // every tick, so using the metrics object (or its full JSON) as the memo key
  // recreated the chart about ten times a second and wiped the series.
  const periodKey = periodsFromMetrics(snapshot?.strategy.metrics ?? {}).join(",");
  const periods = useMemo(
    () => periodsFromMetrics(snapshot?.strategy.metrics ?? {}),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [periodKey],
  );

  // Chart is recreated on theme change: lightweight-charts paints on canvas and
  // cannot inherit CSS variables, so the palette is read at creation time.
  useEffect(() => {
    if (!containerRef.current) return;
    const styles = getComputedStyle(document.documentElement);
    const read = (name: string, fallback: string) => styles.getPropertyValue(name).trim() || fallback;
    const accent = read("--accent", "#35ea86");
    const good = read("--good", "#3ddc84");
    const bad = read("--bad", "#ff5c6c");
    const line = read("--line", "#1c2c23");
    const text = read("--text-dim", "#9fb5a9");
    const muted = read("--muted", "#6f8096");

    // The page transition can mount this card before it has a size. autoSize
    // waited for a resize that never came, so the canvas stayed at its 300x150
    // default and nothing was painted. Measure, then follow real resizes.
    const host = containerRef.current;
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

    // A click inspects a candle; only a real drag or a wheel zoom changes the
    // window the operator wants. Marking manual on pointerdown alone froze the
    // chart after an ordinary click.
    let downX = 0;
    let downY = 0;
    let pressed = false;
    const onPointerDown = (event: PointerEvent) => {
      downX = event.clientX;
      downY = event.clientY;
      pressed = true;
    };
    const onPointerMove = (event: PointerEvent) => {
      if (!pressed) return;
      if (Math.abs(event.clientX - downX) > 3 || Math.abs(event.clientY - downY) > 3) {
        followRef.current = false;
        pressed = false;
      }
    };
    const onPointerUp = () => {
      pressed = false;
    };
    const onWheel = () => {
      followRef.current = false;
    };
    host.addEventListener("pointerdown", onPointerDown);
    window.addEventListener("pointermove", onPointerMove);
    window.addEventListener("pointerup", onPointerUp);
    window.addEventListener("pointercancel", onPointerUp);
    host.addEventListener("wheel", onWheel, { passive: true });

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

    // Reading under the cursor: the data the operator is looking at, not the last one.
    chart.subscribeCrosshairMove((param) => {
      const active = priceRef.current;
      if (!active || !param.time) {
        setHover(null);
        return;
      }
      const data = param.seriesData.get(active as ISeriesApi<"Candlestick">) as
        | { open?: number; high?: number; low?: number; close?: number }
        | { value?: number }
        | undefined;
      if (!data) {
        setHover(null);
        return;
      }
      if (typeof (data as { close?: number }).close === "number") {
        const bar = data as { open?: number; high?: number; low?: number; close: number };
        setHover({ o: bar.open, h: bar.high, l: bar.low, c: bar.close });
      } else if (typeof (data as { value?: number }).value === "number") {
        setHover({ c: (data as { value: number }).value });
      } else {
        setHover(null);
      }
    });

    followRef.current = true;
    countRef.current = 0;
    chartRef.current = chart;
    priceRef.current = series;
    volumeRef.current = volume;
    return () => {
      host.removeEventListener("pointerdown", onPointerDown);
      window.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("pointerup", onPointerUp);
      window.removeEventListener("pointercancel", onPointerUp);
      host.removeEventListener("wheel", onWheel);
      resize.disconnect();
      chart.remove();
      chartRef.current = null;
      priceRef.current = null;
      volumeRef.current = null;
      smaRefs.current = [];
      setHover(null);
    };
  }, [theme, chartType, grid, accentOverride]);

  const liveBar = snapshot?.data.last_bar_ts ?? null;
  // A clock of its own: if the feed stops, no snapshots arrive and the chip stops
  // it would be saying "live" forever with the last hour frozen.
  const tick = useClock(15_000);
  const fresh = marketFreshness(liveBar, tick.getTime());

  useEffect(() => {
    let cancelled = false;
    const previousRange = chartRef.current?.timeScale().getVisibleLogicalRange() ?? null;
    const previousCount = countRef.current;
    const styles = getComputedStyle(document.documentElement);
    const read = (name: string, fallback: string) =>
      styles.getPropertyValue(name).trim() || fallback;
    const upColor = `${read("--good", "#3ddc84")}40`;
    const downColor = `${read("--bad", "#ff5c6c")}40`;
    setChartLoading(true);
    api
      .chart(timeframe)
      .then((payload) => {
        if (cancelled || !priceRef.current) return;
        setChartError(null);
        setChartLoading(false);
        const rows = payload.candles as Candle[];
        setCandles(rows);
        if (chartType === "candles") {
          (priceRef.current as ISeriesApi<"Candlestick">).setData(
            rows.map((candle) => ({
              time: (Date.parse(candle.t) / 1000) as UTCTimestamp,
              open: candle.o,
              high: candle.h,
              low: candle.l,
              close: candle.c,
            })),
          );
        } else {
          (priceRef.current as ISeriesApi<"Line">).setData(
            rows.map((candle) => ({
              time: (Date.parse(candle.t) / 1000) as UTCTimestamp,
              value: candle.c,
            })),
          );
        }
        volumeRef.current?.setData(
          rows.map((candle) => ({
            time: (Date.parse(candle.t) / 1000) as UTCTimestamp,
            value: candle.v ?? 0,
            color: candle.c >= candle.o ? upColor : downColor,
          })),
        );
        periods.slice(0, 2).forEach((period, index) => {
          const series = smaRefs.current[index];
          if (!series) return;
          const values = movingAverage(rows, period);
          series.setData(
            rows
              .map((candle, position) => ({ candle, value: values[position] }))
              .filter((entry): entry is { candle: Candle; value: number } => entry.value !== null)
              .map((entry) => ({
                time: (Date.parse(entry.candle.t) / 1000) as UTCTimestamp,
                value: entry.value,
              })),
          );
        });
        smaRefs.current.slice(periods.length).forEach((series) => series?.setData([]));
        const scale = chartRef.current?.timeScale();
        if (followRef.current || previousCount === 0) {
          scale?.fitContent();
        } else if (previousRange) {
          scale?.setVisibleLogicalRange(previousRange);
        }
        countRef.current = rows.length;
      })
      .catch((cause: Error) => {
        if (!cancelled) {
          setChartLoading(false);
          setChartError(cause.message);
        }
      });
    return () => {
      cancelled = true;
    };
    // Recreating the canvas (theme, grid, type) leaves the series empty: without re-
    // ask for the candles, the chart remained blank until the next candle.
  }, [timeframe, liveBar, periods, chartType, grid, theme, accentOverride]);

  useEffect(() => {
    volumeRef.current?.applyOptions({ visible: overlays.volume });
    smaRefs.current.forEach((series) => series?.applyOptions({ visible: overlays.sma }));
  }, [overlays]);

  const chart = snapshot?.chart;
  const lastClose = candles.length ? candles[candles.length - 1].c : null;
  const firstClose = candles.length ? candles[0].c : null;
  const changePct =
    lastClose !== null && firstClose ? ((lastClose - firstClose) / firstClose) * 100 : null;

  const toggles = ([
    { key: "sma", label: `averages ${periods.join("/")}`, show: periods.length > 0 },
    { key: "volume", label: "volume", show: true },
    { key: "zones", label: "zones", show: Boolean(chart?.zones?.length) && !isSimple },
    { key: "markers", label: "markers", show: Boolean(chart?.markers?.length) && !isSimple },
  ] as { key: keyof Overlays; label: string; show: boolean }[]).filter((item) => item.show);

  return (
    <div className="page">
      <h2 className="page-title">
        Chart
        <span className={`live-chip live-${fresh.tone}`} data-freshness={fresh.tone}>
          <span className={`led led-${fresh.tone}`} aria-hidden="true" /> {fresh.label}
        </span>
      </h2>

      <p className="simple-lead">
        {isSimple
          ? `Each candle covers ${VELA_WORDS[timeframe]}: green rises, red falls. The dotted line is the current price. The hour axis is UTC, the session clock.`
          : "Averages soften the noise; volume shows how many people moved each candle. Turn off what you are not looking at. The hour axis is in UTC, the engine clock."}
      </p>

      <div className="chart-toolbar">
        <div className="segmented" role="group" aria-label="Timeframe">
          {TIMEFRAMES.map((value) => (
            <button
              key={value}
              type="button"
              className={value === timeframe ? "seg active" : "seg"}
              onClick={() => setTimeframe(value)}
              aria-pressed={value === timeframe}
            >
              {value}
            </button>
          ))}
        </div>

        <div className="segmented" role="group" aria-label="Chart type">
          {CHART_TYPES.map((value) => (
            <button
              key={value}
              type="button"
              className={value === chartType ? "seg active" : "seg"}
              onClick={() => setChartType(value)}
              aria-pressed={value === chartType}
              data-chart-type={value}
            >
              {TYPE_LABELS[value]}
            </button>
          ))}
        </div>

        <div className="chart-toggles" role="group" aria-label="Chart Layers">
          <button
            type="button"
            className={grid ? "chip active" : "chip"}
            onClick={() => setGrid((value) => !value)}
            aria-pressed={grid}
            data-chart-toggle="grid"
          >
            grid
          </button>
          {toggles.map((item) => (
            <button
              key={item.key}
              type="button"
              className={overlays[item.key] ? "chip active" : "chip"}
              onClick={() => setOverlays({ ...overlays, [item.key]: !overlays[item.key] })}
              aria-pressed={overlays[item.key]}
              data-chart-toggle={item.key}
            >
              {item.label}
            </button>
          ))}
        </div>

        <div className="chart-readout">
          {hover ? (
            <span className="chart-hover mono small" data-chart-hover>
              {hover.h !== undefined && hover.l !== undefined && hover.o !== undefined
                ? `A ${Math.round(hover.o)} · M ${Math.round(hover.h)} · m ${Math.round(hover.l)} · C ${Math.round(hover.c)}`
                : `C ${Math.round(hover.c)}`}
            </span>
          ) : null}
          {lastClose !== null ? (
            <>
              <b className="mono">{Math.round(lastClose).toLocaleString()}</b>
              {changePct !== null ? (
                <span
                  className={`mono small ${
                    changePct > 0 ? "tone-good" : changePct < 0 ? "tone-bad" : ""
                  }`}
                >
                  {changePct > 0 ? "+" : ""}
                  {Math.round(changePct)} % over the last {candles.length} candles
                </span>
              ) : null}
            </>
          ) : null}
          <button
            type="button"
            className="chip"
            onClick={() => {
              followRef.current = true;
              chartRef.current?.timeScale().fitContent();
            }}
          >
            fit
          </button>
        </div>
      </div>

      {chartError ? (
        <p className="tone-bad small">
          Could not load chart history: {chartError}. The canvas may still show the previous load.
        </p>
      ) : null}

      <div className="card chart-card">
        <div ref={containerRef} className="chart-canvas" data-chart />
        {candles.length === 0 && chartLoading ? (
          <p className="chart-empty">Loading chart history…</p>
        ) : null}
        {candles.length === 0 && !chartLoading && !chartError ? (
          <p className="chart-empty">No candles yet. The chart fills as soon as the feed sends the first bar.</p>
        ) : null}
        {chart && overlays.zones && !isSimple ? <ZoneLayer zones={chart.zones} /> : null}
        {chart && overlays.markers && !isSimple ? <MarkerLayer markers={chart.markers} /> : null}
      </div>
    </div>
  );
}