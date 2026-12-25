import type { PaperEquityPoint } from "../types";
import { formatDate } from "../utils";

export interface EquitySeries {
  id: string;
  label: string;
  points: PaperEquityPoint[];
  tone: "test" | "shadow" | "hold";
}

const WIDTH = 640;
const PAD_LEFT = 64;
const PAD_RIGHT = 18;
const PAD_TOP = 16;
const PAD_BOTTOM = 30;

function moneyLabel(value: number): string {
  const sign = value > 0 ? "+" : value < 0 ? "-" : "";
  const abs = Math.abs(value);
  if (abs >= 1000) {
    return `${sign}$${(abs / 1000).toFixed(abs >= 10000 ? 0 : 1)}k`;
  }
  return `${sign}$${abs.toFixed(0)}`;
}

export interface EquityLine {
  id: string;
  label: string;
  tone: "test" | "shadow" | "hold";
  coords: { x: number; y: number }[];
  path: string;
}

export interface EquityGeometry {
  width: number;
  height: number;
  minTs: number;
  maxTs: number;
  minNet: number;
  maxNet: number;
  zeroY: number;
  lines: EquityLine[];
}

/**
 * Turn the test and shadow equity points into SVG coordinates.
 *
 * Every line runs to the newest time in the chart, so a test with no closed
 * trades yet reads as a flat line at zero next to the shadow. The zero line is
 * always in view: a curve that never falls below zero still shows its floor.
 */
export function equityGeometry(series: EquitySeries[], height = 220): EquityGeometry {
  const clean = series
    .map((item) => ({
      ...item,
      points: item.points.filter(
        (point) => Number.isFinite(Date.parse(point.ts)) && Number.isFinite(point.net),
      ),
    }))
    .filter((item) => item.points.length > 0);
  const all = clean.flatMap((item) => item.points);
  const times = all.map((point) => Date.parse(point.ts));
  const values = all.map((point) => point.net);
  const minTs = times.length ? Math.min(...times) : 0;
  const maxTs = times.length ? Math.max(...times) : 1;
  const rawMin = values.length ? Math.min(...values) : 0;
  const rawMax = values.length ? Math.max(...values) : 0;
  const minNet = Math.min(0, rawMin);
  const maxNet = Math.max(0, rawMax);
  const spanTs = maxTs - minTs || 1;
  const spanNet = maxNet - minNet || 1;
  const innerW = WIDTH - PAD_LEFT - PAD_RIGHT;
  const innerH = height - PAD_TOP - PAD_BOTTOM;
  const x = (ts: number) => PAD_LEFT + ((ts - minTs) / spanTs) * innerW;
  const y = (net: number) => PAD_TOP + (1 - (net - minNet) / spanNet) * innerH;
  const lines: EquityLine[] = clean.map((item) => {
    const points = [...item.points].sort((a, b) => Date.parse(a.ts) - Date.parse(b.ts));
    const last = points[points.length - 1];
    const lastTs = Date.parse(last.ts);
    const coords = points.map((point) => ({ x: x(Date.parse(point.ts)), y: y(point.net) }));
    if (lastTs < maxTs) {
      coords.push({ x: x(maxTs), y: y(last.net) });
    }
    const path = coords
      .map((point, index) => `${index === 0 ? "M" : "L"}${point.x.toFixed(1)} ${point.y.toFixed(1)}`)
      .join(" ");
    return { id: item.id, label: item.label, tone: item.tone, coords, path };
  });
  return { width: WIDTH, height, minTs, maxTs, minNet, maxNet, zeroY: y(0), lines };
}

export function PaperEquityCurve({
  series,
  height = 220,
}: {
  series: EquitySeries[];
  height?: number;
}) {
  const geo = equityGeometry(series, height);
  const hasPoints = geo.lines.length > 0;
  const startLabel = hasPoints ? formatDate(new Date(geo.minTs).toISOString()) : "";
  const endLabel = hasPoints ? formatDate(new Date(geo.maxTs).toISOString()) : "";
  const topY = PAD_TOP;
  const bottomY = height - PAD_BOTTOM;
  return (
    <div className="paper-curve" data-paper-curve>
      <svg
        viewBox={`0 0 ${geo.width} ${height}`}
        role="img"
        aria-label="Equity curve of the paper test, the shadow and buy and hold"
        className="paper-curve-svg"
      >
        <line
          x1={PAD_LEFT}
          x2={geo.width - PAD_RIGHT}
          y1={topY}
          y2={topY}
          className="paper-curve-grid"
        />
        <line
          x1={PAD_LEFT}
          x2={geo.width - PAD_RIGHT}
          y1={bottomY}
          y2={bottomY}
          className="paper-curve-grid"
        />
        <line
          x1={PAD_LEFT}
          x2={geo.width - PAD_RIGHT}
          y1={geo.zeroY}
          y2={geo.zeroY}
          className="paper-curve-zero"
        />
        <text x={PAD_LEFT - 8} y={topY + 4} textAnchor="end" className="paper-curve-label">
          {moneyLabel(geo.maxNet)}
        </text>
        <text x={PAD_LEFT - 8} y={geo.zeroY + 4} textAnchor="end" className="paper-curve-label">
          $0
        </text>
        <text x={PAD_LEFT - 8} y={bottomY + 4} textAnchor="end" className="paper-curve-label">
          {moneyLabel(geo.minNet)}
        </text>
        {hasPoints ? (
          <>
            <text x={PAD_LEFT} y={height - 8} className="paper-curve-label">
              {startLabel}
            </text>
            <text
              x={geo.width - PAD_RIGHT}
              y={height - 8}
              textAnchor="end"
              className="paper-curve-label"
            >
              {endLabel}
            </text>
          </>
        ) : null}
        {geo.lines.map((line) => {
          const last = line.coords[line.coords.length - 1];
          return (
            <g key={line.id} data-paper-curve-series={line.id}>
              <path d={line.path} className={`paper-curve-line paper-curve-line-${line.tone}`} />
              {last ? (
                <circle
                  cx={last.x}
                  cy={last.y}
                  r={3.5}
                  className={`paper-curve-dot paper-curve-dot-${line.tone}`}
                />
              ) : null}
            </g>
          );
        })}
      </svg>
      <div className="paper-curve-legend">
        {series.map((item) => (
          <span
            key={item.id}
            className={`paper-curve-key paper-curve-key-${item.tone}`}
            data-paper-curve-key={item.id}
          >
            <i aria-hidden="true" />
            {item.label}
          </span>
        ))}
      </div>
    </div>
  );
}
