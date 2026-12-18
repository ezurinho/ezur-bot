import type { ExitBucket, ExitSummary } from "../api";

/**
 * Exit reasons card (Statistics · Performance).
 *
 * Everything on screen comes from `GET /api/stats/exits`: the server groups
 * the closed history by exit reason and the card never recomputes a rate
 * from a sample it does not have. A missing figure prints a dash; fewer than
 * ten measured closes says "small sample" next to the table.
 */
export const MIN_EXIT_SAMPLE = 10;

const REASON_WORD: Record<string, string> = {
  stop: "Stop hit",
  target: "Target hit",
  manual: "Manual close",
  session_close: "Session close",
  time_stop: "Time stop",
  opposite: "Opposite signal",
  cancel: "Cancelled",
  unlabelled: "Unlabelled",
};

export function exitReasonLabel(reason: unknown): string {
  const key = String(reason ?? "").trim().toLowerCase();
  if (!key) return "Unlabelled";
  const known = REASON_WORD[key];
  if (known) return known;
  return key.charAt(0).toUpperCase() + key.slice(1);
}

function finite(value: unknown): number | null {
  if (typeof value !== "number" || !Number.isFinite(value)) return null;
  return value;
}

export function exitPct(value: unknown, places = 1): string {
  const number = finite(value);
  if (number === null) return "—";
  return `${number.toFixed(places)}%`;
}

export function exitFactor(value: unknown): string {
  const number = finite(value);
  if (number === null) return "—";
  return number.toFixed(2);
}

export function exitMoney(value: unknown, places = 2): string {
  const number = finite(value);
  if (number === null) return "—";
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(places)}`;
}

export function exitR(value: unknown): string {
  const number = finite(value);
  if (number === null) return "—";
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(2)}R`;
}

export interface ExitRow {
  reason: string;
  label: string;
  trades: number;
  winRate: string;
  net: string;
  factor: string;
  avgR: string;
  best: boolean;
  worst: boolean;
}

export function exitRows(summary: ExitSummary): ExitRow[] {
  const list = Array.isArray(summary.reasons) ? summary.reasons : [];
  return list.map((bucket: ExitBucket) => ({
    reason: String(bucket.reason ?? ""),
    label: exitReasonLabel(bucket.reason),
    trades: Math.max(0, Math.floor(Number(bucket.trades) || 0)),
    winRate: exitPct(bucket.win_rate),
    net: exitMoney(bucket.net_pnl),
    factor: exitFactor(bucket.profit_factor),
    avgR: exitR(bucket.avg_r),
    best: summary.best === bucket.reason,
    worst: summary.worst === bucket.reason,
  }));
}

export function ExitPanel({
  summary,
  loading = false,
  error = false,
}: {
  summary: ExitSummary | null;
  loading?: boolean;
  error?: boolean;
}) {
  if (!summary) {
    return (
      <section className="card" data-exits>
        <header className="card-header">
          <h3>Exit reasons</h3>
        </header>
        <p className="empty">
          {error ? "Exit reasons could not be loaded." : loading ? "Loading…" : "No closed trades yet."}
        </p>
      </section>
    );
  }
  const rows = exitRows(summary);
  const measured = Math.max(0, Math.floor(Number(summary.measured) || 0));
  const unmeasured = Math.max(0, Math.floor(Number(summary.unmeasured) || 0));
  const small = !summary.ready || measured < MIN_EXIT_SAMPLE;
  return (
    <section className="card exit-card" data-exits>
      <header className="card-header">
        <h3>Exit reasons</h3>
        <span className="badge" data-exits-measured>
          {measured} measured {measured === 1 ? "close" : "closes"}
          {unmeasured > 0 ? ` · ${unmeasured} unmeasured` : ""}
        </span>
      </header>
      {rows.length ? (
        <table className="exit-table" aria-label="Closed trades by exit reason">
          <thead>
            <tr>
              <th scope="col">Reason</th>
              <th scope="col">Trades</th>
              <th scope="col">Win rate</th>
              <th scope="col">Net</th>
              <th scope="col">Profit factor</th>
              <th scope="col">Avg R</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr
                key={row.reason}
                className="exit-row"
                data-exit-reason={row.reason}
                data-exit-best={row.best ? "1" : undefined}
                data-exit-worst={row.worst ? "1" : undefined}
              >
                <th scope="row">
                  {row.label}
                  {row.best ? <span className="exit-tag exit-tag-best">best</span> : null}
                  {row.worst ? <span className="exit-tag exit-tag-worst">worst</span> : null}
                </th>
                <td>{row.trades}</td>
                <td>{row.winRate}</td>
                <td>{row.net}</td>
                <td>{row.factor}</td>
                <td>{row.avgR}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className="empty">No closed trade yet.</p>
      )}
      {small && rows.length ? <p className="muted small exit-small">small sample</p> : null}
      <p className="muted small exit-note">
        Closed trades grouped by the stored exit reason. Profit factor is gross profit over gross
        loss and prints a dash when there is no loss in the group. Unmeasured closes have no finite
        net PnL and are counted, never guessed. This describes the paper record only.
      </p>
    </section>
  );
}
