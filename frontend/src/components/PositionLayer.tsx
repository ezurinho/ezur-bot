import { useEffect, useRef, useState } from "react";
import type { IChartApi, ISeriesApi, UTCTimestamp } from "lightweight-charts";
import type { RefObject } from "react";
import type { Position } from "../types";
import { toFinite } from "../utils";
import {
  positionEntryChip,
  positionEntryTimeLabel,
  positionLevels,
  positionStopChip,
  positionTargetChip,
  stackChips,
} from "../chart/positionOverlay";

interface Props {
  chartRef: RefObject<IChartApi | null>;
  priceRef: RefObject<
    ISeriesApi<"Candlestick"> | ISeriesApi<"Line"> | ISeriesApi<"Area"> | null
  >;
  containerRef: RefObject<HTMLDivElement | null>;
  position: Position;
  last: number | null;
  compact?: boolean;
}

interface Box {
  width: number;
  height: number;
  entryY: number | null;
  stopY: number | null;
  targetY: number | null;
  entryX: number | null;
}

const CHIP_HEIGHT = 24;
const EMPTY: Box = { width: 0, height: 0, entryY: null, stopY: null, targetY: null, entryX: null };

function round(value: number | null): number | null {
  if (value === null || !Number.isFinite(value)) return null;
  return Math.round(value * 2) / 2;
}

function sameBox(first: Box, second: Box): boolean {
  return (
    first.width === second.width &&
    first.height === second.height &&
    first.entryY === second.entryY &&
    first.stopY === second.stopY &&
    first.targetY === second.targetY &&
    first.entryX === second.entryX
  );
}

/**
 * Draws the open trade over the price chart: the entry, stop and target lines,
 * the shaded risk and reward zones, the entry time flag and the price chips.
 * The chart keeps its own scale; a level outside the visible range is pinned
 * to the edge instead of stretching the candles.
 */
