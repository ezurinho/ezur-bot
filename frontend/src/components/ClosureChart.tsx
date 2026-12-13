import { useMemo } from "react";

type Trade = Record<string, unknown>;

interface Point {
  at: number;
  value: number;
}

const WIDTH = 760;
const HEIGHT = 190;
const PAD = { top: 18, right: 18, bottom: 30, left: 58 };

function money(value: number): string {
  return value.toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  });
}

function day(at: number): string {
  if (!Number.isFinite(at)) return "—";
  return new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" }).format(new Date(at));
}

/**
 * Cumulative net result of the measured closes, oldest to newest.
 * Only `pnl_net` values that are finite take part: a missing result is not a
 * zero. The line starts at zero so the reader sees the result of the sample,
 * and the header names its deepest fall from a previous peak.
 */
export function ClosureChart({ trades }: { trades: Trade[] }) {
  const points = useMemo<Point[]>(() => {
    const rows = trades
      .map((trade): Point | null => {
        const raw = trade.pnl_net;
        // Number(null) and Number("") are 0: an unmeasured close used to enter
        // the line as a break-even and inflate the count in the subtitle.
        if (raw === null || raw === undefined || raw === "") return null;
        return { at: Date.parse(String(trade.closed_ts ?? "")), value: Number(raw) };
      })
      .filter((row): row is Point => row !== null && Number.isFinite(row.at) && Number.isFinite(row.value))
      .sort((a, b) => a.at - b.at)
      .slice(-40);
    if (rows.length < 2) return [];
    let total = 0;
    return [{ at: rows[0].at, value: 0 }, ...rows.map((row) => {
      total += row.value;
      return { at: row.at, value: total };
    })];
  }, [trades]);

  if (points.length < 3) {
    return (
      <section className="card closure-panel" aria-label="Result by closure">
        <header className="closure-head">
          <div>
            <h3>Result by closure</h3>
            <p className="closure-sub">Cumulative net result of the measured closes.</p>
          </div>
        </header>
        <p className="empty">Not enough measured closes for a chart.</p>
      </section>
    );
  }

  const values = points.map((point) => point.value);
  const low = Math.min(0, ...values);
  const high = Math.max(0, ...values);
  const span = high - low || 1;
  const innerW = WIDTH - PAD.left - PAD.right;
  const innerH = HEIGHT - PAD.top - PAD.bottom;
  const x = (index: number) => PAD.left + (index / (points.length - 1)) * innerW;
  const y = (value: number) => PAD.top + (1 - (value - low) / span) * innerH;
  const line = points.map((point, index) => `${index ? "L" : "M"}${x(index).toFixed(1)},${y(point.value).toFixed(1)}`).join(" ");
  const area = `${line} L${x(points.length - 1).toFixed(1)},${PAD.top + innerH} L${PAD.left},${PAD.top + innerH} Z`;
  const last = points[points.length - 1].value;
  const zeroY = y(0);
  let peak = 0;
  let drawdown = 0;
  for (const point of points) {
    peak = Math.max(peak, point.value);
    drawdown = Math.max(drawdown, peak - point.value);
  }
  const ticks = [high, (high + low) / 2, low].filter((value, index, list) => list.indexOf(value) === index);

  return (
    <section className="card closure-panel" aria-label="Result by closure">
      <header className="closure-head">
        <div>
          <h3>Result by closure</h3>
          <p className="closure-sub">
            Cumulative net result of the last {points.length - 1} measured closes.
          </p>
          {drawdown > 0 ? (
            <p className="muted small" data-closure-dd>
              Deepest fall {money(drawdown)}
            </p>
          ) : null}
        </div>
        <strong className={`closure-total ${last > 0 ? "tone-good" : last < 0 ? "tone-bad" : ""}`}>
          {last > 0 ? "+" : ""}
          {money(last)}
        </strong>
      </header>
      <svg
        className="closure-chart"
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label={`Cumulative result from ${day(points[0].at)} to ${day(points[points.length - 1].at)}: ${last > 0 ? "plus " : ""}${money(last)}`}
      >
        {ticks.map((tick) => (
          <g key={tick}>
            <line className="closure-grid-line" x1={PAD.left} x2={WIDTH - PAD.right} y1={y(tick)} y2={y(tick)} />
            <text className="closure-axis" x={PAD.left - 8} y={y(tick) + 4} textAnchor="end">
              {money(Math.round(tick))}
            </text>
          </g>
        ))}
        <line className="closure-zero" x1={PAD.left} x2={WIDTH - PAD.right} y1={zeroY} y2={zeroY} />
        <path className="closure-area" d={area} />
        <path className="closure-line" d={line} />
        <text className="closure-axis" x={PAD.left} y={HEIGHT - 8}>
          {day(points[0].at)}
        </text>
        <text className="closure-axis" x={WIDTH - PAD.right} y={HEIGHT - 8} textAnchor="end">
          {day(points[points.length - 1].at)}
        </text>
      </svg>
    </section>
  );
}
