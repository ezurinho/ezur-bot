import { useEffect, useMemo, useRef, useState } from "react";
import { type ISeriesApi, type UTCTimestamp } from "lightweight-charts";
import { createHistoryLoop } from "../chart/history";
import { type ChartType, type HoverBar, usePriceChart } from "../chart/usePriceChart";
import {
  positionAgeLabel,
  positionEntryTimeLabel,
  positionLevelsLine,
  positionPnlPct,
  positionRiskRewardLine,
  positionSideWord,
  positionUnitsLabel,
} from "../chart/positionOverlay";
import { MarkerLayer } from "../components/MarkerLayer";
import { PositionLayer } from "../components/PositionLayer";
import { ZoneLayer } from "../components/ZoneLayer";
import { useClock } from "../components/Sparkline";
import { useUiMode } from "../mode";
import { useTheme } from "../theme";
import { api } from "../api";
import { useStore } from "../store";
import { formatValue, marketFreshness, toFinite } from "../utils";
import type { Candle, Position } from "../types";

const TIMEFRAMES = ["1m", "5m", "15m", "30m"] as const;
// The essential mode phrase names the candle on the screen; with 5m fixed
// saying "each candle is one minute" was false as soon as the operator changed.
const VELA_WORDS: Record<(typeof TIMEFRAMES)[number], string> = {
  "1m": "one minute",
  "5m": "five minutes",
  "15m": "fifteen minutes",
  "30m": "thirty minutes",
};
const CHART_TYPES: ChartType[] = ["candles", "line", "area"];
const TYPE_LABELS: Record<ChartType, string> = {
  candles: "candles",
  line: "line",
  area: "area",
};
const PREF_KEY = "ezur.chart.prefs";

let pendingSymbol: string | null = null;

/** Ask the chart page to open on this symbol the next time it mounts. */
export function requestChartSymbol(symbol: string | null): void {
  pendingSymbol = symbol;
}