export function PositionLayer({ chartRef, priceRef, containerRef, position, last, compact = false }: Props) {
  const [box, setBox] = useState<Box>(EMPTY);
  const boxRef = useRef<Box>(EMPTY);

  useEffect(() => {
    let subscribed: IChartApi | null = null;
    let offRange: (() => void) | null = null;
    let offCross: (() => void) | null = null;

    const sync = () => {
      const chart = chartRef.current;
      const series = priceRef.current;
      const host = containerRef.current;
      if (!chart || !series || !host) return;
      const width = host.clientWidth;
      const height = host.clientHeight;
      if (width <= 0 || height <= 0) return;
      const levels = positionLevels(position);
      const y = (price: number | null) =>
        price === null ? null : round(series.priceToCoordinate(price));
      const opened = Date.parse(position.opened_ts ?? "");
      const entryX = Number.isFinite(opened)
        ? round(chart.timeScale().timeToCoordinate((opened / 1000) as UTCTimestamp))
        : null;
      const next: Box = {
        width,
        height,
        entryY: y(levels.entry),
        stopY: y(levels.stop),
        targetY: y(levels.target),
        entryX,
      };
      if (sameBox(next, boxRef.current)) return;
      boxRef.current = next;
      setBox(next);
    };

    const bind = () => {
      const chart = chartRef.current;
      if (chart === subscribed) return;
      offRange?.();
      offCross?.();
      subscribed = chart;
      if (!chart) return;
      const handler = () => sync();
      chart.timeScale().subscribeVisibleLogicalRangeChange(handler);
      chart.subscribeCrosshairMove(handler);
      offRange = () => chart.timeScale().unsubscribeVisibleLogicalRangeChange(handler);
      offCross = () => chart.unsubscribeCrosshairMove(handler);
    };

    bind();
    const timer = window.setInterval(() => {
      bind();
      sync();
    }, 200);
    const host = containerRef.current;
    const observer =
      host && typeof ResizeObserver !== "undefined" ? new ResizeObserver(() => sync()) : null;
    if (host && observer) observer.observe(host);
    sync();
    return () => {
      window.clearInterval(timer);
      observer?.disconnect();
      offRange?.();
      offCross?.();
    };
  }, [chartRef, priceRef, containerRef, position, last]);

  if (box.width <= 0 || box.height <= 0) return null;
  const { width, height, entryY, stopY, targetY, entryX } = box;
  const entryChip = positionEntryChip(position, last);
  const stopChip = positionStopChip(position);
  const targetChip = positionTargetChip(position);
  const timeLabel = positionEntryTimeLabel(position.opened_ts);
  const pnl = toFinite(position.unrealized);
  const tone = pnl === null ? "" : pnl > 0 ? "is-good" : pnl < 0 ? "is-bad" : "";

  const visible = (value: number | null): value is number =>
    value !== null && value >= 0 && value <= height;
  const clamp = (value: number) => Math.max(0, Math.min(height, value));
  const zone = (from: number | null, to: number | null) => {
    if (from === null || to === null) return null;
    const top = clamp(Math.min(from, to));
    const bottom = clamp(Math.max(from, to));
    if (bottom - top < 1) return null;
    return { top, height: bottom - top };
  };
  const stopZone = zone(entryY, stopY);
  const targetZone = zone(entryY, targetY);

  const chips: { id: string; y: number; height: number }[] = [];
  if (visible(entryY)) chips.push({ id: "entry", y: entryY, height: CHIP_HEIGHT });
  if (visible(stopY) && stopChip) chips.push({ id: "stop", y: stopY, height: CHIP_HEIGHT });
  if (visible(targetY) && targetChip) chips.push({ id: "target", y: targetY, height: CHIP_HEIGHT });
  const tops = stackChips(chips, 6, height - 6);

  const pinnedStop = stopY !== null && !visible(stopY) && stopChip ? (stopY > height ? "below" : "above") : null;
  const pinnedTarget =
    targetY !== null && !visible(targetY) && targetChip ? (targetY > height ? "below" : "above") : null;

  return (
    <div
      className={`position-layer${compact ? " position-layer-compact" : ""}`}
      data-position-overlay
      data-position-symbol={position.symbol}
      data-position-side={position.side}
      aria-hidden="true"
    >
      {stopZone ? (
        <div
          className="position-zone position-zone-stop"
          data-position-zone="stop"
          style={{ top: `${stopZone.top}px`, height: `${stopZone.height}px` }}
        />
      ) : null}
      {targetZone ? (
        <div
          className="position-zone position-zone-target"
          data-position-zone="target"
          style={{ top: `${targetZone.top}px`, height: `${targetZone.height}px` }}
        />
      ) : null}
      {visible(entryY) ? (
        <div className="position-line position-line-entry" data-position-line="entry" style={{ top: `${entryY}px` }} />
      ) : null}
      {visible(stopY) ? (
        <div className="position-line position-line-stop" data-position-line="stop" style={{ top: `${stopY}px` }} />
      ) : null}
      {visible(targetY) ? (
        <div className="position-line position-line-target" data-position-line="target" style={{ top: `${targetY}px` }} />
      ) : null}
      {entryX !== null && entryX >= 0 && entryX <= width ? (
        <div className="position-entry-mark" data-position-entry-marker style={{ left: `${entryX}px` }} />
      ) : null}
      {timeLabel && entryX !== null ? (
        <div
          className={`position-entry-flag${entryX < 0 ? " position-entry-flag-off" : ""}`}
          data-position-entry-time
          style={
            entryX < 0
              ? undefined
              : { left: `${Math.max(6, Math.min(width - 190, entryX - 8))}px` }
          }
        >
          {entryX < 0 ? `← Entry · ${timeLabel}` : `Entry · ${timeLabel}`}
        </div>
      ) : null}
      {visible(entryY) ? (
        <div
          className={`position-chip position-chip-entry ${tone}`}
          data-position-chip="entry"
          style={{ top: `${tops.entry ?? entryY - CHIP_HEIGHT / 2}px` }}
        >
          {entryChip}
        </div>
      ) : null}
      {visible(stopY) && stopChip ? (
        <div
          className="position-chip position-chip-stop"
          data-position-chip="stop"
          style={{ top: `${tops.stop ?? stopY - CHIP_HEIGHT / 2}px` }}
        >
          {stopChip}
        </div>
      ) : null}
      {visible(targetY) && targetChip ? (
        <div
          className="position-chip position-chip-target"
          data-position-chip="target"
          style={{ top: `${tops.target ?? targetY - CHIP_HEIGHT / 2}px` }}
        >
          {targetChip}
        </div>
      ) : null}
      {pinnedStop && stopChip ? (
        <div className={`position-pin position-pin-${pinnedStop} position-pin-stop`} data-position-pin="stop">
          {pinnedStop === "below" ? "↓" : "↑"} {stopChip}
        </div>
      ) : null}
      {pinnedTarget && targetChip ? (
        <div className={`position-pin position-pin-${pinnedTarget} position-pin-target`} data-position-pin="target">
          {pinnedTarget === "below" ? "↓" : "↑"} {targetChip}
        </div>
      ) : null}
    </div>
  );
}
