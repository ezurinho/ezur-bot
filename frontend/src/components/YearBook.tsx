import { formatValue, toFinite } from "../utils";

type Trade = Record<string, unknown>;

export interface YearRow {
  year: number;
  trades: number;
  wins: number;
  winRate: number | null;
  net: number;
  expectancyR: number | null;
  profitFactor: number | null;
  /** Net of the year over the equity at the start of the year, in percent. */
  returnPct: number | null;
  /** Deepest peak to trough of the running equity inside the year, in percent. */
  drawdownPct: number | null;
}

interface Measured {
  at: number;
  year: number;
  pnl: number;
  r: number | null;
}

/**
 * One row per calendar year of the measured closes, oldest first.
 *
 * The equity chain starts at ``initial`` and walks every close in order, so a
 * year's return is measured against the equity that year started with, not
 * against today's balance. A row without a result or a close time stays out.
 */
export function yearRows(trades: Trade[], initial = 25000): YearRow[] {
  const rows: Measured[] = trades
    .map((trade) => {
      const pnl = toFinite(trade.pnl_net);
      const at = Date.parse(String(trade.closed_ts ?? ""));
      if (pnl === null || !Number.isFinite(at)) return null;
      const r = toFinite(trade.r_multiple);
      return { at, year: new Date(at).getUTCFullYear(), pnl, r };
    })
    .filter((row): row is Measured => row !== null)
    .sort((left, right) => left.at - right.at || left.pnl - right.pnl);
  if (!rows.length) return [];

  let equity = initial;
  const out: YearRow[] = [];
  let index = 0;
  while (index < rows.length) {
    const year = rows[index].year;
    const start = equity;
    let peak = equity;
    let deep = 0;
    let wins = 0;
    let grossWin = 0;
    let grossLoss = 0;
    let rTotal = 0;
    let rCount = 0;
    let count = 0;
    while (index < rows.length && rows[index].year === year) {
      const row = rows[index];
      equity += row.pnl;
      count += 1;
      if (row.pnl > 0) {
        wins += 1;
        grossWin += row.pnl;
      } else if (row.pnl < 0) {
        grossLoss -= row.pnl;
      }
      if (row.r !== null) {
        rTotal += row.r;
        rCount += 1;
      }
      if (equity > peak) peak = equity;
      if (peak > 0) deep = Math.max(deep, ((peak - equity) / peak) * 100);
      index += 1;
    }
    out.push({
      year,
      trades: count,
      wins,
      winRate: count ? wins / count : null,
      net: equity - start,
      expectancyR: rCount ? rTotal / rCount : null,
      profitFactor: grossLoss > 0 ? grossWin / grossLoss : grossWin > 0 ? Infinity : null,
      returnPct: start > 0 ? ((equity - start) / start) * 100 : null,
      drawdownPct: deep,
    });
  }
  return out;
}

export function yearReturnText(row: YearRow): string {
  if (row.returnPct === null) return "—";
  return `${row.returnPct > 0 ? "+" : ""}${row.returnPct.toFixed(2)}%`;
}

export function yearDrawdownText(row: YearRow): string {
  if (row.drawdownPct === null || row.drawdownPct === 0) return "none";
  return `-${row.drawdownPct.toFixed(1)}%`;
}

export function yearFactorText(row: YearRow): string {
  if (row.profitFactor === null) return "—";
  return Number.isFinite(row.profitFactor) ? row.profitFactor.toFixed(2) : "∞";
}

/** "4 years · 17 trades · net -352.83" for the footer of the table. */
export function yearBookLine(rows: YearRow[]): string {
  if (!rows.length) return "No measured closes yet.";
  const trades = rows.reduce((sum, row) => sum + row.trades, 0);
  const net = rows.reduce((sum, row) => sum + row.net, 0);
  const positive = rows.filter((row) => row.net > 0).length;
  return `${rows.length} ${rows.length === 1 ? "year" : "years"} · ${trades} trades · net ${
    net > 0 ? "+" : ""
  }${formatValue(net, "price", 2)} · ${positive} of ${rows.length} positive`;
}

export function YearBook({
  trades,
  loading,
  error,
  initial = 25000,
}: {
  trades: Trade[] | null;
  loading?: boolean;
  error?: boolean;
  initial?: number;
}) {
  if (error) return <p className="empty">Could not load the trades.</p>;
  if (loading || trades === null) return <p className="empty">Loading…</p>;
  const rows = yearRows(trades, initial);
  if (!rows.length) {
    return <p className="empty">No measured closes with a close time yet.</p>;
  }
  return (
    <section className="card" data-year-book>
      <header className="card-header">
        <h3>Return by year</h3>
        <span className="badge">paper record</span>
      </header>
      <div className="table-wrap">
        <table className="dynamic-table" data-year-table>
          <thead>
            <tr>
              <th>Year</th>
              <th>Trades</th>
              <th>Win rate</th>
              <th>Return</th>
              <th>Drawdown</th>
              <th>Net</th>
              <th>Expectancy</th>
              <th>Profit factor</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.year} data-year-row={row.year}>
                <td>{row.year}</td>
                <td className="mono">{row.trades}</td>
                <td className="mono">
                  {row.winRate === null ? "—" : `${Math.round(row.winRate * 100)}%`}
                </td>
                <td className={`mono ${row.net > 0 ? "tone-good" : row.net < 0 ? "tone-bad" : ""}`}>
                  {yearReturnText(row)}
                </td>
                <td className="mono">{yearDrawdownText(row)}</td>
                <td className={`mono ${row.net > 0 ? "tone-good" : row.net < 0 ? "tone-bad" : ""}`}>
                  {row.net > 0 ? "+" : ""}
                  {formatValue(row.net, "price", 2)}
                </td>
                <td className="mono">
                  {row.expectancyR === null
                    ? "—"
                    : `${row.expectancyR > 0 ? "+" : ""}${row.expectancyR.toFixed(2)}R`}
                </td>
                <td className="mono">{yearFactorText(row)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small" data-year-line>
        {yearBookLine(rows)} · the return is the year's net over the equity the year started with
      </p>
    </section>
  );
}
