import type { BucketStats } from "../pages/Stats";

export interface HourRateRow {
  hour: string;
  trades: number;
  rate: number;
}

/** Hours with closed trades, in clock order. A missing hour is not a zero. */
export function hourRateRows(rows: Record<string, BucketStats>): HourRateRow[] {
  return Object.entries(rows || {})
    .map(([hour, row]) => ({
      hour,
      trades: Number(row.trades),
      rate: Number(row.win_rate),
    }))
    .filter((row) => row.trades > 0 && Number.isFinite(row.rate))
    .sort((a, b) => Number(a.hour) - Number(b.hour) || a.hour.localeCompare(b.hour));
}

export function HourWinRate({ rows }: { rows: Record<string, BucketStats> }) {
  const list = hourRateRows(rows);
  return (
    <div className="hour-rate" data-hour-win-rate>
      <div className="hour-rate-head">
        <h3>Win rate by hour</h3>
        <span className="muted small">closed trades · local hour</span>
      </div>
      {list.length === 0 ? (
        <p className="empty">No closed trades by hour yet.</p>
      ) : (
        <ul className="hour-rate-list">
          {list.map((row) => {
            const pct = Math.max(0, Math.min(100, Math.round(row.rate * 100)));
            return (
              <li key={row.hour} data-hour={row.hour}>
                <span>{String(row.hour).padStart(2, "0")}</span>
                <i><b style={{ width: `${pct}%` }} /></i>
                <em>{pct}% · {row.trades}</em>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
