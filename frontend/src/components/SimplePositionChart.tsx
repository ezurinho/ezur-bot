import { useEffect, useRef, useState } from "react";
import { type ISeriesApi, type UTCTimestamp } from "lightweight-charts";
import { createHistoryLoop } from "../chart/history";
import {
  positionEntryTimeLabel,
  positionPnlPct,
  positionSideWord,
  positionUnitsLabel,
} from "../chart/positionOverlay";
import { usePriceChart } from "../chart/usePriceChart";
import { PositionLayer } from "./PositionLayer";
import { paperOpenPositionAge } from "../paperTest";
import { useOptionalTheme } from "../theme";
import { api } from "../api";
import { formatValue, toFinite } from "../utils";
import type { Candle, Position } from "../types";

const TIMEFRAME = "30m";
const LIMIT = 200;

interface Props {
  position: Position | null;
  primary: string;
  now: number;
  onOpenChart?: (symbol: string) => void;
}

/**
 * The compact chart on the Simple home. It follows the open trade: when there
 * is one, the candles are the trade pair and the entry, stop and target are
 * drawn over them; without a trade it shows the primary pair.
 */
export function SimplePositionChart({ position, primary, now, onOpenChart }: Props) {
  const themeCtx = useOptionalTheme();
  const theme = themeCtx?.theme ?? "wraith";
  const accentOverride = themeCtx?.accent ?? null;
  const containerRef = useRef<HTMLDivElement | null>(null);
  const symbol = position?.symbol ?? primary;
  const [candles, setCandles] = useState<Candle[]>([]);
  const [error, setError] = useState<string | null>(null);
  const { chartRef, priceRef, volumeRef, smaRefs, applyRange } = usePriceChart({
    containerRef,
    theme,
    accentOverride,
    chartType: "candles",
    grid: true,
    onHover: () => undefined,
  });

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
      load: () => api.chart(TIMEFRAME, LIMIT, symbol),
      onLoading: () => undefined,
      onSuccess: (payload) => {
        if (!priceRef.current) return;
        setError(null);
        const rows = payload.candles as Candle[];
        setCandles(rows);
        (priceRef.current as ISeriesApi<"Candlestick">).setData(
          rows.map((candle) => ({
            time: (Date.parse(candle.t) / 1000) as UTCTimestamp,
            open: candle.o,
            high: candle.h,
            low: candle.l,
            close: candle.c,
          })),
        );
        volumeRef.current?.setData(
          rows.map((candle) => ({
            time: (Date.parse(candle.t) / 1000) as UTCTimestamp,
            value: candle.v ?? 0,
            color: candle.c >= candle.o ? upColor : downColor,
          })),
        );
        smaRefs.current.forEach((series) => series?.setData([]));
        applyRange(rows.length);
      },
      onError: (cause) => setError(cause.message),
    });
    loop.start();
    return () => loop.stop();
  }, [symbol, theme, accentOverride, applyRange, priceRef, volumeRef, smaRefs]);

  const last = candles.length ? candles[candles.length - 1].c : null;
  const pnl = position ? toFinite(position.unrealized) : null;
  const pct = position ? positionPnlPct(position, last) : null;
  const r = position ? toFinite(position.r_open) : null;
  const tone = pnl === null ? "" : pnl > 0 ? "tone-good" : pnl < 0 ? "tone-bad" : "";
  const age = position ? paperOpenPositionAge(position, now) : null;
  const opened = position ? positionEntryTimeLabel(position.opened_ts) : null;
  const units = position ? positionUnitsLabel(position.units) : null;

  return (
    <section
      className="card home-position-chart"
      id="simple-chart"
      data-simple-chart
      data-simple-chart-symbol={symbol}
    >
      <header className="home-position-chart-head">
        <div className="home-position-chart-copy">
          <h3 data-simple-chart-title>
            {position
              ? `Open trade · ${position.symbol} ${positionSideWord(position)}`
              : `${symbol} chart`}
          </h3>
          {position ? (
            <p className="home-position-chart-line" data-simple-chart-line>
              {units ? `${units} ${position.symbol} · ` : ""}
              entry {formatValue(position.entry_price, "price", 2)} · stop{" "}
              {formatValue(position.stop_price, "price", 2)}
              {position.target_price !== null
                ? ` · target ${formatValue(position.target_price, "price", 2)}`
                : ""}
            </p>
          ) : (
            <p className="home-position-chart-line">
              No open trade. The chart shows {primary} in 30 minute candles.
            </p>
          )}
        </div>
        {position ? (
          <div className="home-position-chart-pnl">
            <span className={`mono home-position-chart-money ${tone}`} data-simple-chart-pnl>
              {pnl !== null ? `${pnl > 0 ? "+" : ""}${formatValue(pnl, "price", 2)}` : "—"}
            </span>
            <span className="mono home-position-chart-sub" data-simple-chart-r>
              {pct !== null ? `${pct > 0 ? "+" : ""}${pct.toFixed(1)}%` : "—"}
              {r !== null ? ` · ${r > 0 ? "+" : ""}${formatValue(r, "price", 2)}R` : ""}
            </span>
          </div>
        ) : null}
      </header>
      <div className="home-position-chart-wrap">
        <div
          ref={containerRef}
          className="chart-canvas home-position-chart-canvas"
          data-simple-chart-canvas
        />
        {candles.length === 0 && !error ? (
          <p className="chart-empty">Loading chart history…</p>
        ) : null}
        {error ? (
          <p className="chart-empty">Could not load the chart: {error}</p>
        ) : null}
        {position ? (
          <PositionLayer
            chartRef={chartRef}
            priceRef={priceRef}
            containerRef={containerRef}
            position={position}
            last={last}
            compact
          />
        ) : null}
      </div>
      <footer className="home-position-chart-foot">
        {position ? (
          <>
            <span data-simple-chart-age>
              {age ?? "Open"}
              {opened ? ` · opened ${opened}` : ""}
            </span>
            <span className="home-position-chart-legend">
              <i className="chart-key chart-key-entry" /> Entry
              <i className="chart-key chart-key-stop" /> Stop
              {position.target_price !== null ? (
                <>
                  <i className="chart-key chart-key-target" /> Target
                </>
              ) : null}
            </span>
          </>
        ) : (
          <span>30 minute candles · UTC</span>
        )}
        {onOpenChart ? (
          <button
            type="button"
            className="chip home-position-chart-open"
            data-simple-chart-open
            onClick={() => onOpenChart(symbol)}
          >
            Full chart
          </button>
        ) : null}
      </footer>
    </section>
  );
}
