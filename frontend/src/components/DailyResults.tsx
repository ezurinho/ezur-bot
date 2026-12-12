import { useMemo } from "react";

type Trade = Record<string, unknown>;

export interface DailyRow {
  key: string;
  label: string;
  pnl: number | null;
  trades: number;
}

const DAYS = 14;
const WIDTH = 760;
const HEIGHT = 170;
const PAD = { top: 18, right: 18, bottom: 30, left: 58 };

function money(value: number): string {
  return value.toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  });
}

function dayKey(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

/**
 * Net result for each of the last 14 local days.
 *
 * A day without measured closes is null, not zero: zero is a break-even day.
 * The last day is the local day of `now`, so the card matches the calendar
 * the user sees.
 */
export function dailyRows(trades: Trade[], now: Date = new Date()): DailyRow[] {
  const sums = new Map<string, { pnl: number; trades: number }>();
  for (const trade of trades) {
    const raw = trade.pnl_net;
    if (raw === null || raw === undefined || raw === "") continue;
    const pnl = Number(raw);
    if (!Number.isFinite(pnl)) continue;
    const at = new Date(String(trade.closed_ts ?? ""));
    if (Number.isNaN(at.getTime())) continue;
    const key = dayKey(at);
    const current = sums.get(key) ?? { pnl: 0, trades: 0 };
    current.pnl += pnl;
    current.trades += 1;
    sums.set(key, current);
  }
  const rows: DailyRow[] = [];
  for (let offset = DAYS - 1; offset >= 0; offset -= 1) {
    const date = new Date(now.getFullYear(), now.getMonth(), now.getDate() - offset);
    const key = dayKey(date);
    const sum = sums.get(key);
    rows.push({
      key,
      label: new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" }).format(date),
      pnl: sum ? sum.pnl : null,
      trades: sum ? sum.trades : 0,
    });
  }
  return rows;
}

/** Flat bars: green above zero, red below, and a gap for a day with no data. */
export function DailyResults({ trades }: { trades: Trade[] }) {
  const rows = useMemo(() => dailyRows(trades), [trades]);
  const measured = rows.filter((row): row is DailyRow & { pnl: number } => row.pnl !== null);
  const total = measured.reduce((sum, row) => sum + row.pnl, 0);
  const maxAbs = Math.max(1, ...measured.map((row) => Math.abs(row.pnl)));
  const innerW = WIDTH - PAD.left - PAD.right;
  const innerH = HEIGHT - PAD.top - PAD.bottom;
  const slot = innerW / rows.length;
  const barW = Math.max(8, slot * 0.55);
  const zero = PAD.top + innerH / 2;
  const half = innerH / 2;

  if (!measured.length) {
    return (
      <section className="card daily-panel" aria-label="Daily net result">
        <header className="daily-head">
          <div>
            <h3>Daily net result</h3>
            <p className="daily-sub">Measured closes over the last 14 local days.</p>
          </div>
        </header>
        <p className="empty">No measured closes in the last 14 days.</p>
      </section>
    );
  }

  return (
    <section className="card daily-panel" aria-label="Daily net result">
      <header className="daily-head">
        <div>
          <h3>Daily net result</h3>
          <p className="daily-sub">
            {measured.length} {measured.length === 1 ? "day" : "days"} with measured closes in the last 14.
          </p>
        </div>
        <strong className={`daily-total ${total > 0 ? "tone-good" : total < 0 ? "tone-bad" : ""}`}>
          {total > 0 ? "+" : ""}
          {money(total)}
        </strong>
      </header>
      <svg
        className="daily-chart"
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label={`Daily net result over 14 days: ${money(total)} across ${measured.length} measured days`}
      >
        <line className="daily-zero" x1={PAD.left} x2={WIDTH - PAD.right} y1={zero} y2={zero} />
        {rows.map((row, index) => {
          const x = PAD.left + index * slot + (slot - barW) / 2;
          const value = row.pnl;
          const height = value === null ? 0 : Math.max(2, (Math.abs(value) / maxAbs) * (half - 4));
          const y = value === null ? zero : value >= 0 ? zero - height : zero;
          return (
            <g key={row.key}>
              {value !== null ? (
                <rect
                  className={value >= 0 ? "daily-bar daily-bar-good" : "daily-bar daily-bar-bad"}
                  x={x}
                  y={y}
                  width={barW}
                  height={height}
                >
                  <title>{`${row.label}: ${value > 0 ? "+" : ""}${money(value)} (${row.trades} ${row.trades === 1 ? "close" : "closes"})`}</title>
                </rect>
              ) : null}
              <text className="daily-axis" x={x + barW / 2} y={HEIGHT - 8} textAnchor="middle">
                {index % 2 === 0 || index === rows.length - 1 ? row.label : ""}
              </text>
            </g>
          );
        })}
        <text className="daily-axis" x={PAD.left - 8} y={PAD.top + 4} textAnchor="end">
          {money(maxAbs)}
        </text>
        <text className="daily-axis" x={PAD.left - 8} y={zero + half} textAnchor="end">
          -{money(maxAbs)}
        </text>
      </svg>
      <p className="daily-foot">
        A missing day has no measured close. Zero is a break-even day.
      </p>
    </section>
  );
}
