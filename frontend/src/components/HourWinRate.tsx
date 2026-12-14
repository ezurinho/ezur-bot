import type { BucketStats } from "../pages/Stats";

export interface HourRateRow {
  hour: string;
  trades: number;
  rate: number;
}

export const MIN_BEST_HOUR_TRADES = 3;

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

export interface HourSummary {
  best: HourRateRow | null;
  covered: number;
  totalTrades: number;
}

/**
 * One hour with a 100% win rate after one trade is not a finding.
 * The label waits for three closed trades; the bars still show the rest.
 */
export function hourSummary(rows: Record<string, BucketStats>): HourSummary {
  const list = hourRateRows(rows);
  const eligible = list
    .filter((row) => row.trades >= MIN_BEST_HOUR_TRADES)
    .sort((a, b) => b.rate - a.rate || b.trades - a.trades || Number(a.hour) - Number(b.hour));
  return {
    best: eligible[0] ?? null,
    covered: list.length,
    totalTrades: list.reduce((sum, row) => sum + row.trades, 0),
  };
}

export function HourWinRate({ rows }: { rows: Record<string, BucketStats> }) {
  const list = hourRateRows(rows);
  const summary = hourSummary(rows);
  const bestRate = summary.best ? Math.round(summary.best.rate * 100) : null;
  return (
    <div className="hour-rate" data-hour-win-rate>
      <div className="hour-rate-head">
        <h3>Win rate by hour</h3>
        <span className="badge" data-hour-covered>
          {list.length}/24 hours · {summary.totalTrades} trades
        </span>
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
      <p className={summary.best ? "hour-rate-best" : "muted small"} data-hour-best>
        {summary.best ? (
          <>
            Best hour: <b>{String(summary.best.hour).padStart(2, "0")}:00</b> · {bestRate}% win rate ·{" "}
            {summary.best.trades} trades.
          </>
        ) : (
          `No hour has ${MIN_BEST_HOUR_TRADES} closed trades yet, so the panel does not name a best hour.`
        )}
      </p>
      <p className="muted small hour-rate-note">
        Hours with fewer than {MIN_BEST_HOUR_TRADES} closed trades stay in the chart but do not compete for the label.
      </p>
    </div>
  );
}