interface Prefs {
  timeframe: (typeof TIMEFRAMES)[number];
  type: ChartType;
  grid: boolean;
  overlays: Overlays;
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
        position: parsed.overlays?.position ?? true,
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
  position: boolean;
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

function volumeText(value: number): string {
  if (!Number.isFinite(value)) return "—";
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(2)}M`;
  if (value >= 1_000) return `${(value / 1_000).toFixed(1)}K`;
  return value.toFixed(0);
}

function barTimeLabel(seconds: number): string {
  const date = new Date(seconds * 1000);
  const months = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
  ];
  const hours = String(date.getUTCHours()).padStart(2, "0");
  const minutes = String(date.getUTCMinutes()).padStart(2, "0");
  return `${months[date.getUTCMonth()]} ${date.getUTCDate()}, ${hours}:${minutes} UTC`;
}

function openPositionsOf(snapshot: ReturnType<typeof useStore>["snapshot"]): Position[] {
  if (!snapshot) return [];
  if (snapshot.positions?.length) return snapshot.positions;
  return snapshot.position ? [snapshot.position] : [];
}

export function ChartPage() {
  const { snapshot, connection } = useStore();
  const { isSimple } = useUiMode();
  const { theme, accent: accentOverride } = useTheme();
  const containerRef = useRef<HTMLDivElement | null>(null);
  const initial = useRef(readPrefs());
  const [timeframe, setTimeframe] = useState<(typeof TIMEFRAMES)[number]>(
    initial.current?.timeframe ?? "1m",
  );
  const [overlays, setOverlays] = useState<Overlays>(
    initial.current?.overlays ?? { sma: true, volume: true, zones: true, markers: true, position: true },
  );
  const [chartType, setChartType] = useState<ChartType>(initial.current?.type ?? "candles");
  const [grid, setGrid] = useState<boolean>(initial.current?.grid ?? true);
  const [hover, setHover] = useState<HoverBar | null>(null);
  const [chartSymbol, setChartSymbol] = useState<string | null>(() => {
    const pending = pendingSymbol;
    pendingSymbol = null;
    return pending;
  });
  const fitOnLoad = useRef(false);
  const { chartRef, priceRef, volumeRef, smaRefs, fitContent, applyRange, centerOnTime } = usePriceChart({
    containerRef,
    theme,
    accentOverride,
    chartType,
    grid,
    onHover: setHover,
  });

  const primary = snapshot?.chart?.primary ?? "BTC";
  const symbol = chartSymbol ?? primary;
  const openPositions = openPositionsOf(snapshot);
  const position = openPositions.find((item) => item.symbol === symbol) ?? null;
  const tradePosition = openPositions[0] ?? null;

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
  // Only the SMA periods matter to the chart. The metrics numbers change on
  // every tick, so using the metrics object (or its full JSON) as the memo key
  // recreated the chart about ten times a second and wiped the series.
  const periodKey = periodsFromMetrics(snapshot?.strategy.metrics ?? {}).join(",");
  const periods = useMemo(
    () => (periodKey ? periodKey.split(",").map(Number) : []),
    [periodKey],
  );

  const liveBar = snapshot?.data.last_bar_ts ?? null;
  // A clock of its own: if the feed stops, no snapshots arrive and the chip stops
  // it would be saying "live" forever with the last hour frozen.
  const tick = useClock(15_000);
  const measured = marketFreshness(liveBar, tick.getTime(), snapshot?.strategy.timeframe);
  // A closed link cannot call itself live, whatever the last candle says.
  const fresh = connection === "closed" ? { tone: "stale" as const, label: "offline" } : measured;

  useEffect(() => {
    setCandles([]);
  }, [symbol]);

  useEffect(() => {
    const styles = getComputedStyle(document.documentElement);
    const read = (name: string, fallback: string) =>
      styles.getPropertyValue(name).trim() || fallback;
    const upColor = read("--chart-volume-up", `${read("--good", "#3ddc97")}55`);
    const downColor = read("--chart-volume-down", `${read("--bad", "#ff5a6a")}55`);
    const loop = createHistoryLoop({
      load: () => api.chart(timeframe, 500, symbol),
      onLoading: () => setChartLoading(true),
      onSuccess: (payload) => {
        if (!priceRef.current) return;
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
        applyRange(rows.length);
        if (fitOnLoad.current) {
          fitOnLoad.current = false;
          fitContent();
        }
      },
      onError: (cause) => {
        setChartLoading(false);
        setChartError(cause.message);
      },
    });
    loop.start();
    return () => loop.stop();
    // Recreating the canvas (theme, grid, type) leaves the series empty: without re-
    // ask for the candles, the chart remained blank until the next candle.
  }, [timeframe, periods, chartType, grid, theme, accentOverride, applyRange, symbol, fitContent]);

  useEffect(() => {
    volumeRef.current?.applyOptions({ visible: overlays.volume });
    smaRefs.current.forEach((series) => series?.applyOptions({ visible: overlays.sma }));
  }, [overlays]);

  const chart = snapshot?.chart;
  const lastClose = candles.length ? candles[candles.length - 1].c : null;
  const firstClose = candles.length ? candles[0].c : null;
  const changePct =
    lastClose !== null && firstClose ? ((lastClose - firstClose) / firstClose) * 100 : null;

  const entryVisible =
    position !== null &&
    candles.length > 0 &&
    Date.parse(candles[0].t) <= Date.parse(position.opened_ts);

  const showTrade = () => {
    if (!tradePosition) return;
    setChartSymbol(tradePosition.symbol);
    const opened = Date.parse(tradePosition.opened_ts);
    const first = candles.length ? Date.parse(candles[0].t) : NaN;
    if (Number.isFinite(opened) && Number.isFinite(first) && opened < first) {
      setTimeframe("30m");
      fitOnLoad.current = true;
    }
  };

  const showEntry = () => {
    setTimeframe("30m");
    fitOnLoad.current = true;
  };

  const centerEntry = () => {
    if (!position) return;
    const opened = Date.parse(position.opened_ts);
    if (Number.isFinite(opened)) centerOnTime(opened / 1000);
  };

  const toggles = ([
    { key: "sma", label: `averages ${periods.join("/")}`, show: periods.length > 0 },
    { key: "volume", label: "volume", show: true },
    { key: "position", label: "position", show: position !== null },
    { key: "zones", label: "zones", show: Boolean(chart?.zones?.length) && !isSimple },
    { key: "markers", label: "markers", show: Boolean(chart?.markers?.length) && !isSimple },
  ] as { key: keyof Overlays; label: string; show: boolean }[]).filter((item) => item.show);

  const hostWidth = containerRef.current?.clientWidth ?? 0;
  const hoverBar =
    hover && hover.t !== undefined
      ? candles.find((candle) => Math.round(Date.parse(candle.t) / 1000) === hover.t) ?? null
      : null;
  const hoverPrev =
    hoverBar && candles.length > 1
      ? candles[Math.max(0, candles.indexOf(hoverBar) - 1)] ?? null
      : null;
  const hoverPct =
    hoverBar && hoverPrev && hoverPrev.c > 0
      ? ((hoverBar.c - hoverPrev.c) / hoverPrev.c) * 100
      : null;
  const tipLeft = hover && hover.x !== undefined ? Math.max(8, Math.min(hover.x + 16, Math.max(8, hostWidth - 210))) : 8;
  const tipTop = hover && hover.y !== undefined ? (hover.y > 96 ? hover.y - 92 : hover.y + 18) : 8;

  const positionPnl = position ? toFinite(position.unrealized) : null;
  const positionPct = position ? positionPnlPct(position, lastClose) : null;
  const positionR = position ? toFinite(position.r_open) : null;
  const positionTone =
    positionPnl === null ? "" : positionPnl > 0 ? "tone-good" : positionPnl < 0 ? "tone-bad" : "";

  return (
    <div className="page">
      <h2 className="page-title">
        Chart
        <span className="chart-symbol" data-chart-symbol>
          {symbol}
        </span>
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

        {tradePosition && tradePosition.symbol !== symbol ? (
          <button
            type="button"
            className="chip chip-position"
            data-chart-symbol-chip
            onClick={showTrade}
          >
            Open {tradePosition.symbol} {positionSideWord(tradePosition)} · show on chart
          </button>
        ) : null}
        {symbol !== primary ? (
          <button
            type="button"
            className="chip"
            data-chart-symbol-back
            onClick={() => setChartSymbol(primary)}
          >
            Back to {primary}
          </button>
        ) : null}

        <div className="chart-readout">
          {lastClose !== null ? (
            <>
              <b className="mono">{formatValue(lastClose, "price", 2)}</b>
              {changePct !== null ? (
                <span
                  className={`mono small ${
                    changePct > 0 ? "tone-good" : changePct < 0 ? "tone-bad" : ""
                  }`}
                >
                  {changePct > 0 ? "+" : ""}
                  {changePct.toFixed(1)}% over {candles.length} candles
                </span>
              ) : null}
            </>
          ) : null}
          <button type="button" className="chip" onClick={fitContent}>
            fit
          </button>
        </div>
      </div>

      {position ? (
        <div className="chart-position" data-chart-position={position.symbol}>
          <div className="chart-position-main">
            <span className="chart-position-side">
              {position.symbol} {positionSideWord(position)}
            </span>
            {positionUnitsLabel(position.units) ? (
              <span className="chart-position-units">
                {positionUnitsLabel(position.units)} {position.symbol}
              </span>
            ) : null}
            {positionPnl !== null ? (
              <span className={`chart-position-pnl mono ${positionTone}`}>
                {positionPnl > 0 ? "+" : ""}
                {formatValue(positionPnl, "price", 2)}
                {positionPct !== null ? ` (${positionPct > 0 ? "+" : ""}${positionPct.toFixed(1)}%)` : ""}
                {positionR !== null ? ` · ${positionR > 0 ? "+" : ""}${formatValue(positionR, "price", 2)}R` : ""}
              </span>
            ) : null}
          </div>
          <div className="chart-position-meta">
            <span data-chart-position-levels>{positionLevelsLine(position)}</span>
            <span data-chart-position-risk>{positionRiskRewardLine(position)}</span>
            {positionEntryTimeLabel(position.opened_ts) ? (
              <span data-chart-position-age>
                Opened {positionEntryTimeLabel(position.opened_ts)}
                {positionAgeLabel(position.opened_ts, Date.now())
                  ? ` · ${positionAgeLabel(position.opened_ts, Date.now())}`
                  : ""}
              </span>
            ) : null}
            {!entryVisible ? (
              <button type="button" className="chip" data-chart-entry-jump onClick={showEntry}>
                Show entry
              </button>
            ) : (
              <button type="button" className="chip" data-chart-entry-center onClick={centerEntry}>
                Center entry
              </button>
            )}
          </div>
        </div>
      ) : null}

      {chartError ? (
        <p className="tone-bad small">
          Could not load chart history: {chartError}. The canvas may still show the previous load.
        </p>
      ) : null}

      <div className="card chart-card">
        <div className="chart-stage">
          <div ref={containerRef} className="chart-canvas" data-chart />
          {candles.length === 0 && chartLoading ? (
            <p className="chart-empty">Loading chart history…</p>
          ) : null}
          {candles.length === 0 && !chartLoading && !chartError ? (
            <p className="chart-empty">No candles yet. The chart fills as soon as the feed sends the first bar.</p>
          ) : null}
          {position && overlays.position ? (
            <PositionLayer
              chartRef={chartRef}
              priceRef={priceRef}
              containerRef={containerRef}
              position={position}
              last={lastClose}
            />
          ) : null}
          {hover && hover.x !== undefined && hover.y !== undefined && hoverBar ? (
            <div className="chart-tip" data-chart-tip style={{ left: `${tipLeft}px`, top: `${tipTop}px` }}>
              <div className="chart-tip-time">{hover.t !== undefined ? barTimeLabel(hover.t) : ""}</div>
              <div className="chart-tip-grid">
                <span>O</span>
                <b>{formatValue(hoverBar.o, "price", 2)}</b>
                <span>H</span>
                <b>{formatValue(hoverBar.h, "price", 2)}</b>
                <span>L</span>
                <b>{formatValue(hoverBar.l, "price", 2)}</b>
                <span>C</span>
                <b>{formatValue(hoverBar.c, "price", 2)}</b>
              </div>
              <div className="chart-tip-foot">
                <span className={hoverPct !== null && hoverPct > 0 ? "tone-good" : hoverPct !== null && hoverPct < 0 ? "tone-bad" : ""}>
                  {hoverPct !== null ? `${hoverPct > 0 ? "+" : ""}${hoverPct.toFixed(2)}%` : "—"}
                </span>
                <span>Vol {volumeText(hoverBar.v)}</span>
              </div>
            </div>
          ) : null}
        </div>
        {chart && overlays.zones && !isSimple ? <ZoneLayer zones={chart.zones} /> : null}
        {chart && overlays.markers && !isSimple ? <MarkerLayer markers={chart.markers} /> : null}
      </div>
    </div>
  );
}
