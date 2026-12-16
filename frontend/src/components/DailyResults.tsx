import { useMemo, useState } from "react";

type Trade = Record<string, unknown>;

export interface DailyRow {
  key: string;
  label: string;
  pnl: number | null;
  trades: number;
}

export const DAILY_RANGE_OPTIONS = [7, 14, 30] as const;
export type DailyRange = (typeof DAILY_RANGE_OPTIONS)[number];
const DEFAULT_DAYS: DailyRange = 14;
const STORAGE_KEY = "ezur-bot-daily-range";
const WIDTH = 760;
const HEIGHT = 170;
const PAD = { top: 18, right: 18, bottom: 30, left: 58 };

function money(value: number): string {
  return value.toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  });
}

function signed(value: number): string {
  return `${value > 0 ? "+" : ""}${money(value)}`;
}

function dayKey(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function savedRange(): DailyRange {
  try {
    const raw = Number(window.localStorage.getItem(STORAGE_KEY));
    if ((DAILY_RANGE_OPTIONS as readonly number[]).includes(raw)) return raw as DailyRange;
  } catch {
    /* storage is optional: the default range still works */
  }
  return DEFAULT_DAYS;
}

/**
 * Net result for each of the last `days` local days (7, 14 or 30).
 *
 * A day without measured closes is null, not zero: zero is a break-even day.
 * The last day is the local day of `now`, so the card matches the calendar
 * the user sees.
 */
export function dailyRows(trades: Trade[], now: Date = new Date(), days: number = DEFAULT_DAYS): DailyRow[] {
  const span = (DAILY_RANGE_OPTIONS as readonly number[]).includes(days) ? days : DEFAULT_DAYS;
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
  for (let offset = span - 1; offset >= 0; offset -= 1) {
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

export interface DailySummary {
  measured: number;
  total: number;
  best: DailyRow | null;
  worst: DailyRow | null;
}

export function dailySummary(rows: DailyRow[]): DailySummary {
  const measured = rows.filter((row): row is DailyRow & { pnl: number } => row.pnl !== null);
  let best: DailyRow | null = null;
  let worst: DailyRow | null = null;
  let total = 0;
  for (const row of measured) {
    total += row.pnl;
    if (row.pnl === null) continue;
    if (best === null || (best.pnl ?? -Infinity) < row.pnl) best = row;
    if (worst === null || (worst.pnl ?? Infinity) > row.pnl) worst = row;
  }
  return { measured: measured.length, total, best, worst };
}

function csvCell(value: string | number | null | undefined): string {
  const text = value === null || value === undefined ? "" : String(value);
  return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

/** One row per calendar day; a day without a measured close keeps an empty pnl cell. */
export function dailyCsv(rows: DailyRow[]): string {
  const header = "date,pnl_net,trades";
  const lines = rows.map((row) =>
    [row.key, row.pnl === null ? "" : row.pnl.toFixed(2), row.trades].map(csvCell).join(","),
  );
  return [header, ...lines].join("\n") + "\n";
}

/** Flat bars: green above zero, red below, and a gap for a day with no data. */
export function DailyResults({ trades }: { trades: Trade[] }) {
  const [days, setDays] = useState<DailyRange>(savedRange);
  const rows = useMemo(() => dailyRows(trades, new Date(), days), [trades, days]);
  const summary = useMemo(() => dailySummary(rows), [rows]);
  const measured = rows.filter((row): row is DailyRow & { pnl: number } => row.pnl !== null);
  const maxAbs = Math.max(1, ...measured.map((row) => Math.abs(row.pnl)));
  const innerW = WIDTH - PAD.left - PAD.right;
  const innerH = HEIGHT - PAD.top - PAD.bottom;
  const slot = innerW / rows.length;
  const barW = Math.max(4, slot * 0.55);
  const zero = PAD.top + innerH / 2;
  const half = innerH / 2;
  const labelStep = rows.length > 20 ? 5 : rows.length > 10 ? 2 : 1;

  const chooseRange = (next: DailyRange) => {
    setDays(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, String(next));
    } catch {
      /* saved choice is a convenience, never a requirement */
    }
  };

  const exportCsv = () => {
    if (!summary.measured) return;
    const blob = new Blob([dailyCsv(rows)], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `ezur-bot-daily-${days}d-${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  };

  const controls = (
    <div className="daily-actions">
      <div className="daily-ranges" role="group" aria-label="daily result range">
        {DAILY_RANGE_OPTIONS.map((option) => (
          <button
            key={option}
            type="button"
            className="btn btn-ghost"
            data-daily-range={option}
            aria-pressed={days === option}
            onClick={() => chooseRange(option)}
          >
            {option}d
          </button>
        ))}
      </div>
      <button
        type="button"
        className="btn btn-ghost"
        data-daily-csv
        onClick={exportCsv}
        disabled={!summary.measured}
      >
        export csv
      </button>
    </div>
  );

  if (!measured.length) {
    return (
      <section className="card daily-panel" aria-label="Daily net result" data-daily-range-active={days}>
        <header className="daily-head">
          <div>
            <h3>Daily net result</h3>
            <p className="daily-sub">Measured closes over the last {days} local days.</p>
          </div>
          {controls}
        </header>
        <p className="empty">No measured closes in the last {days} days.</p>
      </section>
    );
  }

  return (
    <section className="card daily-panel" aria-label="Daily net result" data-daily-range-active={days}>
      <header className="daily-head">
        <div>
          <h3>Daily net result</h3>
          <p className="daily-sub">Measured closes over the last {days} local days.</p>
        </div>
        {controls}
      </header>
      <p className="daily-summary small" data-daily-summary>
        net <b className={`daily-total ${summary.total > 0 ? "tone-good" : summary.total < 0 ? "tone-bad" : ""}`.trim()}>{signed(summary.total)}</b>
        {" · "}
        {summary.measured} {summary.measured === 1 ? "measured day" : "measured days"}
        {summary.best && summary.best.pnl !== null ? (
          <>
            {" · "}best <b className="tone-good" data-daily-best>{signed(summary.best.pnl)}</b> ({summary.best.label})
          </>
        ) : null}
        {summary.worst && summary.worst.pnl !== null ? (
          <>
            {" · "}worst <b className={summary.worst.pnl < 0 ? "tone-bad" : undefined} data-daily-worst>{signed(summary.worst.pnl)}</b> ({summary.worst.label})
          </>
        ) : null}
      </p>
      <svg
        className="daily-chart"
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label={`Daily net result over ${days} days: ${money(summary.total)} across ${summary.measured} measured days`}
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
                {index % labelStep === 0 || index === rows.length - 1 ? row.label : ""}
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
